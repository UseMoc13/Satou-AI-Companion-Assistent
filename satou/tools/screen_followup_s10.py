"""S10.5-A: short-lived, session-only screen text follow-up reference.

No OCR content, screenshots, file paths or screen coordinates are stored.
This carries a user-approved *search label*, not verified screen content,
permission, app focus or a cached result. Every follow-up is a fresh scan
with separate TARGET/YA consent.
"""
from __future__ import annotations

import re
import time

from satou.tools.ui_accessibility import validate_ui_query

# Fully anchored references only. No guessing "itu" in general chat.
_FOLLOWUP = re.compile(
    r"^(?:(?:satou|tolong|coba)\s*[,!:]?\s*)?"
    r"(?:cari|carikan|temukan|find|locate|cek|periksa)\s+"
    r"(?:(?:teks|text|tulisan|kata|label)\s+)?"
    r"(?:yang\s+sama|yang\s+tadi|yang\s+sebelumnya|tadi|sebelumnya|same\s+text|same\s+label)\s+"
    r"(?:di|pada|dalam|on|in)\s+"
    r"(?:layar(?:\s+(?:ini|lain))?|jendela(?:\s+(?:ini|lain))?|"
    r"aplikasi\s+ini|screen|window)(?:\s+(?:ini|lain))?\s*[.!?]*$",
    re.IGNORECASE,
)


def is_screen_followup(text: object) -> bool:
    if not isinstance(text, str) or len(text) > 180 or "\n" in text or "\r" in text:
        return False
    return _FOLLOWUP.fullmatch(" ".join(text.split())) is not None


class ScreenTargetContext:
    """Volatile single label, expiry measured by monotonic clock.

    Doesn't persist across process restarts and intentionally never retains
    the OCR matches or window geometry. A different app is NOT trusted:
    fresh target acceptance and fresh capture consent are required.
    """

    def __init__(self, *, lifetime_seconds: float = 120.0, clock=None):
        if not 1 <= lifetime_seconds <= 300:
            raise ValueError("Invalid target context lifetime")
        self._clock = clock or time.monotonic
        self._lifetime = lifetime_seconds
        self._label: str | None = None
        self._expires_at = 0.0

    def remember_found_target(self, text: str) -> None:
        query = validate_ui_query(text)
        self._label = query
        self._expires_at = self._clock() + self._lifetime

    def current_target(self) -> str | None:
        if self._label is None:
            return None
        if self._clock() >= self._expires_at:
            self.clear()
        return self._label

    def clear(self) -> None:
        self._label = None
        self._expires_at = 0.0


def assistant_screen_context(assistant) -> ScreenTargetContext | None:
    """Only create context when explicitly enabled; never write to disk."""
    if not getattr(assistant.settings, "contextual_screen_followups_enabled", False):
        return None
    context = getattr(assistant, "_screen_target_context_s10_5", None)
    if context is None:
        context = ScreenTargetContext()
        assistant._screen_target_context_s10_5 = context
    return context
