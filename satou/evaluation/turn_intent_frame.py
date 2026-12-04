"""H4 evaluation-only intent framing: static, local, conservative policy.

Never call this module from production. It does not generate or rewrite
model outputs, access user state, or infer a personal preference.
"""
from __future__ import annotations

import re

from satou.memory.dialogue_intent import classify_dialogue_intent


_LISTEN = re.compile(
    r"\b(?:hanya|cuma|sekadar|cuman)\s+(?:ingin|mau|pengen)\s+"
    r"(?:bercerita|cerita|curhat|berbagi)\b"
    r"|\b(?:tidak|belum|nggak|gak|ga)\s+(?:minta|meminta|butuh|perlu)\s+"
    r"(?:solusi|saran|bantuan|nasihat)\b", re.I,
)
_CORRECTION = re.compile(
    r"\b(?:maksudku|maksud saya|sebenarnya|yang benar|"
    r"bukan (?:proyek|projek|project|tugas|aplikasi|itu|yang)|"
    r"(?:itu|ini) (?:proyek|projek|project|tugas|aplikasi) baru|"
    r"(?:proyek|projek|project|tugas|aplikasi) ini berbeda|"
    r"yang (?:tadi|kemarin) (?:berbeda|lain)|"
    r"aku (?:keliru|salah)|koreksi)\b", re.I,
)
_QUESTION = re.compile(r"[?？]")


def turn_act(message: str) -> str:
    """Classify a *single* fictional test turn; never inspect prior memory.

    Prefer a generic class when a turn is long, quoted or ambiguous.
    A later implementation would need independently validated intent logic.
    """
    if (type(message) is not str or not 1 <= len(message) <= 280
            or any(mark in message for mark in ('"', "\n", "\r", ";"))):
        return "other"
    if _LISTEN.search(message) and not _QUESTION.search(message):
        return "listening"
    if _CORRECTION.search(message) and not _QUESTION.search(message):
        return "correction"
    base = classify_dialogue_intent(message)
    if base == "explicit_request":
        return "explicit_help"
    if base == "activity_update":
        return "activity_update"
    return "other"


_FRAMES = {
    "activity_update": (
        "TINDAK TUTUR SAAT INI: laporan aktivitas, BUKAN permintaan bantuan. "
        "Jawab dengan SATU kalimat yang memperhatikan SATU rincian yang "
        "benar-benar disebut pengguna. Tidak ada pertanyaan, tawaran bantuan, "
        "ide lanjutan, asumsi emosi, atau pujian berlebihan. Jika ini "
        "pengulangan pesan yang sama, cukup beri tanggapan singkat tanpa "
        "menyamakan pengulangan dengan kemajuan baru. Hindari sapaan baru."
    ),
    "correction": (
        "TINDAK TUTUR SAAT INI: pengguna mengoreksi atau membedakan konteks. "
        "Akui koreksi secara eksplisit dan singkat. Perbarui pemahaman "
        "dengan informasi pada pesan ini; jangan mengarang nama proyek, "
        "menarik proyek lama, menebak rincian, menanya kembali, atau "
        "menawarkan solusi. Biarkan pengguna melanjutkan ceritanya."
    ),
    "listening": (
        "TINDAK TUTUR SAAT INI: pengguna ingin bercerita tanpa solusi. "
        "Terima permintaan tersebut dengan hangat dan ringkas, jangan "
        "memberi saran, pertanyaan, tawaran bantuan, atau pujian generik. "
        "Tanggapi hal yang disebutkan saja."
    ),
    "explicit_help": (
        "TINDAK TUTUR SAAT INI: permintaan bantuan eksplisit. "
        "Jawab substansial dan akurat sesuai pertanyaan; jelaskan langkah "
        "atau contoh praktis bila relevan. Jangan batasi jawabannya "
        "menjadi satu kalimat hanya karena sebelumnya pengguna bercerita. "
        "Tanyakan klarifikasi hanya jika informasi wajib tidak tersedia."
    ),
    "other": (
        "TINDAK TUTUR SAAT INI belum pasti. Tanggapi tepat pesan terbaru "
        "secara alami tanpa memaksa sesi tanya-jawab atau asumsi pribadi. "
        "Jangan menyatakan tindakan komputer sudah terjadi."
    ),
}


def turn_frame(message: str) -> tuple[str, str]:
    """Return only fixed, bounded instructions, not interpolated user text."""
    act = turn_act(message)
    return act, _FRAMES[act]
