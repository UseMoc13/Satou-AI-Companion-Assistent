"""Satou v5.17-D3: user-selected, local, RAM-only resource lifetime profiles.

Presets only select TTL strings for *future* local requests. No timers, polling,
GPU action, Ollama model stop/pull, network, memory writes, automatic routing,
new cloud permission or inferred VRAM availability.

Profile applies to Assistant direct local chat/stream and optional automatic
hybrid knowledge-query embeddings; separate manual indexing/other processes
keep their own independent lifetime. The profile is global to the Satou
process (VRAM is shared), not tied to any TaskFrame.
"""
from __future__ import annotations

from dataclasses import dataclass


class ResourceProfileError(ValueError):
    """Unknown profile; no implicit fallback and no profile change."""


@dataclass(frozen=True)
class ResourcePreset:
    name: str
    fast_keep_alive: str
    chat_keep_alive: str
    knowledge_embed_keep_alive: str
    intent: str


_PRESETS: dict[str, ResourcePreset] = {
    "interactive": ResourcePreset(
        "interactive", "0", "120s", "30s",
        "chat siap untuk percakapan beruntun; embedding sementara",
    ),
    "low-memory": ResourcePreset(
        "low-memory", "0", "30s", "0",
        "masa tinggal chat singkat; embedding dilepas setelah query",
    ),
}


class ResourceProfileManager:
    """Explicit ephemeral profile; off defers to D2 or legacy lifetime.

    Status and selection are pure in-memory operations. Do not silently stop
    any model already loaded under another client's previous keep_alive.
    """

    def __init__(self, profile: str = "off"):
        self._name = "off"
        self.select(profile)

    @property
    def name(self) -> str:
        return self._name

    @property
    def active(self) -> bool:
        return self._name != "off"

    @property
    def preset(self) -> ResourcePreset | None:
        return _PRESETS.get(self._name)

    def select(self, profile: str) -> None:
        if not isinstance(profile, str) or (
            profile != "off" and profile not in _PRESETS
        ):
            raise ResourceProfileError(
                "Profil hanya boleh off, interactive, atau low-memory."
            )
        self._name = profile

    def direct_keep_alive(self, backend: str) -> str | None:
        if backend not in ("fast", "chat"):
            raise ResourceProfileError("TTL hanya berlaku untuk chat lokal.")
        preset = self.preset
        if preset is None:
            return None
        return (
            preset.fast_keep_alive if backend == "fast"
            else preset.chat_keep_alive
        )

    def automatic_knowledge_embed_keep_alive(self) -> str | None:
        preset = self.preset
        return preset.knowledge_embed_keep_alive if preset else None

    def status_lines(self, *, fallback: str) -> tuple[str, ...]:
        preset = self.preset
        if preset is None:
            return (
                "[Satou] Resource Profile: OFF (default).",
                f"  Berlaku: {fallback}.",
                "  Pilihan tersedia: interactive, low-memory.",
                "  Tidak ada model dihentikan/dimuat oleh perintah ini.",
            )
        return (
            f"[Satou] Resource Profile: {preset.name} (aktif, RAM saja).",
            f"  Direct fast: {preset.fast_keep_alive}; "
            f"chat: {preset.chat_keep_alive}; "
            f"automatic knowledge embed: {preset.knowledge_embed_keep_alive}.",
            f"  Tujuan: {preset.intent}.",
            "  Tidak memuat/menghentikan model, tidak menjamin VRAM kosong.",
            "  Profil mengatur permintaan berikutnya; model lama bisa tetap dimuat.",
        )

    @staticmethod
    def list_lines() -> tuple[str, ...]:
        return (
            "[Satou] Profil lifetime lokal (nonaktif secara default):",
            "  interactive: fast=0; chat=120s; knowledge embed=30s.",
            "  low-memory: fast=0; chat=30s; knowledge embed=0.",
            "  off: kembali ke kebijakan D2 bila aktif, "
            "atau SATOU_OLLAMA_KEEP_ALIVE lama.",
            "  Profil tidak memilih model, mengubah GPU, "
            "menyetujui tool/cloud, atau menghentikan model.",
        )


class KnowledgeEmbeddingLifetimeAdapter:
    """Narrow adapter only for automatic hybrid knowledge lookups.

    Keeps provider's existing embed API the same for all other callers,
    including manual indexing and independent research workers.
    """

    def __init__(self, provider, keep_alive: str, *, diagnostics=None):
        if keep_alive not in ("0", "30s"):
            raise ResourceProfileError("TTL embedding knowledge tidak valid.")
        self._provider = provider
        self._keep_alive = keep_alive
        # D3a diagnostics is optional and OFF unless the user explicitly
        # enables it. No prompts/vectors/URLs/exceptions are passed to it.
        self._diagnostics = diagnostics

    def _observe(self, method, model: str, value):
        diag = self._diagnostics
        ticket = diag.started(self._keep_alive) if diag is not None else None
        try:
            result = method(model, value, keep_alive=self._keep_alive)
        except Exception:
            if diag is not None:
                diag.finished(
                    success=False, keep_alive=self._keep_alive, ticket=ticket,
                )
            raise
        if diag is not None:
            diag.finished(
                success=True, keep_alive=self._keep_alive, ticket=ticket,
            )
        return result

    def embed(self, model: str, text: str) -> list[float]:
        return self._observe(self._provider.embed, model, text)

    def embed_many(self, model: str, texts: list[str]) -> list[list[float]]:
        return self._observe(self._provider.embed_many, model, texts)
