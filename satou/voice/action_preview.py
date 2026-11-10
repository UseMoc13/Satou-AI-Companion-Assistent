"""S7.1 opt-in, deterministic voice tool previews (never execute).

A speech transcript is untrusted and MUST NOT be treated as approval.
Only short, exact, read-only intents are recognized here. No app
launching, shell, network, file reading or workspace listing is performed.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

from satou.tools.registry import SafeToolRegistry


@dataclass(frozen=True)
class VoiceToolPreview:
    tool: str
    arguments: dict
    description: str


_INTENTS: tuple[tuple[re.Pattern[str], str, str], ...] = (
    (re.compile(r"(?:tolong )?(?:cek|lihat|tampilkan) (?:status|informasi),? (?:komputer|computer|sistem)(?: (?:saya|ini))?", re.I),
     "system_status", "Membaca informasi sistem operasi dan Python."),
    (re.compile(r"(?:tolong )?(?:lihat|daftar|tampilkan) (?:daftar )?(?:file|berkas) (?:di |dalam )?workspace", re.I),
     "workspace_files", "Menampilkan nama berkas yang diizinkan dalam workspace."),
)


def preview_voice_tool(transcript: str, registry: SafeToolRegistry) -> VoiceToolPreview | None:
    """Return a validated plan, never invoke registry.execute or an LLM."""
    if not isinstance(transcript, str) or not 1 <= len(transcript) <= 200:
        return None
    # Do not match prefixes, multi-instruction utterances, or tool-command text.
    text = " ".join(transcript.split()).strip().rstrip(".?!").strip()
    for pattern, name, description in _INTENTS:
        if pattern.fullmatch(text):
            registry.validate(name, {})
            return VoiceToolPreview(name, {}, description)
    return None


# Fail closed for *unrecognized* computer status requests. Otherwise Qwen can
# mistakenly assert that a health check ran when the matcher actually missed.
# This gate never executes anything and is active only in opted-in preview mode.
_STATUS_REQUEST = re.compile(
    r"(?:tolong )?(?:cek|lihat|tampilkan) (?:status|informasi)\b",
    re.I,
)


def needs_voice_tool_retry(transcript: str) -> bool:
    """An apparent status-check request that should not go to a chat model."""
    if not isinstance(transcript, str) or not 1 <= len(transcript) <= 200:
        return False
    text = " ".join(transcript.split()).strip().rstrip(".?!").strip()
    return bool(_STATUS_REQUEST.match(text))


def retry_voice_tool_message() -> str:
    return (
        "[Satou] Perintah pemeriksaan sistem belum dikenali secara tepat. "
        "Belum ada pemeriksaan komputer yang dilakukan. "
        "Coba ucapkan 'Cek status komputer' atau gunakan F9 untuk merekam ulang."
    )


def preview_message(preview: VoiceToolPreview) -> str:
    """Safe short console status, without tool arguments supplied by STT."""
    return (
        f"[Satou] S7.1 pratinjau saja: {preview.tool}. {preview.description} "
        "BELUM dijalankan. Untuk eksekusi baca-saja, keluar dari voice mode "
        "dan jalankan /ask melalui chat teks; persetujuan YA tetap diperlukan."
    )
