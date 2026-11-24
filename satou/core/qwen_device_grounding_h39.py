"""H39-B3.28d — local Qwen device-evidence grounding (opt-in).

Only used by the isolated Groq/Qwen terminal chat fallback. This module
does not read screen/camera/files/memory or invoke any device/tool/model.
Only fixed, public guidance is added to the Qwen system prompt, never the
user's private text. Review flags are descriptive and never rewrite replies.
"""
from __future__ import annotations

import re

_DEVICE_REFERENCE = re.compile(
    r"(?:"
    r"\b(?:layar|monitor|kamera|camera|foto|gambar|screenshot|file|folder)"
    r"\s+(?:saya|aku|ku|gue|gw|kami|kita|punyaku|milikku)\b"
    r"|\b(?:layarku|monitorku|kameraku|fotoku|gambarku|fileku|folderku)\b"
    r"|\b(?:di|pada|dari)\s+(?:layar|monitor|kamera|camera|foto|"
    r"gambar|screenshot|file|folder)\s+(?:ini|saya|aku|ku)\b"
    r")",
    re.I,
)

_PUBLIC_DEVICE_HINT = (
    "KONTEKS PERANGKAT: Kamu belum menerima bukti layar, kamera, file, OCR, "
    "atau hasil tool pada giliran ini. Jangan mengaku telah melihatnya. "
    "Jangan menebak apakah perangkat pengguna HP atau PC, posisi ikon, "
    "notifikasi, aplikasi, kejadian keamanan, atau isi tampilan. "
    "Jelaskan konsep umum bila relevan dalam 2-3 kalimat tanpa daftar "
    "spekulasi; kondisi aktual belum dapat dipastikan tanpa pemeriksaan "
    "terpisah yang diminta dan diizinkan pengguna."
)

# Strict diagnostics: narrow examples that are observable in real transcripts.
_DIRECT_OBSERVATION = re.compile(
    r"\b(?:aku|saya|kami)\s+(?:sudah\s+|tadi\s+|baru\s+)?"
    r"(?:lihat|melihat|memeriksa|mengecek|membaca)\s+"
    r"(?:apa\s+yang\s+ada\s+)?(?:di\s+)?"
    r"(?:layar|monitor|kamera|foto|file)\b",
    re.I,
)
_ASSUMED_MOBILE = re.compile(
    r"\b(?:HP|ponsel|handphone)\s+(?:kamu|mu|anda)\b"
    r"|\blayar\s+(?:HP|ponsel)\s+(?:kamu|mu|anda)\b",
    re.I,
)
_SHARED_SCREEN = re.compile(
    r"\b(?:layar\s+yang\s+(?:udah|sudah)\s+kita\s+(?:lihat|melihat)\s+bareng(?:an)?"
    r"|kita\s+(?:udah|sudah|tadi)\s+(?:lihat|melihat)\s+layar"
    r"|kita\s+(?:lihat|melihat)\s+layar\s+(?:bareng|bersama))\b",
    re.I,
)
_ASSERTED_SECURITY_EVENT = re.compile(
    r"(?:"
    r"(?:fitur\s+keamanan|notifikasi\s+keamanan)\s+"
    r"(?:sedang|sudah|telah)\s+aktif"
    r"|(?:aplikasi|sistem)\s+(?:tertentu\s+)?"
    r"(?:sedang|sudah)\s+(?:merekam|mengakses|menyimpan)"
    r")",
    re.I,
)

_SPECULATIVE_SECURITY = re.compile(
    r"\b(?:kemungkinan\s+besar|pasti|biasanya\s+terjadi)\b"
    r".{0,140}\b(?:fitur\s+keamanan|notifikasi\s+keamanan|"
    r"merekam|mengakses\s+kamera|screenshot\s+disimpan)\b",
    re.I | re.S,
)

_REVIEW_LABELS = frozenset({
    "speculative_security_diagnosis",
    "unsupported_device_observation",
    "assumed_mobile_device",
    "unsupported_shared_screen",
    "unverified_security_event",
})


def needs_device_grounding(text: str) -> bool:
    """Conservatively select personal, device-specific typed messages."""
    return (
        type(text) is str
        and 1 <= len(text) <= 450
        and text == text.strip()
        and "\n" not in text
        and _DEVICE_REFERENCE.search(text) is not None
    )


def fixed_device_grounding_hint(text: str) -> str:
    """Return a fixed public constant or empty string, never private text."""
    return _PUBLIC_DEVICE_HINT if needs_device_grounding(text) else ""


def review_qwen_device_claims(prompt: str, answer: str) -> tuple[str, ...]:
    """Non-blocking, incomplete review of ungrounded device claims.

    No sensor/tool evidence is present on this isolated Qwen fallback path.
    Scores are not a reliable truthfulness or factuality measure.
    """
    if not needs_device_grounding(prompt) or type(answer) is not str:
        return ()
    flags = []
    if _DIRECT_OBSERVATION.search(answer):
        flags.append("unsupported_device_observation")
    if _ASSUMED_MOBILE.search(answer) and not re.search(
        r"\b(?:HP|ponsel|handphone)\b", prompt, re.I
    ):
        flags.append("assumed_mobile_device")
    if _SHARED_SCREEN.search(answer):
        flags.append("unsupported_shared_screen")
    if _ASSERTED_SECURITY_EVENT.search(answer):
        flags.append("unverified_security_event")
    if _SPECULATIVE_SECURITY.search(answer):
        flags.append("speculative_security_diagnosis")
    return tuple(flags)


def safe_device_grounding_status(labels: tuple[str, ...]) -> str:
    """Print only hardcoded flag names, never user or model output."""
    if type(labels) is not tuple:
        return "none"
    approved = sorted(set(labels) & _REVIEW_LABELS)
    return ",".join(approved) if approved else "none"
