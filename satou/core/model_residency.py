"""Satou v5.17-D2: bounded, local-only model residency observation and policy.

READ ONLY snapshot: GET /api/ps to the explicitly configured loopback Ollama
endpoint. No Ollama pull/stop, no model preload or downloads. GPU readings are
independent snapshots, not proof of which process allocated memory.

OPTIONAL request lifetime: a conservative, strictly allowlisted keep_alive
value sent on the model's *existing* /api/chat request. No new API requests or
background workers. It reduces future idle residency, but cannot unload other
processes' models or guarantee an exclusive GPU allocation.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener

from satou.core.model_policy import _model_name


MAX_RESPONSE_BYTES = 32_768
MAX_RUNNING_MODELS = 16
_VALID_KEEP_ALIVE = frozenset({"0", "15s", "30s", "60s", "120s", "300s"})
_MAX_MODEL_BYTES = 1 << 44


class ResidencyError(ValueError):
    """Safe failure; never includes server response bodies or URLs."""


@dataclass(frozen=True)
class ResidentModel:
    name: str
    size_vram_mib: int
    size_total_mib: int


@dataclass(frozen=True)
class ResidencySnapshot:
    models: tuple[ResidentModel, ...]
    # Sum of Ollama-reported model VRAM; NOT total allocated device VRAM.
    known_model_vram_mib: int


def _local_ollama_ps_url(base_url: str) -> str:
    """Reject URL credentials, redirects and non-loopback hosts."""
    if not isinstance(base_url, str):
        raise ResidencyError("Alamat Ollama lokal tidak valid.")
    try:
        parsed = urlsplit(base_url)
        port = parsed.port
    except ValueError as exc:
        raise ResidencyError("Alamat Ollama lokal tidak valid.") from exc
    if (parsed.scheme != "http" or parsed.hostname not in ("localhost", "127.0.0.1")
            or port is None or parsed.username is not None
            or parsed.password is not None or parsed.path not in ("", "/")
            or parsed.query or parsed.fragment or not 1 <= port <= 65535):
        raise ResidencyError("Endpoint Ollama harus HTTP loopback lokal.")
    return f"http://{parsed.hostname}:{port}/api/ps"


def _size_mib(value: object) -> int:
    if type(value) is not int or not 0 <= value <= _MAX_MODEL_BYTES:
        raise ResidencyError("Ukuran model Ollama tidak valid.")
    return value // (1024 * 1024)


def parse_residency_payload(data: object) -> ResidencySnapshot:
    """Validate a strict, bounded public /api/ps response; no raw JSON echo."""
    if not isinstance(data, dict) or not isinstance(data.get("models"), list):
        raise ResidencyError("Format daftar model Ollama tidak valid.")
    raw = data["models"]
    if len(raw) > MAX_RUNNING_MODELS:
        raise ResidencyError("Terlalu banyak model Ollama dalam snapshot.")
    result: list[ResidentModel] = []
    seen: set[str] = set()
    for entry in raw:
        if not isinstance(entry, dict):
            raise ResidencyError("Entri model Ollama tidak valid.")
        try:
            name = _model_name(entry.get("name"))
        except ValueError as exc:
            raise ResidencyError("Nama model Ollama tidak valid.") from exc
        if name in seen:
            raise ResidencyError("Duplikat nama model dalam snapshot.")
        seen.add(name)
        vram = _size_mib(entry.get("size_vram"))
        size = _size_mib(entry.get("size"))
        result.append(ResidentModel(name, vram, size))
    return ResidencySnapshot(
        models=tuple(result),
        known_model_vram_mib=sum(x.size_vram_mib for x in result),
    )


class _NoRedirect(HTTPRedirectHandler):
    """Never follow HTTP redirects outside loopback, or to any other URL."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class ResidencyMonitor:
    """On-demand read-only local snapshot; no start/pull/unload operations."""

    def __init__(self, base_url: str):
        self._ps_url = _local_ollama_ps_url(base_url)

    def snapshot(self) -> ResidencySnapshot:
        req = Request(
            self._ps_url, method="GET",
            headers={"Accept": "application/json"},
        )
        try:
            opener = build_opener(_NoRedirect())
            with opener.open(req, timeout=2) as response:
                # Defense in depth: fail even if a custom handler rewrites URL.
                if response.geturl() != self._ps_url:
                    raise ResidencyError("Pengalihan dari endpoint lokal ditolak.")
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except ResidencyError:
            raise
        except (HTTPError, URLError, OSError, TimeoutError, ValueError) as exc:
            raise ResidencyError("Ollama lokal tidak dapat dibaca.") from exc
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ResidencyError("Daftar model Ollama terlalu besar.")
        try:
            value = json.loads(raw)
        except (UnicodeDecodeError, ValueError) as exc:
            raise ResidencyError("Respons Ollama bukan JSON valid.") from exc
        return parse_residency_payload(value)


