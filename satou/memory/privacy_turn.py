"""S13-D2D1 privacy-response guard for direct 'do not remember' turns.

A user veto is honored by storage before/without model inference. For a
simple statement, respond locally without consulting remembered context.
For a real question, allow a local answer while guarding against a model
claiming to have saved memory. Never fabricate a project association.
"""
from __future__ import annotations

import re

from satou.memory.memory_consent import no_memory_requested

# A privacy veto can be appended to a substantive technical request.
# Do not swallow the actual task solely because it includes 'jangan simpan'.
_REQUEST = re.compile(
    r"\b(?:apa|apakah|bagaimana|gimana|kenapa|mengapa|mengapa|siapa|"
    r"tolong|bantu|bantuin|jelaskan|terangkan|buatkan|tuliskan|"
    r"analisis|carikan|caranya|perbaiki|bagaimana\s+cara|"
    r"bisakah|bisa\s+tolong|could|please|help|explain|how|what|why)\b",
    re.IGNORECASE,
)
# Fail closed only on *affirmative* saving/recording claims, not negations.
_SAVED_CLAIM = re.compile(
    r"(?:"
    r"\b(?:sudah|telah|berhasil|baru\s+saja)\s+"
    r"(?:(?:di|ku|aku\s+)?(?:simpan|simpen|catat|ingat|inget|rekam)|"
    r"(?:tersimpan|tercatat))\b|"
    r"\b(?:sudah|telah)\s+(?:masuk|tercatat)\s+(?:ke|di|dalam)\s+memori\b|"
    r"\b(?:kusimpan|kucatat|kuingat|aku\s+simpan|aku\s+catat)\s+"
    r"(?:di|ke|dalam)\s+memori\b|"
    r"\b(?:memori|catatan)\s+(?:sudah|telah)\s+(?:tersimpan|tercatat)\b"
    r")",
    re.IGNORECASE,
)

PRIVACY_GUIDANCE = (
    "\nInstruksi aktif untuk pesan ini: pengguna melarang penyimpanan "
    "('jangan diingat/simpan'). Jangan menyatakan bahwa pesan ini sudah "
    "disimpan, diingat, dicatat, atau bahwa kamu telah mengubah Memory Library. "
    "Jangan mengaitkan proyek atau tugas pengguna dengan nama, institusi, "
    "atau proyek sebelumnya tanpa pengguna menyatakan hubungan itu sekarang. "
    "Jawab permintaan aktual dengan wajar dan ringkas. "
    "Aplikasi mengatur privasi; kamu tidak boleh mengklaim telah melakukan "
    "aksi penyimpanan/penghapusan."
)
_ACK = "Oke, informasi dari pesan ini tidak akan kusimpan sebagai memori baru."


def privacy_statement_reply(message):
    """Answer plain first-person no-save statements without exposing LLM context.

    Return None for substantive requests so the model may answer the task
    under an isolated, guarded prompt instead of silently ignoring it.
    """
    if not no_memory_requested(message):
        return None
    if type(message) is not str or len(message) > 1500:
        return None
    if "?" in message or _REQUEST.search(message):
        return None
    return _ACK


def guard_privacy_answer(answer):
    """Do not expose hallucinated claims of successful persistent writes."""
    if type(answer) is not str or not answer.strip():
        return _ACK
    if _SAVED_CLAIM.search(answer):
        return (
            _ACK + " Aku tidak bisa memastikan detail proyek atau riwayat "
            "lain dari pesan ini. Kalau masih ada pertanyaan teknis, "
            "kirim bagian yang ingin dibantu."
        )
    if answer.lstrip().casefold().startswith(("oke, informasi dari pesan ini",)):
        return answer
    return _ACK + " " + answer.strip()
