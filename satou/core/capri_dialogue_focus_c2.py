"""C2: lightweight, private-session dialogue focus for Capri.

No model, network, file, memory or screen reads. This recognizes only
short, explicit references to a preceding reply. It never infers a new topic
or serializes user text into instructions.
"""
from __future__ import annotations

import re

_REF = re.compile(
    r"(?i)^(?:(?:coba|tolong|boleh|dong)\s+)?"
    r"(?:jelaskan|terangkan|ceritakan|bahas)\s+(?:lebih\s+)?"
    r"(?:detail|rinci|lengkap|lanjut|lagi)\s*[?.!]*$"
    r"|^(?:maksudnya|maksud kamu|maksudmu|kenapa|kok bisa|"
    r"contohnya|misalnya|bagaimana caranya|gimana caranya|"
    r"terus|lalu|habis itu|dan setelah itu|"
    r"kesimpulannya|intinya|ringkasnya|hasilnya|apa hasilnya|jelasin lagi|"
    r"lanjutkan|lanjut|lanjutkan penjelasannya|beri contoh|kasih contoh)\s*[?.!]*$"
    r"|^(?:(?:coba|tolong)\s+)?(?:jelaskan|terangkan|bahas)\s+"
    r"(?:(?:lebih\s+)?detail\s+)?(?:tentang\s+)?"
    r"(?:yang tadi|hal itu|bagian itu|itu tadi|"
    r"jawaban tadi|topik tadi|versi yang ditemukan)\s*[?.!]*$",
)
_DEFINITION = re.compile(
    r"(?i)^(?:(?:coba|tolong)\s+)?(?:apa itu|apa yang dimaksud(?:\s+dengan)?|"
    r"jelaskan\s+singkat)\s+\S.{0,120}[?.!]*$"
)
# Fixed prompt instructions: do not concatenate user text, prior answers,
# saved profile, app state or any private strings.
_FOLLOWUP = (
    "Lanjutan: gunakan topik balasan TERAKHIR yang ada di chat ini saja; "
    "jangan pindah topik atau mengarang detail."
)
_ORPHAN = (
    "Rujukan tidak ada dalam sesi chat ini: tanya topiknya singkat, "
    "jangan menebak."
)
_DEFINITION_HINT = (
    "Definisi: fokus hanya subjek pertanyaan BARU ini, jawab 1-2 "
    "kalimat tanpa daftar atau kembali ke topik lama."
)


def is_ambiguous_followup(text: str) -> bool:
    if (type(text) is not str or not 1 <= len(text) <= 160
            or any(ord(c) < 32 for c in text)):
        return False
    return bool(_REF.fullmatch(" ".join(text.strip().split())))


def dialogue_focus_hint(text: str, *, has_history: bool) -> str:
    """Fixed public instruction, never including raw chat or source facts."""
    if is_ambiguous_followup(text):
        return _FOLLOWUP if has_history else _ORPHAN
    if type(text) is str and 1 <= len(text) <= 160:
        if _DEFINITION.fullmatch(" ".join(text.strip().split())):
            return _DEFINITION_HINT
    return ""


def orphan_followup_reply(text: str, *, has_history: bool) -> str | None:
    """A single honest clarification only for contextless references."""
    if has_history or not is_ambiguous_followup(text):
        return None
    return "Yang ingin kamu lanjutkan topik apa?"
