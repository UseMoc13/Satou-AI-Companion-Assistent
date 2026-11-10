"""E5g-d3: opt-in, narrow named-entity uncertainty cues for voice review.

No guessing the canonical entity, lexicon write, fuzzy replacement or
inference. A cue can only request the existing user-controlled F7/F8/F9/ESC
review; a novel name is *not* inherently incorrect.
"""
from __future__ import annotations

import re

MAX_REVIEW_TEXT = 500
_GAME_CONTEXT = re.compile(r"\b(?:game|games|permainan|seri)\b", re.IGNORECASE)
_GAME_NEAR_MISSES = (
    re.compile(r"\b(?:arknight|arc\s+knight|art\s+knights?|arkenai|arcernay|art\s+kenai)\b", re.IGNORECASE),
    re.compile(r"\b(?:blas\s+blue|blast\s+blue|blas\s+buk|bless\s+blue)\b", re.IGNORECASE),
    re.compile(r"\bholonai\b", re.IGNORECASE),
)
_HOLLOW_NIGHT = re.compile(r"\bhollow\s+night\b", re.IGNORECASE)
_DATABASE_CONTEXT = re.compile(r"\b(?:database|basis\s+data)\b", re.IGNORECASE)
_POSTGRES_MISHEARD = re.compile(
    r"\b(?:post\s+3\s+s?k?l|post[\s-]*create\s+s?k?l)\b",
    re.IGNORECASE,
)


def entity_review_reason(text: object) -> str | None:
    """Identify observed *possible* near-misses, never repair the input.

    This is not a vocabulary classifier or a confidence estimate. Only
    patterns independently seen in the owner's voice tests are considered.
    A new name (e.g. ZELE) does not force review.
    """
    if type(text) is not str or len(text) > MAX_REVIEW_TEXT or not text.strip():
        return None
    if _HOLLOW_NIGHT.search(text):
        return "possible_hollow_title"
    if _GAME_CONTEXT.search(text) and any(p.search(text) for p in _GAME_NEAR_MISSES):
        return "possible_game_title"
    if _DATABASE_CONTEXT.search(text) and _POSTGRES_MISHEARD.search(text):
        return "possible_database_term"
    return None
