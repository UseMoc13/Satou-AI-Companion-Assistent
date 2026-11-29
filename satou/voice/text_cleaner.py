"""Convert a visual/chat answer into a natural spoken version.

The terminal/UI keeps the original text. Only the string passed to a
speech synthesizer is cleaned, so emoji names and Markdown are not read aloud.
"""
from __future__ import annotations

import re


# Emoji pictographs, flags, modifiers, dingbats, and joined emoji sequences.
# Keep ordinary punctuation, accented letters, numbers and Asian scripts.
_EMOJI = re.compile(
    "[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0E\uFE0F\u200D\u20E3\U0001F3FB-\U0001F3FF]"
)


def speech_text(text: str) -> str:
    """Prepare chat output for any TTS backend, without editing the chat text."""
    if not text:
        return ""
    from satou.voice.markdown_speech_h39ne1f13 import markdown_to_speech
    # Keep original model/ChatPanel content untouched; audio only.
    value = _EMOJI.sub("", markdown_to_speech(text))
    # Links: read their label, not the URL. Standalone URLs are not spoken.
    value = re.sub(r"\[([^\]]+)\]\((?:https?://|www\.)[^)]*\)", r"\1", value)
    value = re.sub(r"https?://\S+|www\.\S+", " ", value)
    # Remove fenced-code lines and Markdown formatting, not their prose.
    value = re.sub(r"(?m)^\s*```[^\n]*$", " ", value)
    value = re.sub(r"(?m)^\s{0,3}#{1,6}\s+", "", value)
    value = re.sub(r"(?m)^\s*[-*+]\s+", "", value)
    value = re.sub(r"(?m)^\s*\d+[.)]\s+", "", value)
    value = re.sub(r"[\*`_~]", "", value)
    # Leftover isolated symbol-only segments should not become spoken words.
    value = re.sub(r"\s+([!?.,:;])", r"\1", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value
