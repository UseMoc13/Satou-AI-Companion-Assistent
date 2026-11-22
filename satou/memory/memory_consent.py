"""S13-D2C3B: user-only, local opt-out signals for durable memory.

A direct user's negative instruction overrides automatic memory, suggestions,
conversation logs, and persistent character history for that turn. It does
not erase earlier memory or modify existing manual facts.
"""
from __future__ import annotations

import re

# Deliberately conservative: matching an opt-out inside a user turn is enough
# to avoid saving. Never use tool, model, web or OCR text as a consent source.
_NO_SAVE = re.compile(
    r"\b(?:"
    r"jangan\s+(?:(?:di|kau|kamu)\s*)?(?:simpan|simpen|ingat|inget|catat)|"
    r"(?:nggak|ngga|gak|gk|ga|enggak|tidak|tak)\s+(?:usah|perlu)\s+"
    r"(?:di\s*)?(?:simpan|simpen|ingat|inget|catat)|"
    r"(?:nggak|ngga|gak|gk|ga|enggak|tidak|tak)\s+(?:di\s*)?(?:simpan|simpen|ingat|inget|catat)|"
    r"gausah\s+(?:di\s*)?(?:simpan|ingat)|"
    r"off[\s-]+the[\s-]+record|"
    r"jangan\s+masuk(?:kan)?\s+(?:ke|dalam)\s+memori"
    r")\b",
    flags=re.IGNORECASE,
)


def no_memory_requested(message: str) -> bool:
    """Strict local user-utterance check; not a generic instruction parser."""
    return type(message) is str and bool(_NO_SAVE.search(message[:4000]))


def auto_memory_authorized(settings) -> bool:
    """An independent opt-in *in addition to* earlier conversational mode."""
    return (getattr(settings, "character_id", "") in ("satou", "capri")
            and getattr(settings, "memory_suggest_enabled", False) is True
            and getattr(settings, "memory_conversational_enabled", False) is True
            and getattr(settings, "memory_auto_save_enabled", False) is True
            and getattr(settings, "companion_auto_capture", False) is False)
