"""S5: explicit per-utterance Whisper language selection (offline, deterministic).

'fixed' preserves Satou's proven Indonesian baseline. 'auto' requests
Whisper's own language detection on each utterance. Neither mode uses
a second LLM or silently translates Indonesian/English speech.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

ALLOWED_MODES = frozenset({"fixed", "auto"})
ALLOWED_LANGUAGES = frozenset({"id", "en"})


@dataclass(frozen=True)
class LanguagePlan:
    mode: str
    whisper_language: str | None


def language_plan(mode: str = "fixed", fixed_language: str = "id") -> LanguagePlan:
    """Invalid configuration fails closed to the original language baseline."""
    normalized_mode = mode.strip().lower() if isinstance(mode, str) else "fixed"
    if normalized_mode not in ALLOWED_MODES:
        normalized_mode = "fixed"
    normalized_lang = fixed_language.strip().lower() if isinstance(fixed_language, str) else "id"
    if normalized_lang not in ALLOWED_LANGUAGES:
        normalized_lang = "id"
    return LanguagePlan(
        mode=normalized_mode,
        whisper_language=None if normalized_mode == "auto" else normalized_lang,
    )


def detection_summary(info: Any, *, mode: str) -> str:
    """Diagnostic only; confidence is NOT a transcript accuracy probability."""
    if mode != "auto":
        return "fixed language; automatic detection disabled"
    lang = getattr(info, "language", None)
    probability = getattr(info, "language_probability", None)
    if not isinstance(lang, str) or not lang:
        return "auto language: unavailable"
    if isinstance(probability, (int, float)) and 0 <= probability <= 1:
        return f"auto language: {lang} (detection score {probability:.2f}; NOT correctness)"
    return f"auto language: {lang} (detection score unavailable)"