class ModelLifetimePolicy:
    """Explicit, allowlisted per-chat TTL. A '0' requests unload after call.

    This never issues a separate unload request and never changes the user's
    settings or the installed Ollama model list. Ollama may still keep models
    loaded by other processes; voice warmup and embedding paths are separate.
    """

    def __init__(
        self, *, fast_keep_alive: str = "0", chat_keep_alive: str = "30s",
    ):
        for value in (fast_keep_alive, chat_keep_alive):
            if type(value) is not str or value not in _VALID_KEEP_ALIVE:
                raise ResidencyError(
                    "Keep-alive D2 harus salah satu: 0,15s,30s,60s,120s,300s."
                )
        self._ttl = {"fast": fast_keep_alive, "chat": chat_keep_alive}

    def for_backend(self, backend: str, legacy_keep_alive: str) -> str:
        if backend not in ("fast", "chat"):
            # Cloud and deterministic handlers should never ask for a TTL.
            raise ResidencyError("TTL hanya untuk model fast/chat lokal.")
        return self._ttl[backend]

    def lines(self) -> tuple[str, ...]:
        return (
            "[Satou] Batas keep-alive D2 aktif untuk direct chat/stream saja:",
            f"  fast: {self._ttl['fast']}; chat: {self._ttl['chat']}.",
            "  Bukan bukti VRAM kosong; bukan unload paksa model proses lain.",
        )


def format_residency_lines(
    snapshot: ResidencySnapshot, *, gpu_snapshot=None,
) -> tuple[str, ...]:
    """Deliberately show aggregate metadata only, not prompts or model paths."""
    lines = [
        "[Satou] Ollama /api/ps: snapshot model yang sedang dimuat "
        f"({len(snapshot.models)}), bukan seluruh model terinstal."
    ]
    if not snapshot.models:
        lines.append("  Tidak ada model yang dilaporkan aktif oleh Ollama.")
    for model in snapshot.models:
        lines.append(
            f"  {model.name}: size_vram={model.size_vram_mib} MiB "
            f"| size={model.size_total_mib} MiB (laporan Ollama)"
        )
    lines.append(
        f"  Total size_vram Ollama terlapor: "
        f"{snapshot.known_model_vram_mib} MiB (perkiraan terpisah dari nvidia-smi)."
    )
    if gpu_snapshot is None:
        lines.append("  NVIDIA GPU: sensor tidak tersedia; tidak ada kesimpulan suhu.")
    else:
        lines.append(
            f"  NVIDIA snapshot: {gpu_snapshot.temperature_c}°C, "
            f"{gpu_snapshot.memory_mib} MiB teralokasi, "
            f"{gpu_snapshot.power_w:.1f} W (SEMUA proses GPU)."
        )
        if gpu_snapshot.memory_mib >= 3600:
            lines.append("  PERHATIAN: VRAM terpakai mendekati 4 GB nominal; "
                         "kurangi beban dan periksa proses lain.")
    lines.append("  Tidak ada model dihentikan atau diunduh oleh status ini.")
    return tuple(lines)
