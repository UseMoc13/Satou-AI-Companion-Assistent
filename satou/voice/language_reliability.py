"""S6a: conservative confirmation gate for unreliable auto language detection.

Only applies when the user explicitly selected Whisper's auto mode.
This is a heuristic, not a language classifier or transcript correctness score.
"""
from __future__ import annotations

from math import isfinite


def needs_language_confirmation(
    mode: str,
    detected_language: str | None,
    probability: float | None,
    *,
    enabled: bool = True,
    threshold: float = 0.45,
) -> bool:
    """Ask for confirmation on unsupported/weak auto language detection.

    Never silently replace, retry, translate, or discard a transcript.
    Fail closed (ask) for missing/invalid auto metadata.
    """
    if not enabled or mode != "auto":
        return False
    if not isinstance(detected_language, str) or detected_language.lower() not in {"id", "en"}:
        return True
    if isinstance(probability, bool) or not isinstance(probability, (int, float)):
        return True
    score = float(probability)
    if not isfinite(score) or not 0 <= score <= 1:
        return True
    return score < threshold
