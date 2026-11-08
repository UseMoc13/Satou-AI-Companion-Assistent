"""Opt-in, local-only thermal admission for Satou's direct LLM response path.

Never changes GPU power, clocks, fans, Ollama models, environment, or files.
The snapshot reflects device temperature only at admission; it cannot prove
mid-inference safety. Fail-closed when enabled and telemetry is unavailable.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import math
import subprocess
import threading
from typing import Callable, Iterator


@dataclass(frozen=True)
class GpuSnapshot:
    temperature_c: int
    memory_mib: int
    power_w: float


@dataclass(frozen=True)
class ThermalDecision:
    allowed: bool
    state: str
    temperature_c: int | None
    message: str


class ThermalGuardError(RuntimeError):
    """A new local inference was refused; never includes raw sensor output."""


def read_gpu_snapshot() -> GpuSnapshot | None:
    """Read NVIDIA temperature with a fixed subprocess argv, no shell/network.

    An unavailable GPU / malformed data returns None. On multi-GPU hosts,
    return the hottest temperature instead of silently trusting GPU 0.
    """
    command = [
        "nvidia-smi",
        "--query-gpu=temperature.gpu,memory.used,power.draw",
        "--format=csv,noheader,nounits",
    ]
    try:
        finished = subprocess.run(
            command, capture_output=True, text=True, timeout=2,
            check=False, encoding="utf-8", errors="replace",
        )
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
    if finished.returncode != 0 or len(finished.stdout) > 2048:
        return None
    rows = finished.stdout.strip().splitlines()
    if not 1 <= len(rows) <= 8:
        return None
    parsed = []
    for row in rows:
        fields = [part.strip() for part in row.split(",")]
        if len(fields) != 3:
            return None
        try:
            temp = float(fields[0])
            mem = float(fields[1])
            power = float(fields[2])
        except ValueError:
            return None
        if (not all(math.isfinite(x) for x in (temp, mem, power))
                or not 0 <= temp <= 120 or not 0 <= mem <= 262144
                or not 0 <= power <= 1500 or int(temp) != temp
                or int(mem) != mem):
            return None
        parsed.append(GpuSnapshot(int(temp), int(mem), power))
    return max(parsed, key=lambda s: s.temperature_c)


class ThermalGuard:
    """Single-assistant opt-in admission and one local inference at a time.

    Rechecks temperature before each direct local chat or stream. If an
    observed temperature reaches the stop threshold, latch until the
    GPU cools to resume threshold. Does not cancel running inference.
    """

    def __init__(
        self, *, stop_c: int = 85, resume_c: int = 75, warn_c: int = 80,
        reader: Callable[[], GpuSnapshot | None] = read_gpu_snapshot,
    ):
        if (any(type(x) is not int for x in (stop_c, resume_c, warn_c))
                or not 0 <= resume_c < warn_c < stop_c <= 95):
            raise ValueError("Batas termal tidak valid")
        self.stop_c = stop_c
        self.warn_c = warn_c
        self.resume_c = resume_c
        self.reader = reader
        self._mutex = threading.Lock()
        self._active = False
        self._latched = False

    def status(self) -> ThermalDecision:
        """Read-only status, without modifying latch or reserving inference."""
        try:
            snapshot = self.reader()
        except Exception:
            snapshot = None
        if snapshot is None:
            return ThermalDecision(False, "SENSOR_UNAVAILABLE", None,
                                   "Sensor GPU tidak tersedia; inferensi baru ditahan.")
        temp = snapshot.temperature_c
        if self._latched and temp > self.resume_c:
            return ThermalDecision(False, "COOLING", temp,
                                   "GPU masih dalam masa pendinginan.")
        if temp >= self.stop_c:
            return ThermalDecision(False, "HOT", temp,
                                   "Suhu GPU mencapai batas kehati-hatian.")
        if temp >= self.warn_c:
            return ThermalDecision(True, "WARM", temp,
                                   "Suhu GPU meningkat; pantau beban.")
        return ThermalDecision(True, "READY", temp, "Suhu GPU terpantau.")

    def checkpoint(self) -> ThermalDecision:
        """Optional cooperative mid-stream thermal check.

        Call periodically while the admitted stream yields. If hot or
        telemetry vanishes, stop subsequent tokens by raising. Already
        spoken tokens cannot be unsaid, but no truncated response is
        committed to conversation history.
        """
        with self._mutex:
            if not self._active:
                raise ThermalGuardError("Tidak ada inferensi aktif untuk diperiksa.")
            try:
                snapshot = self.reader()
            except Exception:
                snapshot = None
            if snapshot is None:
                raise ThermalGuardError(
                    "Sensor GPU tidak tersedia saat streaming; respons dihentikan."
                )
            temp = snapshot.temperature_c
            if temp >= self.stop_c:
                self._latched = True
                raise ThermalGuardError(
                    "Suhu GPU mencapai batas kehati-hatian; streaming dihentikan."
                )
            return ThermalDecision(
                True, "WARM" if temp >= self.warn_c else "READY", temp,
                "Streaming terpantau; temperatur belum mencapai batas.",
            )

    @contextmanager
    def admission(self) -> Iterator[ThermalDecision]:
        """Atomically reserve one local inference; always release on exit."""
        with self._mutex:
            if self._active:
                raise ThermalGuardError(
                    "Model lokal masih dipakai permintaan lain. Coba lagi."
                )
            try:
                snapshot = self.reader()
            except Exception:
                snapshot = None
            if snapshot is None:
                raise ThermalGuardError(
                    "Sensor GPU tidak tersedia. Guard aktif: inferensi lokal ditahan."
                )
            temp = snapshot.temperature_c
            if temp >= self.stop_c:
                self._latched = True
            if self._latched:
                if temp > self.resume_c:
                    raise ThermalGuardError(
                        "Suhu GPU perlu turun sebelum inferensi berikutnya."
                    )
                self._latched = False
            self._active = True
            result = ThermalDecision(
                True, "WARM" if temp >= self.warn_c else "READY", temp,
                "Suhu GPU meningkat; pantau beban." if temp >= self.warn_c
                else "Suhu GPU terpantau.",
            )
        try:
            yield result
        finally:
            with self._mutex:
                self._active = False
