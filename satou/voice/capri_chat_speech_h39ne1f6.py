"""H39-NE1F.6: Capri typed-chat speech selection, strictly local and extractive.

The entire model answer is published to ChatPanel BEFORE this policy is used.
No model call, Groq transport, memory, file, camera, tool, or background
summary generation is performed. 'smart_summary' is an explicitly labelled
spoken PREVIEW extracted from the existing answer, not a new AI answer.
A voice setting never grants a cloud permission.
"""
from __future__ import annotations

import re

_MODES = frozenset(("full", "smart_summary", "chat_only", "guided"))
_MIN_LONG_CHARS = 480
_MAX_PREVIEW_CHARS = 320

_FENCED = re.compile(r"(?ms)^\s*\x60{3}[^\n]*\n.*?^\s*\x60{3}\s*$")
_LINK = re.compile(r"\[([^\]\n]{1,80})\]\(https?://[^)\s]+\)")
_HEADING = re.compile(r"^\s*#{1,6}\s*")
_LIST = re.compile(r"^\s*(?:[-*+]\s+|\d{1,2}[.)]\s+)")
_INLINE = re.compile(r"(?<!\w)[*_]{1,2}|[*_]{1,2}(?!\w)|\x60")
_SPACES = re.compile(r"\s+")


def _spoken_preview(answer: str) -> str:
    """Read the start of the answer, not a synthesized or inferred summary."""
    safe = _FENCED.sub("", answer)
    pieces = []
    for raw in safe.splitlines():
        line = _HEADING.sub("", raw)
        line = _LIST.sub("", line)
        line = _LINK.sub(r"\1", line)
        line = _INLINE.sub("", line)
        line = _SPACES.sub(" ", line).strip()
        if (not line or line.startswith(("SELECT ", "INSERT ", "UPDATE ",
                                        "DELETE ", "EXPLAIN (", ">>>", "$ "))
                or line.count("|") > 1 or line.startswith("\x60\x60\x60")):
            continue
        # Avoid reading huge one-line blobs, code, or URLs to the listener.
        if len(line) > 700 or "http://" in line or "https://" in line:
            continue
        pieces.append(line)
        if len(pieces) >= 5:
            break
    if not pieces:
        return ""
    preview = ""
    for piece in pieces:
        addition = ((" " if preview else "") + piece)
        if len(preview) + len(addition) > _MAX_PREVIEW_CHARS:
            if not preview:
                # Word boundary; ellipsis signals a quotation was shortened.
                preview = piece[:_MAX_PREVIEW_CHARS].rsplit(" ", 1)[0] + "…"
            break
        preview += addition
        if len(preview) >= 180:
            break
    return preview


def plan_capri_chat_speech(settings, answer: str) -> tuple[str, str]:
    """Return (spoken_text, applied_mode). Fail to legacy full on invalid config.

    Capri-only typed chat; caller must always publish the full original
    answer independently. 'chat_only' avoids TTS entirely. Other characters
    and short-answer behavior remain unchanged.
    """
    if type(answer) is not str:
        raise TypeError("answer must be str")
    if getattr(settings, "character_id", None) != "capri":
        return answer, "full"
    mode = getattr(settings, "capri_chat_speech_mode", "full")
    if type(mode) is not str or mode not in _MODES:
        return answer, "full"
    if mode == "chat_only":
        return "", "chat_only"
    if mode == "guided":
        # NE1F.7 guided sessions are owned by VoiceEngine, not this pure
        # stateless fallback. Other callers must never invent a dialogue.
        return answer, "full"
    if mode == "full" or len(answer) < _MIN_LONG_CHARS:
        return answer, "full"
    preview = _spoken_preview(answer)
    if not preview:
        return answer, "full"
    return ("Ini cuplikan jawabanku. " + preview
            + " Penjelasan lengkapnya ada di chat."), "smart_summary"
