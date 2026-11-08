"""Satou v5.17-D3a: opt-in, content-free local embedding diagnostics.

Only the automatic hybrid knowledge-query adapter reports attempts. No
prompt, query, model name, source title, URL, embedding vector, exception
message, timestamps, user identifiers, persistence or logging is retained.
Counters and a fixed TTL/result code live only in this process's RAM.

Status never triggers a provider request and never implies GPU residency.
"""
from __future__ import annotations

from dataclasses import dataclass
from threading import Lock


_MAX_COUNT = 999_999
_TTLS = frozenset({"0", "30s"})


@dataclass(frozen=True)
class EmbeddingDiagnosticSnapshot:
    enabled: bool
    attempts: int
    successes: int
    failures: int
    pending: int
    last_keep_alive: str | None
    last_result: str


class EmbeddingDiagnostics:
    """Explicit per-session opt-in, separate from model/resource profile."""

    def __init__(self):
        self._lock = Lock()
        self._enabled = False
        self._generation = 0
        self._clear()

    def _clear(self) -> None:
        self._attempts = 0
        self._successes = 0
        self._failures = 0
        self._pending = 0
        self._last_ttl = None
        self._last_result = "none"

    def enable(self) -> None:
        with self._lock:
            self._generation += 1
            self._clear()
            self._enabled = True

    def disable(self) -> None:
        with self._lock:
            self._generation += 1
            self._enabled = False
            self._clear()

    def reset(self) -> None:
        with self._lock:
            self._generation += 1
            self._clear()

    def started(self, keep_alive: str) -> int | None:
        """Return a generation ticket, or None when diagnostics are OFF."""
        # Record only strict TTL codes. No model/query parameters are accepted.
        if type(keep_alive) is not str or keep_alive not in _TTLS:
            return None
        with self._lock:
            if not self._enabled:
                return None
            self._attempts = min(_MAX_COUNT, self._attempts + 1)
            self._pending = min(_MAX_COUNT, self._pending + 1)
            self._last_ttl = keep_alive
            self._last_result = "pending"
            return self._generation

    def finished(self, *, success: bool, keep_alive: str,
                 ticket: int | None) -> None:
        if type(keep_alive) is not str or keep_alive not in _TTLS:
            return
        with self._lock:
            # A disable, reset, or re-enable during a provider request must
            # not repopulate data which the user explicitly cleared.
            if (ticket is None or ticket != self._generation
                    or not self._enabled or self._pending == 0):
                return
            self._pending -= 1
            if success:
                self._successes = min(_MAX_COUNT, self._successes + 1)
                self._last_result = "success"
            else:
                self._failures = min(_MAX_COUNT, self._failures + 1)
                self._last_result = "failed"
            self._last_ttl = keep_alive

    def snapshot(self) -> EmbeddingDiagnosticSnapshot:
        with self._lock:
            return EmbeddingDiagnosticSnapshot(
                self._enabled, self._attempts, self._successes,
                self._failures, self._pending,
                self._last_ttl, self._last_result,
            )

    def status_lines(self) -> tuple[str, ...]:
        s = self.snapshot()
        if not s.enabled:
            return (
                "[Satou] Embedding diagnostics: OFF (default).",
                "  Aktifkan manual: /embedding-diagnostics on.",
                "  Tidak merekam pertanyaan, sumber, vektor, atau error mentah.",
                "  Tidak memanggil Ollama/GPU saat menampilkan status.",
            )
        return (
            "[Satou] Embedding diagnostics: ON (RAM saja; knowledge otomatis).",
            f"  Provider embed attempts: {s.attempts} | sukses: {s.successes} "
            f"| gagal: {s.failures} | berjalan: {s.pending}.",
            f"  TTL terakhir: {s.last_keep_alive or '-'} | hasil: {s.last_result}.",
            "  Mencatat panggilan provider otomatis, bukan bukti VRAM kosong.",
            "  Tidak menyimpan teks/URL/vektor/error mentah; OFF menghapus hitungan.",
        )
