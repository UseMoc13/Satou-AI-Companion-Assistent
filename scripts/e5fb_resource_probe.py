"""E5f-b: explicit, bounded, read-only *resource* snapshots.

No inference, LLM warmup, auto-start, model eviction, file output or cloud.
Ollama (/api/ps) model VRAM is NOT the GPU's total allocated VRAM, and
nvidia-smi reports ALL processes. Treat each reading as independent.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import math
import time

from satou.core.model_residency import ResidencyError, ResidencyMonitor
from satou.core.thermal_guard import GpuSnapshot, read_gpu_snapshot


@dataclass(frozen=True)
class ResourceReading:
    sample: int
    ram_available_mib: int | None
    ram_total_mib: int | None
    gpu_memory_mib: int | None
    gpu_temperature_c: int | None
    gpu_power_w: float | None
    ollama_models: int | None
    ollama_model_vram_mib: int | None


def read_ram_mib() -> tuple[int, int] | None:
    """No implicit package install. None means missing or invalid sensor."""
    try:
        import psutil
        vm = psutil.virtual_memory()
        available, total = vm.available, vm.total
    except (ImportError, OSError, ValueError, AttributeError):
        return None
    if (type(available) is not int or type(total) is not int
            or not 0 <= available <= total <= (1 << 60)):
        return None
    return available // (1024 * 1024), total // (1024 * 1024)


def sample_once(
    sample: int,
    monitor: ResidencyMonitor,
    *,
    gpu_reader=read_gpu_snapshot,
    ram_reader=read_ram_mib,
) -> ResourceReading:
    """Synchronous on-demand probes, independently fail-safe.

    An unavailable source is represented as None, never as zero or
    'no model loaded'. We do not silently infer process/GPU ownership.
    """
    if type(sample) is not int or sample < 1:
        raise ValueError("Nomor sampel tidak valid.")
    try:
        ram = ram_reader()
    except Exception:
        ram = None
    try:
        gpu = gpu_reader()
    except Exception:
        gpu = None
    try:
        resident = monitor.snapshot()
    except (ResidencyError, OSError, TimeoutError, ValueError):
        resident = None
    return ResourceReading(
        sample=sample,
        ram_available_mib=ram[0] if ram is not None else None,
        ram_total_mib=ram[1] if ram is not None else None,
        gpu_memory_mib=gpu.memory_mib if gpu is not None else None,
        gpu_temperature_c=gpu.temperature_c if gpu is not None else None,
        gpu_power_w=gpu.power_w if gpu is not None else None,
        ollama_models=len(resident.models) if resident is not None else None,
        ollama_model_vram_mib=resident.known_model_vram_mib if resident is not None else None,
    )


def format_reading(r: ResourceReading) -> tuple[str, ...]:
    ram = ("sensor tidak tersedia" if r.ram_available_mib is None
           else f"{r.ram_available_mib}/{r.ram_total_mib} MiB (available/total)")
    gpu = ("sensor tidak tersedia" if r.gpu_memory_mib is None
           else (f"{r.gpu_memory_mib} MiB used, {r.gpu_temperature_c}°C, "
                 f"{r.gpu_power_w:.1f} W (GPU terpilih, SEMUA proses)"))
    models = ("Ollama tidak tersedia" if r.ollama_models is None
              else (f"{r.ollama_models} model aktif; sum size_vram="
                    f"{r.ollama_model_vram_mib} MiB (laporan Ollama)"))
    return (
        f"[E5f-b] Sampel {r.sample}",
        f"  RAM sistem: {ram}",
        f"  NVIDIA: {gpu}",
        f"  Ollama: {models}",
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Satou resource probe (default DRY-RUN, read-only)."
    )
    parser.add_argument("--run", action="store_true",
                        help="Izinkan sampling lokal baca-saja.")
    parser.add_argument("--samples", type=int, default=3,
                        help="1–5 sampel, default 3.")
    parser.add_argument("--interval", type=float, default=1.0,
                        help="Jeda antar sampel 0.5–5.0 detik.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if (not 1 <= args.samples <= 5 or not math.isfinite(args.interval)
            or not 0.5 <= args.interval <= 5.0):
        parser.error("Batas: --samples 1-5; --interval 0.5-5 detik.")

    if not args.run:
        print("[E5f-b] DRY-RUN: tidak ada sensor dibaca dan tidak ada model dipanggil.")
        print(f"  --run: {args.samples} sampel, interval {args.interval:g}s.")
        print("  Mengukur RAM sistem, NVIDIA (semua proses), "
              "dan model Ollama melalui /api/ps.")
        print("  Tidak mengukur VRAM per-proses, suara yang terdengar, atau "
              "kecepatan model. Tidak menyimpan log.")
        return 0

    # IMPORTANT: validate configured endpoint before ANY sensor or sleep.
    # The existing ResidencyMonitor only accepts HTTP localhost/127.0.0.1.
    from satou.settings import Settings
    try:
        monitor = ResidencyMonitor(Settings().ollama_url)
    except (ResidencyError, ValueError):
        print("[E5f-b] Ditolak: endpoint Ollama harus loopback HTTP lokal.")
        return 2

    print("[E5f-b] READ-ONLY: snapshot independen; tanpa download/inferensi/unload.")
    print("  VRAM Ollama terlapor bukan GPU VRAM total; NVIDIA adalah semua proses.")
    for i in range(1, args.samples + 1):
        for line in format_reading(sample_once(i, monitor)):
            print(line)
        if i < args.samples:
            time.sleep(args.interval)
    print("[E5f-b] Selesai; tidak ada file atau data percakapan disimpan.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
