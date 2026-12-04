"""C16-G8: deterministic synthetic-only motion quality benchmark.

Provides reproducible evidence before activating optional real cursor
smoothing. Never accesses a camera, Windows input, files, models or cloud.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import sys

from satou.control.gesture_pointer_mapping_g6_2 import PixelPreview, ScreenRect
from satou.control.gesture_motion_smoother_g8 import AdaptiveCursorSmoother


@dataclass(frozen=True)
class SyntheticMotionReport:
    samples: int
    raw_still_rms_px: float
    smooth_still_rms_px: float
    motion_final_lag_px: int


def _rms_error(values, reference):
    return math.sqrt(sum((x - reference) ** 2 for x in values) / len(values))


def benchmark_synthetic() -> SyntheticMotionReport:
    screen = ScreenRect(0, 0, 1920, 1080)
    smoother = AdaptiveCursorSmoother(screen)
    # A fixed stationary synthetic cursor with bounded +/-4 pixel noise.
    # No owner-provided image, camera sample, cursor coordinate or telemetry.
    noise = (0, 4, -4, 3, -3, 2, -2, 1, -1)
    raw, output = [], []
    for i in range(180):
        x = 900 + noise[i % len(noise)]
        raw.append(x)
        event = smoother.apply(PixelPreview("pointer_preview", "mapped",
                                            x, 500), i * 33)
        output.append(event.x)

    smoother.reset()
    last = None
    # A fast synthetic single-axis movement demonstrates response lag.
    for j, x in enumerate((600, 750, 900, 1050, 1200)):
        last = smoother.apply(PixelPreview("pointer_preview", "mapped",
                                           x, 500), 10000 + j * 33)
    return SyntheticMotionReport(
        180, _rms_error(raw, 900), _rms_error(output, 900),
        abs(last.x - 1200))


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args != ["--synthetic"]:
        print("Usage: python -m satou.control.gesture_motion_benchmark_g8 --synthetic")
        print("[C16-G8] Camera OFF, cursor OFF, no data captured.")
        return 2
    summary = benchmark_synthetic()
    print(f"[C16-G8] synthetic_only; samples={summary.samples}; "
          f"raw_still_rms_px={summary.raw_still_rms_px:.2f}; "
          f"smooth_still_rms_px={summary.smooth_still_rms_px:.2f}; "
          f"synthetic_final_lag_px={summary.motion_final_lag_px}; "
          "camera=OFF; cursor_moves=0; cloud=OFF.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
