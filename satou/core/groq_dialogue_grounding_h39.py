"""H39-B3.27b: local, deterministic model identity and public style hints.

Only for explicit Groq opt-in CLI chat. Never reads settings secrets,
conversation memory, user profile, screens, camera, files or tool metadata.
"""
from __future__ import annotations

import re

GROQ_MODEL = "openai/gpt-oss-20b"
QWEN_MODEL = "qwen3.5:4b-q4_K_M"

# Keep this intentionally narrow. Generic discussion about AI models should
# still reach the LLM; only requests about the active Satou runtime are local.
_DIRECT_MODEL = (
    re.compile(
        r"^(?:(?:sekarang|saat ini)\s+)?"
        r"(?:kamu|kau|satou|capri)\s+"
        r"(?:(?:sekarang|saat ini|sedang)\s+)?"
        r"(?:menggunakan|memakai|pakai)\s+"
        r"(?:model|llm|backend)\s+(?:apa|yang mana)$",
        re.I,
    ),
    re.compile(
        r"^(?:model|llm|backend)\s+(?:apa|yang mana)\s+"
        r"(?:yang\s+)?(?:kamu|kau|satou|capri)\s+"
        r"(?:gunakan|gunakan sekarang|menggunakan|pakai|memakai)"
        r"(?:\s+sekarang)?$",
        re.I,
    ),
    re.compile(
        r"^(?:(?:sekarang|saat ini)\s+)?"
        r"(?:model|llm|backend)\s+"
        r"(?:yang\s+)?(?:kamu|kau|satou|capri)\s+"
        r"(?:pakai|gunakan|memakai|menggunakan)\s*(?:apa)?$",
        re.I,
    ),
    re.compile(
        r"^(?:model|llm|backend)\s+(?:kamu|kau)\s+(?:apa|yang mana)$", re.I
    ),
    re.compile(
        r"^apa\s+(?:model|llm|backend)\s+(?:yang\s+)?(?:kamu|kau)\s+"
        r"(?:pakai|gunakan|memakai|menggunakan)(?:\s+sekarang)?$", re.I
    ),
)


def asks_current_model(text: str) -> bool:
    if not isinstance(text, str) or not 1 <= len(text) <= 120:
        return False
    normalized = re.sub(r"\s+", " ", text.strip().lower())
    normalized = re.sub(r"[\s?!.,]+$", "", normalized)
    normalized = re.sub(r"^(?:halo|hai|hei)[,!]?\s+", "", normalized)
    return any(pattern.fullmatch(normalized) for pattern in _DIRECT_MODEL)


def locally_grounded_model_reply(text: str, *, character_id: str,
                                 route: str) -> str | None:
    """No network or LLM. Returns none for non-identity requests."""
    if not asks_current_model(text):
        return None
    if character_id not in ("satou", "capri"):
        return None
    if route == "groq":
        return (f"Mode utama chat teksku adalah Groq {GROQ_MODEL}. "
                f"Kalau cloud tidak bisa dipakai atau pesannya perlu tetap lokal, "
                f"aku beralih ke Qwen3.5 4B ({QWEN_MODEL}) melalui Ollama. "
                "Status ini berasal dari aplikasi, bukan tebakan model.")
    if route == "qwen-only":
        return (f"Saat ini chat teksku memakai Qwen3.5 4B ({QWEN_MODEL}) "
                "melalui Ollama lokal. Groq sedang nonaktif. "
                "Status ini berasal dari aplikasi, bukan tebakan model.")
    return None


def public_chat_persona(character_id: str, *, latest_text: str = "") -> str:
    """Public static persona only, no user profile or historical memory."""
    if character_id not in ("satou", "capri"):
        raise ValueError("Unknown managed character")
    name = "Satou" if character_id == "satou" else "Capri"
    style = (
        "Kalem, hangat, empatik, sederhana; jangan terlalu formal."
        if character_id == "satou" else
        "Lincah, playful, hangat, sedikit jenaka tanpa berlebihan."
    )
    base = (
        f"Kamu {name}, teman digital berbahasa Indonesia. "
        f"{style} Tanggapi detail terbaru seperti teman, bukan customer service. "
        "Hindari pujian kosong, pertanyaan rutin, dan menu pilihan tanpa diminta. "
        "Jangan selalu mengakhiri jawaban dengan pertanyaan. "
        "Jika salah dipanggil, koreksi namamu singkat tanpa ganti karakter. "
        "Jangan mengarang akses layar, kamera, file, tool, atau memori pengguna."
    )
    # The only dynamic part is a predefined public style hint, never quote
    # or include text from the user; applies to benign everyday small talk.
    if (isinstance(latest_text, str) and len(latest_text) <= 450
            and re.search(r"\b(?:bosan|gabut|jenuh)\b", latest_text, re.I)):
        base += (
            " Saat pengguna bosan, beri satu komentar atau ide santai "
            "yang relevan; jangan jawab dengan 'apa kabar' atau menu topik."
        )
    return base
