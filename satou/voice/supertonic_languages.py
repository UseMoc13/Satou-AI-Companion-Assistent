"""Conservative ID/EN segment planner for local multilingual TTS.

Rule-based and deterministic: punctuation clauses only. Unknown words keep the
default Indonesian accent; no LLM or external language detector is invoked.
"""
from __future__ import annotations

import re

_ENGLISH = frozenset("the a an i you we they he she it are is am will can would could should then and but let's let us our your my with to for from in on at this that there here today tomorrow hello hi thanks thank please continue play game work next now after before".split())
_INDONESIAN = frozenset("aku saya kamu kita kalian dia ini itu yang dan atau dengan untuk dari di ke pada hari bisa mau ingin lanjut bermain belajar kerja tolong bantu halo terima kasih sekarang besok nanti ada sudah sedang akan".split())
_SPLIT = re.compile(r"(?<=[.!?;])\s+|(?<=,)\s+(?=(?:then|and|but|after|before|selanjutnya|lalu|kemudian)\b)", re.IGNORECASE)
_WORD = re.compile(r"[A-Za-z']+")


def segment_languages(text: str, mode: str = "auto", default: str = "id") -> list[tuple[str, str]]:
    """Return (language, text) pairs, retaining the original words and order."""
    if mode not in {"auto", "id", "en", "na"}:
        raise ValueError("Supertonic language mode: auto, id, en or na")
    if default not in {"id", "en"}:
        raise ValueError("Default language must be id or en")
    if not isinstance(text, str) or not text.strip():
        return []
    if mode != "auto":
        return [(mode, text.strip())]
    parts = [part.strip() for part in _SPLIT.split(text.strip()) if part.strip()]
    output: list[tuple[str, str]] = []
    previous = default
    for part in parts:
        words = [w.lower() for w in _WORD.findall(part)]
        en_score = sum(w in _ENGLISH for w in words)
        id_score = sum(w in _INDONESIAN for w in words)
        # Require evidence of a phrase, not a single borrowed technical word.
        if en_score >= 2 and en_score > id_score:
            language = "en"
        elif id_score >= 2 and id_score >= en_score:
            language = "id"
        else:
            language = previous
        if output and output[-1][0] == language:
            output[-1] = (language, output[-1][1] + " " + part)
        else:
            output.append((language, part))
        previous = language
    return output
