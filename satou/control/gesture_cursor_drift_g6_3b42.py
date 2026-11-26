"""C16 G6.3B.4.2: opt-in READ-ONLY Windows cursor drift diagnostic.

Never opens camera, injects mouse/keyboard events, stores coordinates,
or uses network. Console reports only coarse displacement buckets.
Not a source-of-input detector and NOT an automatic Capri component.
"""
from __future__ import annotations

import math
import sys
import time
from dataclasses import dataclass

APPROVAL = "IZINKAN DIAGNOSTIK KURSOR READ ONLY"
SAMPLES = 25
INTERVAL_SECONDS = 0.04
TAKEOVER_THRESHOLD_PX = 6


@dataclass(frozen=True)
class DriftSummary:
    status: str
    bucket: str
    crossed_six_px: bool
    sample_count: int


def _valid_position(xy):
    return (type(xy) is tuple and len(xy) == 2
            and all(type(v) is int for v in xy))


def summarize_positions(positions) -> DriftSummary:
    """Never return raw screen coordinates or per-sample displacements."""
    try:
        samples = list(positions)
        if not samples or not all(_valid_position(p) for p in samples):
            return DriftSummary("invalid", "unknown", False, 0)
        original = samples[0]
        max_delta = max(math.hypot(p[0] - original[0],
                                   p[1] - original[1]) for p in samples)
        if max_delta <= 2:
            bucket = "0-2px"
        elif max_delta <= TAKEOVER_THRESHOLD_PX:
            bucket = "3-6px"
        elif max_delta <= 15:
            bucket = "7-15px"
        else:
            bucket = "over-15px"
        return DriftSummary("ok", bucket, max_delta > TAKEOVER_THRESHOLD_PX,
                            len(samples))
    except (TypeError, ValueError, OverflowError):
        return DriftSummary("invalid", "unknown", False, 0)


class ReadOnlyWindowsPosition:
    """Only binds GetCursorPos; does not bind or invoke SetCursorPos."""

    def __init__(self):
        if sys.platform != "win32":
            raise OSError("Windows required")
        import ctypes
        from ctypes import wintypes
        self._ctypes = ctypes
        self._wintypes = wintypes
        api = ctypes.WinDLL("user32", use_last_error=True)
        api.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
        api.GetCursorPos.restype = wintypes.BOOL
        self._get = api.GetCursorPos

    def position(self):
        p = self._wintypes.POINT()
        if not self._get(self._ctypes.byref(p)):
            raise OSError("cursor read failed")
        return (int(p.x), int(p.y))


def run_readonly(*, approved=False, reader_factory=ReadOnlyWindowsPosition,
                 sleeper=time.sleep) -> DriftSummary:
    if approved is not True:
        return DriftSummary("denied", "unknown", False, 0)
    try:
        reader = reader_factory()
        positions = []
        for index in range(SAMPLES):
            xy = reader.position()
            if not _valid_position(xy):
                return DriftSummary("invalid", "unknown", False, 0)
            positions.append(xy)
            if index < SAMPLES - 1:
                sleeper(INTERVAL_SECONDS)
        return summarize_positions(positions)
    except (OSError, ValueError, TypeError, AttributeError, KeyboardInterrupt):
        return DriftSummary("unavailable", "unknown", False, 0)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv != ["--inspect-cursor"]:
        print("Usage: python -m satou.control.gesture_cursor_drift_g6_3b42 --inspect-cursor")
        print("[C16-G6.3B.4.2] No cursor or camera accessed.")
        return 2
    print("[C16-G6.3B.4.2] READ-ONLY Windows cursor sample for ~1 second.")
    print("[C16-G6.3B.4.2] No camera, no cursor movement, no clicks, no network.")
    print("[C16-G6.3B.4.2] Output: coarse drift bucket only; does not identify input source.")
    try:
        answer = input("Ketik IZINKAN DIAGNOSTIK KURSOR READ ONLY: ")
    except (KeyboardInterrupt, EOFError):
        print("[C16-G6.3B.4.2] Cancelled.")
        return 1
    if answer != APPROVAL:
        print("[C16-G6.3B.4.2] Cancelled.")
        return 1
    result = run_readonly(approved=True)
    print(f"[C16-G6.3B.4.2] {result.status}; drift={result.bucket}; "
          f"over_6px={str(result.crossed_six_px).lower()}; "
          f"samples={result.sample_count}; camera=OFF; moves=0; cloud=OFF.")
    return 0 if result.status == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
