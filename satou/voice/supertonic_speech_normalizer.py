"""Optional spoken-only representation of code punctuation for Supertonic.

Never change the actual LLM response or user-visible transcript. Keep this
intentionally conservative; only isolated pairs of braces/brackets are named.
"""
from __future__ import annotations

import re

_CURLY_PAIR = re.compile(r"(?<!\w)\{\s*\}(?!\w)")
_SQUARE_PAIR = re.compile(r"(?<!\w)\[\s*\](?!\w)")


def speakable_code_symbols(text: str, language: str = "id") -> str:
    """Convert isolated code brace pairs into Indonesian spoken descriptions.

    No rewriting of individual braces, dictionaries, lists or source code.
    """
    if not text:
        return text
    if language == "en":
        curly, square = "opening and closing curly braces", "opening and closing square brackets"
    else:
        curly, square = "kurung kurawal buka dan tutup", "kurung siku buka dan tutup"
    value = _CURLY_PAIR.sub(curly, text)
    value = _SQUARE_PAIR.sub(square, value)
    return value
