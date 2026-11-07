"""Safe answer for minimal game-recognition questions without verified sources.

A small local LLM can confidently blend unrelated game names even when
asked only "Do you know game X?". Answering this narrow conversational
intent does not require inventing game facts or spending search credits.
"""
from __future__ import annotations

import re

_GAME_KNOWLEDGE = re.compile(
    r"^\s*(?:apa(?:kah)?\s+)?(?:(?:kamu|kau|anda|lu)\s+)?"
    r"(?:tahu|tau|mengetahui|kenal|familiar\s+dengan)\s+"
    r"(?:tentang\s+)?(?:game|gim|permainan)\s+"
    r"([A-Za-z0-9][A-Za-z0-9 '&:.\-]{1,65})\s*[?!.]?\s*$",
    re.IGNORECASE,
)


def game_intro_reply(question: str) -> str | None:
    """Respond only to bare recognition questions; never invent facts."""
    if not isinstance(question, str):
        return None
    match = _GAME_KNOWLEDGE.fullmatch(question.strip())
    if not match:
        return None
    title = " ".join(match.group(1).strip(" .!?").split())
    if not title or len(title) > 65:
        return None
    return (
        f"Aku bisa bantu membahas game {title}. Untuk detail faktual "
        "seperti tanggal rilis atau pengembang, sebaiknya aku memeriksa "
        "sumber agar tidak keliru. Kamu ingin tahu bagian apa?"
    )
