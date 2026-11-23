"""H18: user-labeled companion quality review, locally frozen before scoring.

This never generates messages or judges response text with an LLM.
All ratings are explicitly HUMAN-ENTERED. The code cannot verify who
reviewed a conversation, or whether any conversation really happened.
Only aggregated rubric scores and counts leave the local evaluator.
"""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from satou.evaluation.private_holdout_h18 import freeze_path


_KEYS = frozenset((
    "id", "locale", "channel", "character", "naturalness", "persona_consistency",
    "context_relevance", "unsolicited_offer", "overly_short",
))
_RATINGS = ("naturalness", "persona_consistency", "context_relevance")
_FLAGS = ("unsolicited_offer", "overly_short")
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")


def load_reviews(path: Path) -> tuple[list[dict], bytes]:
    raw = Path(path).read_bytes()
    if not 1 <= len(raw) <= 2_000_000:
        raise ValueError("Review file must be between 1 and 2,000,000 bytes")
    try:
        lines = raw.decode("utf-8-sig").splitlines()
    except UnicodeError as exc:
        raise ValueError("Review file must be valid UTF-8") from exc
    if not 1 <= len(lines) <= 5000:
        raise ValueError("Review count outside supported range")
    seen = set()
    rows = []
    for idx, line in enumerate(lines, start=1):
        try:
            entry = json.loads(line)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid review JSON at row {idx}") from exc
        if (type(entry) is not dict or set(entry) != _KEYS
                or type(entry.get("id")) is not str
                or _ID.fullmatch(entry["id"]) is None
                or entry["id"] in seen
                or entry["locale"] not in ("id", "en", "mixed")
                or type(entry["locale"]) is not str
                or entry["channel"] not in ("chat", "voice")
                or type(entry["channel"]) is not str
                or type(entry["character"]) is not str
                or entry["character"] not in ("satou", "capri")
                or any(type(entry.get(name)) is not int
                       or not 1 <= entry[name] <= 5 for name in _RATINGS)
                or any(type(entry.get(name)) is not bool for name in _FLAGS)):
            raise ValueError(f"Invalid, out-of-range or repeated review at row {idx}")
        rows.append(entry)
        seen.add(entry["id"])
    return rows, raw


def freeze_companion_reviews(path: Path) -> dict:
    rows, raw = load_reviews(path)
    manifest = {
        "schema": 1, "kind": "human_rubric",
        "sha256": sha256(raw).hexdigest(), "rows": len(rows),
        "note": "Self-reported human ratings; identity and independence unverifiable.",
    }
    with freeze_path(path).open("x", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")
    return {"rows": len(rows), "fingerprint": manifest["sha256"][:12]}


def evaluate_companion_reviews(path: Path) -> dict:
    rows, raw = load_reviews(path)
    try:
        manifest = json.loads(freeze_path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError("Frozen review manifest is missing or invalid") from exc
    if (type(manifest) is not dict
            or manifest.get("schema") != 1 or manifest.get("kind") != "human_rubric"
            or manifest.get("rows") != len(rows)
            or manifest.get("sha256") != sha256(raw).hexdigest()):
        raise ValueError("Companion ratings changed after freezing; stop")
    count = len(rows)
    by_character = {}
    for character in ("satou", "capri"):
        subset = [x for x in rows if x["character"] == character]
        size = len(subset)
        by_character[character] = {
            "count": size,
            "rating_mean": {
                key: (round(sum(x[key] for x in subset) / size, 3)
                      if size else None)
                for key in _RATINGS
            },
            "flag_count": {
                key: sum(x[key] for x in subset) for key in _FLAGS
            },
        }
    comparative_coverage = (count >= 30 and all(
        by_character[c]["count"] >= 10 for c in ("satou", "capri")
    ))
    return {
        "scope": "Private self-reported quality ratings, NOT automated model quality.",
        "rows": count,
        "fingerprint": sha256(raw).hexdigest()[:12],
        "rating_mean": {
            name: round(sum(item[name] for item in rows) / count, 3)
            for name in _RATINGS
        },
        "flag_count": {name: sum(item[name] for item in rows) for name in _FLAGS},
        "flag_rate": {
            name: round(sum(item[name] for item in rows) / count, 4)
            for name in _FLAGS
        },
        "channels": dict(sorted(Counter(x["channel"] for x in rows).items())),
        "characters": dict(sorted(Counter(x["character"] for x in rows).items())),
        "by_character": by_character,
        "locales": dict(sorted(Counter(x["locale"] for x in rows).items())),
        "coverage": {
            "minimum_for_initial_review": 30,
            "minimum_per_character": 10,
            "sufficient": comparative_coverage,
        },
        "notice": "Ratings do not establish causal improvement or safety.",
    }
