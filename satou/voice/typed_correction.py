"""E5g-d0: bounded terminal input for explicitly typed voice-transcript fixes.

This never asks a model to infer the correction, writes no vocabulary,
stores no user text, runs no shell command, and is only active inside the
existing user-requested voice confirmation step. The engine may echo text
back to the *local terminal* while the user explicitly types it.
"""
from __future__ import annotations

import unicodedata

MAX_CORRECTION_CHARS = 500


def validate_typed_correction(value: object) -> str | None:
    """Return a one-line utterance or None; do not silently reinterpret text."""
    if type(value) is not str or len(value) > MAX_CORRECTION_CHARS:
        return None
    # Reject control, formatting/BiDi, line/paragraph separators, including
    # Unicode surrogates. No pasted multiline command can be submitted.
    if any(unicodedata.category(ch).startswith("C") or
           unicodedata.category(ch) in {"Zl", "Zp"} for ch in value):
        return None
    text = value.strip()
    return text if text else None


class TypedCorrectionBuffer:
    """Pure single-line editor; the engine owns Windows console I/O."""

    def __init__(self) -> None:
        self._text = ""

    @property
    def text(self) -> str:
        return self._text

    def clear(self) -> None:
        self._text = ""

    def feed(self, char: str) -> tuple[str, str | None]:
        """Return (echo|backspace|submit|invalid|cancel|limit|ignore, value)."""
        if type(char) is not str or len(char) != 1:
            return "ignore", None
        if char in ("\r", "\n"):
            result = validate_typed_correction(self._text)
            return ("submit", result) if result is not None else ("invalid", None)
        if char in ("\x1b", "\x03"):
            return "cancel", None
        if char == "\x08":
            if self._text:
                self._text = self._text[:-1]
                return "backspace", None
            return "ignore", None
        if (unicodedata.category(char).startswith("C") or
                unicodedata.category(char) in {"Zl", "Zp"}):
            return "ignore", None
        if len(self._text) >= MAX_CORRECTION_CHARS:
            return "limit", None
        self._text += char
        return "echo", char
