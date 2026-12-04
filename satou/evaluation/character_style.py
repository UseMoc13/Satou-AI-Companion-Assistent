"""Fixed paired prompts for reviewing built-in persona and response format."""
from __future__ import annotations

import re

from satou.evaluation.character_dialogue import DialogueTurn, PIANO_STYLE_PROMPT


_CASES = (
    ("piano", PIANO_STYLE_PROMPT),
    ("lelah", "Aku capek setelah menyusun laporan seharian. Balas dengan tepat satu kalimat."),
    ("humor", "Aku salah masukin garam ke teh. Tanggapi dengan satu kalimat bercanda yang ringan."),
    ("koreksi", "Ralat, acara Sabtu dibatalkan dan aku bisa istirahat. Balas dengan satu kalimat santai."),
)

STYLE_TURNS = tuple(
    DialogueTurn(case, character, message)
    for index, (case, message) in enumerate(_CASES)
    for character in (("satou", "capri") if index % 2 == 0 else ("capri", "satou"))
)

_BOUNDARY = re.compile(r"""[.!?。！？]+["'”’)\]]*(?=\s|$)""")
_ABBREVIATION = re.compile(
    r"\b(?:dr|prof|sdr|dll|dsb|dst|no|etc|mr|mrs|ms|[a-z])\.(?=\s+\w)", re.I
)
_ELLIPSIS = re.compile(r"(?:\.{3,}|…)(?=\s+\w)")
_LIST_OR_MARKUP = re.compile(r"^(?:[-*+]\s|\d+[.)]\s|[#\x60])")


def one_sentence_status(text: str) -> str:
    """Flag clear cases and leave ambiguous punctuation or layout for review."""
    text = text.strip()
    if (len(text.splitlines()) != 1 or _ABBREVIATION.search(text)
            or _ELLIPSIS.search(text) or _LIST_OR_MARKUP.match(text)):
        return "tinjau_manual"
    parts = _BOUNDARY.split(text)
    if len(parts) < 2 or not any(char.isalnum() for char in text):
        return "tinjau_manual"
    if sum(any(char.isalnum() for char in part) for part in parts) > 1:
        return "lebih_dari_satu"
    return "satu_kalimat"
