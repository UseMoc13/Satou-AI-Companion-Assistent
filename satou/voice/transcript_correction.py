"""Conservative, auditable corrections for high-frequency Indonesian STT errors.

Only exact short expressions are corrected; free-form dictation is untouched.
This is *not* a general spelling or intent correction system.
"""
from __future__ import annotations

import re

# Review each alias: it must have one overwhelmingly likely interpretation.
_PHRASES = {
    "para kanalkan dirimu": "perkenalkan dirimu",
    "per kanalkan dirimu": "perkenalkan dirimu",
    "perkenal kan dirimu": "perkenalkan dirimu",
}


def normalize_transcript(text: str, enabled: bool = True) -> tuple[str, bool]:
    """Return (text, changed), preserving trailing punctuation and case elsewhere."""
    if not text or not enabled:
        return text, False
    candidate = text.strip()
    match = re.fullmatch(r"([\w\s]+)([.!?]*)", candidate, flags=re.UNICODE)
    if not match:
        return text, False
    phrase, punctuation = match.groups()
    canonical = _PHRASES.get(" ".join(phrase.casefold().split()))
    if canonical is None:
        return text, False
    return canonical.capitalize() + punctuation if phrase[:1].isupper() else canonical + punctuation, True
