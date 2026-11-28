"""G19.4: separate camera preview paint cadence from input detection cadence.

Pure policy plus an optional Win32 minimized-state probe. No camera, mic,
OS input, network or user file access. Preview OFF is an EXPLICIT UI
setting; closing an ON preview still stops the approved gesture session.
"""
from __future__ import annotations

import sys
from functools import lru_cache


class PreviewPacer:
    """Render <=14fps, pump HighGUI events and probe window infrequently.

    Cursor recognition MUST happen on every captured frame, regardless of
    whether drawing is enabled or a preview is minimized.
    """

    def __init__(self, enabled: bool = True, paint_interval_ms: int = 75):
        if type(enabled) is not bool or type(paint_interval_ms) is not int or not (
                33 <= paint_interval_ms <= 500):
            raise ValueError("invalid_preview_pacer")
        self.enabled = enabled
        self.paint_interval_ms = paint_interval_ms
        self._last_paint = None
        self._last_pump = None
        self._last_probe = None

    @staticmethod
    def _due(ts: int, last: int | None, interval: int) -> bool:
        return (type(ts) is int and ts >= 0 and
                (last is None or ts - last >= interval))

    def should_draw(self, ts: int, *, minimized: bool = False) -> bool:
        if self.enabled and not minimized and self._due(
                ts, self._last_paint, self.paint_interval_ms):
            self._last_paint = ts
            return True
        return False

    def should_pump(self, ts: int, *, minimized: bool = False) -> bool:
        # Always handle the user's ESC/Q/X; minimized still gets a heartbeat.
        interval = 200 if minimized else 60
        if self.enabled and self._due(ts, self._last_pump, interval):
            self._last_pump = ts
            return True
        return False

    def should_probe(self, ts: int) -> bool:
        if self.enabled and self._due(ts, self._last_probe, 250):
            self._last_probe = ts
            return True
        return False


class FramePerformance:
    """A bounded EMA of real timestamps, never frame/user content."""

    def __init__(self):
        self.last_ms = None
        self.fps = 0.0
        self.infer_ms = 0.0
        self.preview_ms = 0.0
        # Actual VideoCapture.read() time is independent of inference/UI.
        # O(1) bounded numbers only: no camera images or cursor content.
        self.read_ms = 0.0
        self.read_peak_ms = 0.0
        self.read_samples = 0
        self.dropped_frames = None
        self.samples = 0

    def record(self, frame_ms: int, infer_ms: float,
               preview_ms: float, read_ms: float | None = None,
               dropped_frames: int | None = None) -> None:
        if (type(frame_ms) is not int or frame_ms < 0 or
                not 0 <= infer_ms <= 60000 or
                not 0 <= preview_ms <= 60000 or
                (read_ms is not None and
                 (type(read_ms) not in (int, float) or
                  not 0 <= read_ms <= 60000)) or
                (dropped_frames is not None and
                 (type(dropped_frames) is not int or dropped_frames < 0))):
            return
        if self.last_ms is not None:
            delta = frame_ms - self.last_ms
            if 0 < delta < 10000:
                raw_fps = min(240.0, 1000.0 / delta)
                self.fps = (raw_fps if self.samples == 0 else
                            self.fps * .88 + raw_fps * .12)
                self.samples += 1
        self.last_ms = frame_ms
        self.infer_ms = .85 * self.infer_ms + .15 * infer_ms
        self.preview_ms = .85 * self.preview_ms + .15 * preview_ms
        if read_ms is not None:
            self.read_ms = (read_ms if not self.read_samples else
                            .85 * self.read_ms + .15 * read_ms)
            self.read_peak_ms = max(self.read_peak_ms, read_ms)
            self.read_samples += 1
        if dropped_frames is not None:
            # Numeric-only, bounded display; no frame/image metadata.
            self.dropped_frames = min(999999, dropped_frames)

    def status(self, mode: str) -> str:
        if mode not in ("shown", "minimized", "hidden", "off"):
            mode = "hidden"
        return (f"fps={min(240, max(0, round(self.fps)))} "
                f"infer_ms={min(999, max(0, round(self.infer_ms)))} "
                f"preview_ms={min(999, max(0, round(self.preview_ms)))} "
                f"mode={mode}" +
                (f" read_ms={min(999, max(0, round(self.read_ms)))}"
                 f" read_peak_ms={min(999, max(0, round(self.read_peak_ms)))}"
                 if self.read_samples else "") +
                (f" drops={self.dropped_frames}"
                 if self.dropped_frames is not None else ""))


@lru_cache(maxsize=1)
def _win32_user32():
    # Initialize the native function prototypes once per already-approved
    # session; do NOT reload the Win32 DLL on every 250ms window check.
    import ctypes
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.FindWindowW.argtypes = (ctypes.c_wchar_p, ctypes.c_wchar_p)
    user32.FindWindowW.restype = ctypes.c_void_p
    user32.IsIconic.argtypes = (ctypes.c_void_p,)
    user32.IsIconic.restype = ctypes.c_int
    return user32


def preview_is_minimized(title: str) -> bool:
    """Best-effort Windows check for our own OpenCV preview window only."""
    if sys.platform != "win32" or type(title) is not str:
        return False
    try:
        user32 = _win32_user32()
        hwnd = user32.FindWindowW(None, title)
        return bool(hwnd and user32.IsIconic(hwnd))
    except (OSError, AttributeError, TypeError, ValueError):
        return False
