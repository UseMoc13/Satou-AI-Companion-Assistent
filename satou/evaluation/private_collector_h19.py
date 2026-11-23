"""H19: explicit, offline, single-operator collection of H18 PRIVATE evidence.

Never initiates recording, observes a chat, contacts an LLM/network,
scores routing, or reads a workspace tool. Only stores what the
operator manually enters in gitignored data/h18. Existing H18
validators are reused *before* atomically replacing a JSONL file.

Do not run two collector processes against the same file at once:
atomic replacement prevents partial files, not concurrent lost updates.
A frozen dataset cannot be appended to.
"""
from __future__ import annotations

from collections import Counter
import json
import os
from pathlib import Path
import secrets
import tempfile

from satou.evaluation.private_holdout_h18 import (
    LABELS, LOCALES, SOURCES, freeze_path, load_private_turns,
)
from satou.evaluation.companion_review_h18 import load_reviews


_FILENAME = {
    "utterance": "holdout.jsonl",
    "companion": "companion_reviews.jsonl",
}


def _target(root: Path, kind: str) -> Path:
    if kind not in _FILENAME:
        raise ValueError("Invalid evidence kind")
    root = Path(root)
    if root.is_symlink() or root.parent.is_symlink():
        raise ValueError("Symlinked private data folder is not permitted")
    return root / _FILENAME[kind]


def _validator(kind: str):
    return load_private_turns if kind == "utterance" else load_reviews


def append_private_record(root: Path, kind: str, record: dict) -> int:
    """Validate all candidate bytes BEFORE replacing private JSONL.

    Returns number of records stored; errors never include raw user text.
    """
    target = _target(root, kind)
    if target.is_symlink():
        raise ValueError("Private evidence file cannot be a symlink")
    if freeze_path(target).exists():
        raise ValueError("Dataset is already frozen; start a new dataset")
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and not target.is_file():
        raise ValueError("Evidence target is not a regular file")
    old = target.read_bytes() if target.exists() else b""
    if old and not old.endswith(b"\n"):
        raise ValueError("Existing JSONL needs a final newline before appending")
    candidate = old + (json.dumps(record, ensure_ascii=False, separators=(",", ":"))
                       + "\n").encode("utf-8")
    scratch = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=target.parent, prefix=".h19-evidence-",
            suffix=".tmp", delete=False,
        ) as handle:
            scratch = Path(handle.name)
            handle.write(candidate)
            handle.flush()
            os.fsync(handle.fileno())
        rows, _ = _validator(kind)(scratch)
        # Check again after validation: no modification of a frozen file.
        if freeze_path(target).exists():
            raise ValueError("Dataset became frozen during collection")
        os.replace(scratch, target)
        return len(rows)
    finally:
        if scratch is not None:
            scratch.unlink(missing_ok=True)


def private_collection_status(root: Path) -> dict:
    """Aggregate counts only; no actual utterance or rating is returned."""
    entries = {}
    for kind in ("utterance", "companion"):
        target = _target(root, kind)
        if target.is_symlink():
            raise ValueError("Private evidence file cannot be a symlink")
        if target.exists():
            rows, _ = _validator(kind)(target)
        else:
            rows = []
        if kind == "utterance":
            labels = Counter(item.label for item in rows)
            entries[kind] = {
                "rows": len(rows), "frozen": freeze_path(target).exists(),
                "labels": {key: labels[key] for key in LABELS},
                "sources": dict(Counter(item.source for item in rows)),
                "ready_to_freeze_first_review": (
                    len(rows) >= 100 and all(labels[label] >= 10 for label in LABELS)
                ),
            }
        else:
            chars = Counter(item["character"] for item in rows)
            entries[kind] = {
                "rows": len(rows), "frozen": freeze_path(target).exists(),
                "characters": {key: chars[key] for key in ("satou", "capri")},
                "ready_to_freeze_first_review": (
                    len(rows) >= 30 and chars["satou"] >= 10 and chars["capri"] >= 10
                ),
            }
    return entries


def fresh_record_id(kind: str) -> str:
    """Unique opaque ID; no private text or timestamp embedded in it."""
    if kind not in _FILENAME:
        raise ValueError("Invalid evidence kind")
    return ("u_" if kind == "utterance" else "r_") + secrets.token_hex(8)


def make_utterance_record(text: str, label: str, source: str, locale: str) -> dict:
    """No guessing labels; independent manual reviewer supplies each field."""
    return {"id": fresh_record_id("utterance"), "text": text, "label": label,
            "source": source, "locale": locale}


def make_companion_record(character: str, channel: str, locale: str,
                          naturalness: str, persona: str, relevance: str,
                          unsolicited: str, short: str) -> dict:
    """No raw Satou/Capri reply stored in the ratings dataset."""
    try:
        values = (int(naturalness), int(persona), int(relevance))
    except (ValueError, TypeError) as exc:
        raise ValueError("Ratings must be integers from 1 to 5") from exc
    if (any(type(x) is not int or not 1 <= x <= 5 for x in values)
            or unsolicited not in ("y", "n")
            or short not in ("y", "n")):
        raise ValueError("Invalid ratings or yes/no choice")
    return {
        "id": fresh_record_id("companion"),
        "locale": locale, "channel": channel, "character": character,
        "naturalness": values[0],
        "persona_consistency": values[1],
        "context_relevance": values[2],
        "unsolicited_offer": unsolicited == "y",
        "overly_short": short == "y",
    }
