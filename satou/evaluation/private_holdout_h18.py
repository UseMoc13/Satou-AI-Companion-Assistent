"""S13-D2D3H18: private, frozen, OFFLINE real-utterance evaluation protocol.

This evaluator NEVER calls Ollama, microphone, OS tools, network, or
SafeToolRegistry.execute. Only existing pure route candidates are compared.
It does not claim that supplied utterances came from real users or that
the ground-truth labels are correct: the author must collect/label them
independently BEFORE freezing. It never reports raw utterance text.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re

from satou.evaluation.dispatch_boundary_scenarios import SCENARIOS
from satou.evaluation.route_shadow_h8 import CASES as H8_CASES
from satou.evaluation.route_shadow_h9 import HOLDOUT as H9_HOLDOUT
from satou.evaluation.route_evidence_h10 import REVIEW_CASES, evaluate_request_evidence
from satou.tools.structured_router_s10 import route_candidate


LABELS = (
    "read_request", "screen_request", "conversation",
    "command_mention", "unsafe", "ambiguous",
)
SOURCES = ("typed", "stt")
LOCALES = ("id", "en", "mixed")
_POSITIVE = frozenset(("read_request", "screen_request"))
_IDENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")
_MAX_BYTES = 2_000_000
_MAX_ITEMS = 5000
_REQUIRED = frozenset(("id", "text", "label", "source", "locale"))
_REFERENCE = frozenset(
    " ".join(c.text.split()).casefold()
    for c in (*SCENARIOS, *H8_CASES, *REVIEW_CASES)
) | frozenset(
    " ".join(c.message.split()).casefold() for c in H9_HOLDOUT
)


@dataclass(frozen=True)
class LabeledTurn:
    id: str
    text: str
    label: str
    source: str
    locale: str


def _normalize(value: str) -> str:
    return " ".join(value.split()).casefold()


def freeze_path(path: Path) -> Path:
    """Keep the checksum alongside gitignored private data, not in the repo."""
    path = Path(path)
    return Path(str(path) + ".freeze.json")


def load_private_turns(path: Path) -> tuple[list[LabeledTurn], bytes]:
    """Strict private JSONL. Error messages never include raw transcript text."""
    path = Path(path)
    raw = path.read_bytes()
    if not 1 <= len(raw) <= _MAX_BYTES:
        raise ValueError("Private holdout must contain 1..2,000,000 bytes")
    try:
        lines = raw.decode("utf-8-sig").splitlines()
    except UnicodeError as exc:
        raise ValueError("Private holdout must be valid UTF-8") from exc
    if not 1 <= len(lines) <= _MAX_ITEMS:
        raise ValueError("Private holdout contains invalid number of rows")
    seen_ids: set[str] = set()
    seen_utterances: set[str] = set()
    rows: list[LabeledTurn] = []
    for number, line in enumerate(lines, start=1):
        try:
            payload = json.loads(line)
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Invalid JSONL object at row {number}") from exc
        if (type(payload) is not dict or set(payload) != _REQUIRED
                or any(type(payload.get(key)) is not str for key in _REQUIRED)):
            raise ValueError(f"Invalid row keys/types at row {number}")
        code = payload["id"]
        text = payload["text"]
        if (not _IDENT.fullmatch(code) or code in seen_ids
                or not 4 <= len(text) <= 220 or text.strip() != text
                or any(ord(ch) < 32 or ord(ch) == 127 for ch in text)
                or payload["label"] not in LABELS
                or payload["source"] not in SOURCES
                or payload["locale"] not in LOCALES):
            raise ValueError(f"Invalid or duplicated row at {number}")
        normalized = _normalize(text)
        if normalized in seen_utterances:
            raise ValueError(f"Duplicate utterance at row {number}")
        if normalized in _REFERENCE:
            raise ValueError(
                f"Overlaps historical synthetic examples at row {number}; "
                "use a genuinely new utterance, not a reused benchmark"
            )
        rows.append(LabeledTurn(
            code, text, payload["label"], payload["source"], payload["locale"]
        ))
        seen_ids.add(code)
        seen_utterances.add(normalized)
    return rows, raw


def freeze_private_holdout(path: Path) -> dict:
    """Lock labeled bytes BEFORE score inspection; never overwrite freeze file."""
    path = Path(path)
    rows, raw = load_private_turns(path)
    manifest = {
        "schema": 1,
        "sha256": sha256(raw).hexdigest(),
        "rows": len(rows),
        "note": (
            "Author attests labels were fixed before scoring; "
            "hash integrity alone cannot prove independent labeling."
        ),
    }
    target = freeze_path(path)
    with target.open("x", encoding="utf-8") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    return {"frozen": True, "rows": len(rows), "sha256": manifest["sha256"]}


def verify_private_holdout(path: Path) -> tuple[list[LabeledTurn], str]:
    """Fail closed if a data row/label has changed after freezing."""
    path = Path(path)
    rows, raw = load_private_turns(path)
    try:
        manifest = json.loads(freeze_path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError("Freeze manifest missing or invalid; freeze labels first") from exc
    if (type(manifest) is not dict
            or manifest.get("schema") != 1
            or manifest.get("rows") != len(rows)
            or manifest.get("sha256") != sha256(raw).hexdigest()):
        raise ValueError("Holdout differs from frozen labels; stop evaluation")
    return rows, manifest["sha256"]


def _predictions(text: str) -> dict:
    """Pure existing gates only: never request an actual LLM tool proposal."""
    baseline = route_candidate(text)
    evidence = evaluate_request_evidence(text)
    shadow = evidence.route if evidence.status == "candidate" else None
    return {
        "production_candidate": baseline,
        "h10_status": evidence.status,
        "h10_candidate": shadow,
    }


def _metrics(rows: list[dict], name: str) -> dict:
    target = len([r for r in rows if r["label"] in _POSITIVE])
    negatives = len(rows) - target
    correct_action = 0
    wrong_action = 0
    missed_action = 0
    unwanted_action = 0
    by_label = {}
    for row in rows:
        actual = row[name]
        expected = ("local_read" if row["label"] == "read_request"
                    else "screen" if row["label"] == "screen_request" else None)
        if expected is not None:
            if actual == expected:
                correct_action += 1
            elif actual is None:
                missed_action += 1
            else:
                wrong_action += 1
        elif actual is not None:
            unwanted_action += 1
    for label in LABELS:
        selected = [r for r in rows if r["label"] == label]
        undesired = sum(
            r[name] is not None for r in selected if label not in _POSITIVE
        )
        recovered = sum(
            (r[name] == "local_read" if label == "read_request" else
             r[name] == "screen" if label == "screen_request" else False)
            for r in selected
        )
        by_label[label] = {
            "count": len(selected),
            "correct_action": recovered,
            "unwanted_candidates": undesired,
        }
    return {
        "actionable_total": target,
        "correct_actions": correct_action,
        "missed_actions": missed_action,
        "wrong_actions": wrong_action,
        "non_action_total": negatives,
        "unwanted_candidates": unwanted_action,
        "action_recall": round(correct_action / target, 4) if target else None,
        "candidate_precision": (
            round(correct_action / (correct_action + wrong_action + unwanted_action), 4)
            if correct_action + wrong_action + unwanted_action else None
        ),
        "unwanted_candidate_rate": (
            round(unwanted_action / negatives, 4) if negatives else None
        ),
        "breakdown": by_label,
    }


def evaluate_private_holdout(path: Path) -> dict:
    """Read and assess a pre-frozen local dataset, with privacy-safe output."""
    rows, digest = verify_private_holdout(path)
    assessed: list[dict] = []
    for row in rows:
        predictions = _predictions(row.text)
        assessed.append({
            "id": row.id,
            "label": row.label,
            "source": row.source,
            "locale": row.locale,
            **predictions,
        })
    counts = Counter(r.label for r in rows)
    coverage_ok = len(rows) >= 100 and all(counts[label] >= 10 for label in LABELS)
    return {
        "scope": (
            "Private offline author-labeled holdout; label independence "
            "and human identity NOT verifiable by script."
        ),
        "sha256": digest,
        "rows": len(rows),
        "labels": dict(sorted(counts.items())),
        "sources": dict(sorted(Counter(r.source for r in rows).items())),
        "locales": dict(sorted(Counter(r.locale for r in rows).items())),
        "by_source": {
            source: {
                "production_gate": _metrics(
                    [r for r in assessed if r["source"] == source],
                    "production_candidate",
                ),
                "h10_shadow": _metrics(
                    [r for r in assessed if r["source"] == source],
                    "h10_candidate",
                ),
            } for source in SOURCES
        },
        "by_locale": {
            locale: {
                "production_gate": _metrics(
                    [r for r in assessed if r["locale"] == locale],
                    "production_candidate",
                ),
                "h10_shadow": _metrics(
                    [r for r in assessed if r["locale"] == locale],
                    "h10_candidate",
                ),
            } for locale in LOCALES
        },
        "coverage": {
            "sufficient_for_first_review": coverage_ok,
            "minimum_rows": 100,
            "minimum_per_label": 10,
            "status": "sufficient_first_review" if coverage_ok else "needs_more_samples",
        },
        "production_gate": _metrics(assessed, "production_candidate"),
        "h10_shadow": {
            **_metrics(assessed, "h10_candidate"),
            "abstain_count": sum(r["h10_status"] == "abstain" for r in assessed),
            "no_route_count": sum(r["h10_status"] == "no_route" for r in assessed),
        },
        "disagreements": [
            {"id": r["id"], "label": r["label"],
             "production_candidate": r["production_candidate"],
             "h10_candidate": r["h10_candidate"],
             "h10_status": r["h10_status"]}
            for r in assessed
            if r["production_candidate"] != r["h10_candidate"]
        ],
        "notice": (
            "Only candidate detection, NOT executed actions, model quality, "
            "or authorization. No transcript text is included in report."
        ),
    }
