"""Conservative contextual expansion for an internet search.

Uses only previous USER messages. Does not reuse assistant replies or private
SQLite memories, and never sends context without showing the final query.
"""
from __future__ import annotations

import re

_GAME = re.compile(r"\b(?i:game|gim|permainan)\s+([A-Za-z][A-Za-z0-9:_'-]{2,}(?:\s+[A-Z][A-Za-z0-9:_'-]+){0,2})")
_FOLLOWUP = re.compile(
    r"\b(?:banner|operator|karakter|character|patch|update|event|rilis|"
    r"release|dlc|selanjutnya|berikutnya|tersebut|itu|kapan|tahun berapa)\b", re.I
)
_STOP = frozenset({"apa", "itu", "yang", "mirip", "dengan", "tentang", "kapan", "rilis", "adalah"})


def resolve_search_context(question: str, history) -> tuple[str, str]:
    """Return (search question, explicit previous user game title or '')."""
    if (not isinstance(question, str) or not _FOLLOWUP.search(question)
            or not isinstance(history, (list, tuple))):
        return question, ""
    # "DLC Hollow Knight Silksong" already names the desired subject.
    # Never mix it with a different game mentioned previously.
    explicit_dlc = re.search(
        r"\b(?:dlc|expansion|ekspansi)\s+([A-Za-z][A-Za-z0-9_-]{2,})",
        question, re.I,
    )
    if explicit_dlc and explicit_dlc.group(1).casefold() not in {
        "baru", "terbaru", "berikutnya", "selanjutnya", "rilis", "untuk",
    }:
        return question, ""
    for turn in reversed((history or [])[-12:]):
        if not isinstance(turn, dict) or turn.get("role") != "user":
            continue
        previous = str(turn.get("content", ""))
        match = _GAME.search(previous)
        if not match:
            continue
        title = match.group(1).strip().rstrip(".,?!")
        if not title or title.lower() in _STOP:
            continue
        # If the current question already specifies that title, do not append.
        if re.search(r"(?<!\w)" + re.escape(title) + r"(?!\w)", question, re.I):
            return question, ""
        # Do not force history into a question naming a different game.
        current_game = _GAME.search(question)
        if current_game:
            return question, ""
        return (question.strip() + " " + title).strip(), title
    return question, ""
