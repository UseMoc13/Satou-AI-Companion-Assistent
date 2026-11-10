"""Optional S6b voice-only reply budget.

Prompt guidance is advisory. The token limit is enforced by Ollama,
not by trimming raw streamed text/audio after synthesis.
"""
from __future__ import annotations

import re


CONCISE_VOICE_RULE = (
    "Mode respons suara singkat: jawab langsung dalam bahasa yang sesuai. "
    "Untuk percakapan santai, gunakan paling banyak dua kalimat pendek; "
    "hindari pujian, pertanyaan penutup yang tidak diperlukan, dan pengulangan. "
    "Jika pengguna secara eksplisit meminta penjelasan mendetail, langkah-langkah, "
    "atau daftar, penuhi permintaannya secara lengkap. Jangan mengarang fakta, "
    "jadwal, tanggal rilis, atau isi memori."
)


def voice_budget(configured: int, concise: int, *, enabled: bool) -> int:
    """Conservative finite token budget; no silent streaming truncation."""
    if not isinstance(configured, int) or isinstance(configured, bool) or configured < 1:
        raise ValueError("voice_max_tokens must be a positive integer")
    if not enabled:
        return configured
    if not isinstance(concise, int) or isinstance(concise, bool) or concise < 32:
        raise ValueError("voice_concise_max_tokens must be >= 32")
    return min(configured, concise)


_DETAIL_REQUEST = re.compile(
    r"\b(?:secara\s+(?:detail|rinci|lengkap)|mendetail|terperinci|"
    r"langkah\s+demi\s+langkah|step\s+by\s+step|in\s+detail|"
    r"explain\s+in\s+detail)\b",
    flags=re.IGNORECASE,
)


def is_explicit_detailed_request(text: str) -> bool:
    """Preserve the normal voice token budget on explicit long-form requests."""
    return bool(_DETAIL_REQUEST.search(text)) if isinstance(text, str) else False


_COUNTED_LIST = re.compile(
    r"\b(?P<count>[2-5]|dua|tiga|empat|lima)\s+"
    r"(?P<kind>manfaat|contoh|alasan|tips|langkah|poin|kelebihan)\b",
    flags=re.IGNORECASE,
)
_COUNT_VALUES = {"dua": 2, "tiga": 3, "empat": 4, "lima": 5}


def voice_list_guidance(text: str) -> str:
    """Optional answer-format hint only, not an STT correction or fact generator.

    Model output is still authoritative; this does not rewrite streamed words.
    """
    if not isinstance(text, str):
        return ""
    match = _COUNTED_LIST.search(text)
    if not match:
        return ""
    count_text = match.group("count").lower()
    count = _COUNT_VALUES.get(count_text, int(count_text) if count_text.isdecimal() else 0)
    return (
        f"Pengguna meminta tepat {count} {match.group('kind').lower()}. "
        f"Jawab dengan tepat {count} butir terpisah, masing-masing satu kalimat "
        "pendek dan konkret. Gunakan penanda 'Pertama,', 'Kedua,', dan seterusnya "
        "agar mudah didengar; jangan menyatukannya menjadi satu kalimat umum, "
        "jangan tambahkan butir lain atau basa-basi. "
        "Jangan mengarang manfaat yang tidak kamu ketahui."
    )
