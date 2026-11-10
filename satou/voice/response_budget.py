"""Optional S6b voice-only reply budget.

Prompt guidance is advisory. The token limit is enforced by Ollama,
not by trimming raw streamed text/audio after synthesis.
"""
from __future__ import annotations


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
