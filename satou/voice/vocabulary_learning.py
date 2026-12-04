"""S4 local-only approved speech aliases.

Stores *only* a heard phrase and its confirmed canonical name, never audio
or full transcripts. All writes are initiated from an explicit F8 approval.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
from typing import Any

MAX_ALIASES = 200
MAX_FILE_BYTES = 65536
DEFAULT_PATH = Path(__file__).resolve().parents[2] / "data" / "vocabulary" / "learned_aliases.json"


def _valid_text(value: object, limit: int = 100) -> bool:
    return (
        isinstance(value, str)
        and 1 <= len(value.strip()) <= limit
        and value == value.strip()
        and not any(ord(c) < 32 for c in value)
        and "\x7f" not in value
    )


def read_learned_aliases(path: Path | str = DEFAULT_PATH) -> list[dict[str, str]]:
    """Fail closed on malformed/oversized data; never load arbitrary content."""
    target = Path(path)
    try:
        if not target.exists():
            return []
        if target.stat().st_size > MAX_FILE_BYTES:
            return []
        doc = json.loads(target.read_text(encoding="utf-8"))
        items = doc.get("confirmed_aliases") if isinstance(doc, dict) else None
        if not isinstance(items, list) or len(items) > MAX_ALIASES:
            return []
        clean = []
        seen = set()
        for item in items:
            if not isinstance(item, dict):
                return []
            heard, canonical = item.get("heard"), item.get("canonical")
            if not _valid_text(heard) or not _valid_text(canonical):
                return []
            key = heard.casefold()
            if key in seen:
                return []
            seen.add(key)
            clean.append({"heard": heard, "canonical": canonical})
        return clean
    except (OSError, ValueError, UnicodeError, TypeError):
        return []


def save_approved_alias(
    heard: str, canonical: str, *,
    catalog: dict[str, Any], path: Path | str = DEFAULT_PATH,
) -> bool:
    """Store one user-approved correction, only for known catalog terms.

    No guessed/new entity or arbitrary phrase can be made a permanent hotword.
    Existing aliases cannot be silently retargeted. Atomic replace avoids a
    partially written file after a crash.
    """
    if not _valid_text(heard) or not _valid_text(canonical) or heard.casefold() == canonical.casefold():
        return False
    known = {
        term.casefold()
        for group in catalog.get("groups", {}).values()
        if isinstance(group, list)
        for term in group
        if isinstance(term, str)
    }
    if canonical.casefold() not in known:
        return False
    target = Path(path)
    previous = read_learned_aliases(target)
    if target.exists() and not previous:
        # An intentionally empty store is valid (after /vocab-forget), while
        # malformed or unreadable files must be preserved, not replaced.
        try:
            if target.stat().st_size > MAX_FILE_BYTES:
                return False
            doc = json.loads(target.read_text(encoding="utf-8"))
            if not (isinstance(doc, dict) and doc.get("confirmed_aliases") == []):
                return False
        except (OSError, ValueError, UnicodeError):
            return False
    for item in previous:
        if item["heard"].casefold() == heard.casefold():
            return item["canonical"].casefold() == canonical.casefold()
    if len(previous) >= MAX_ALIASES:
        return False
    updated = [*previous, {"heard": heard, "canonical": canonical}]
    payload = json.dumps({"version": 1, "confirmed_aliases": updated}, ensure_ascii=False, indent=2) + "\n"
    if len(payload.encode("utf-8")) > MAX_FILE_BYTES:
        return False
    tmp = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", prefix=".satou-vocab-", suffix=".tmp",
            dir=target.parent, delete=False,
        ) as out:
            tmp = Path(out.name)
            out.write(payload)
            out.flush()
            os.fsync(out.fileno())
        tmp.replace(target)
        return True
    except OSError:
        return False
    finally:
        if tmp is not None:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass


def forget_learned_alias(index: int, path: Path | str = DEFAULT_PATH) -> bool:
    """Remove a local alias by 1-based index without touching the starter catalog."""
    target = Path(path)
    items = read_learned_aliases(target)
    if not isinstance(index, int) or isinstance(index, bool) or index < 1 or index > len(items):
        return False
    next_items = items[: index - 1] + items[index:]
    payload = json.dumps({"version": 1, "confirmed_aliases": next_items}, ensure_ascii=False, indent=2) + "\n"
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent, delete=False) as out:
            tmp = Path(out.name)
            out.write(payload)
            out.flush()
            os.fsync(out.fileno())
        tmp.replace(target)
        return True
    except OSError:
        return False
    finally:
        if tmp is not None:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
