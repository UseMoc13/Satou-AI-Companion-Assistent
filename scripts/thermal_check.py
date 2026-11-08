"""Read-only bounded GPU thermal monitor. Never starts models or changes hardware.

Usage: python -m scripts.thermal_check --samples 6 --interval 3
Default is one immediate snapshot, no background monitoring, no files.
"""
from __future__ import annotations

import argparse
import time

from satou.core.thermal_guard import ThermalGuard, read_gpu_snapshot


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Satou: baca suhu GPU NVIDIA secara lokal")
    parser.add_argument("--samples", type=int, default=1,
                        help="1-30 pembacaan; default 1")
    parser.add_argument("--interval", type=int, default=3,
                        help="1-30 detik antar pembacaan; default 3")
    args = parser.parse_args(argv)
    if not 1 <= args.samples <= 30 or not 1 <= args.interval <= 30:
        parser.error("Batas: --samples 1-30 dan --interval 1-30")
    policy = ThermalGuard()
    failed = False
    for index in range(args.samples):
        if index:
            time.sleep(args.interval)
        snapshot = read_gpu_snapshot()
        if snapshot is None:
            failed = True
            print(f"[Satou Thermal] {index+1}/{args.samples}: SENSOR_UNAVAILABLE")
            continue
        status = (
            "STOP_RECOMMENDED" if snapshot.temperature_c >= policy.stop_c else
            "WARM" if snapshot.temperature_c >= policy.warn_c else
            "NORMAL"
        )
        print(f"[Satou Thermal] {index+1}/{args.samples} "
              f"temp={snapshot.temperature_c}C "
              f"vram={snapshot.memory_mib}MiB "
              f"power={snapshot.power_w:.1f}W status={status}")
    print("[Satou Thermal] Read-only snapshots; bukan bukti stabilitas suhu "
          "di antara pembacaan. Tidak ada model atau aksi GPU dijalankan.")
    return 2 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
