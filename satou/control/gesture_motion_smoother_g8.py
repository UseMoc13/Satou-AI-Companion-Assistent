"""C16-G8: original pure One-Euro-style adaptive pointer smoothing.

The filter is inspired by the published One Euro signal-processing idea,
not copied from a third-party project. No camera, Win32, OS cursor, mouse,
network, storage or model imports. This produces only PixelPreview data.
A separate consented FingerMoveGate remains the sole input actuator and
enforces unchanged takeover, step, distance and session limits.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

from satou.control.gesture_pointer_mapping_g6_2 import PixelPreview, ScreenRect

MAX_TRACK_GAP_MS = 700


@dataclass(frozen=True)
class SmoothingConfig:
    min_cutoff_hz: float = 1.5
    speed_gain: float = 0.008
    derivative_cutoff_hz: float = 1.0

    def __post_init__(self):
        for x, lo, hi in ((self.min_cutoff_hz, 0.1, 20.0),
                          (self.speed_gain, 0.0, 0.1),
                          (self.derivative_cutoff_hz, 0.1, 20.0)):
            if type(x) not in (float, int) or not math.isfinite(x) or not lo <= x <= hi:
                raise ValueError("Invalid finite smoothing configuration")


def _alpha(cutoff_hz: float, dt: float) -> float:
    tau = 1.0 / (2.0 * math.pi * cutoff_hz)
    return 1.0 / (1.0 + tau / dt)


class AdaptiveCursorSmoother:
    """Bounded preview-only filter; never retries or initiates movement."""

    def __init__(self, screen: ScreenRect, config: SmoothingConfig | None = None):
        if not isinstance(screen, ScreenRect):
            raise ValueError("Trusted screen bounds required")
        if config is not None and not isinstance(config, SmoothingConfig):
            raise ValueError("Invalid smoothing config")
        self.screen = screen
        self.config = SmoothingConfig() if config is None else config
        self.reset()

    def reset(self):
        self._last_ts: int | None = None
        self._last_raw: tuple[int, int] | None = None
        self._last_filtered: tuple[float, float] | None = None
        self._last_derivative = (0.0, 0.0)

    def apply(self, preview: PixelPreview, timestamp_ms: int) -> PixelPreview:
        """Return inert mapping. Invalid input fails closed in the move gate."""
        if not isinstance(preview, PixelPreview):
            self.reset()
            return PixelPreview("blocked", "invalid_preview")
        if preview.kind != "pointer_preview":
            # Pinch, hold, missing hand, geometry failure and tracking loss
            # may never carry smoothing history into a new open-hand anchor.
            self.reset()
            return preview
        if (preview.reason != "mapped" or type(preview.x) is not int
                or type(preview.y) is not int
                or not (self.screen.left <= preview.x <
                        self.screen.left + self.screen.width)
                or not (self.screen.top <= preview.y <
                        self.screen.top + self.screen.height)):
            self.reset()
            return PixelPreview("blocked", "invalid_preview")
        if type(timestamp_ms) is not int or timestamp_ms < 0:
            self.reset()
            return PixelPreview("blocked", "invalid_timestamp")
        if self._last_ts is not None and timestamp_ms <= self._last_ts:
            self.reset()
            return PixelPreview("blocked", "nonmonotonic_timestamp")

        point = (preview.x, preview.y)
        gap_ms = None if self._last_ts is None else timestamp_ms - self._last_ts
        if gap_ms is None or gap_ms > MAX_TRACK_GAP_MS:
            # First open frame and post-gap frame are reanchors, not a
            # stale filtered cursor target from an earlier hand.
            self._last_ts = timestamp_ms
            self._last_raw = point
            self._last_filtered = (float(point[0]), float(point[1]))
            self._last_derivative = (0.0, 0.0)
            return preview

        dt = gap_ms / 1000.0
        velocity = ((point[0] - self._last_raw[0]) / dt,
                    (point[1] - self._last_raw[1]) / dt)
        ad = _alpha(self.config.derivative_cutoff_hz, dt)
        derivative = tuple(ad * velocity[i]
                           + (1.0 - ad) * self._last_derivative[i]
                           for i in range(2))
        filtered = []
        for i in range(2):
            cutoff = self.config.min_cutoff_hz + self.config.speed_gain * abs(derivative[i])
            weight = _alpha(cutoff, dt)
            filtered.append(self._last_filtered[i]
                            + weight * (point[i] - self._last_filtered[i]))

        self._last_ts = timestamp_ms
        self._last_raw = point
        self._last_derivative = derivative
        self._last_filtered = tuple(filtered)
        x = max(self.screen.left, min(self.screen.left + self.screen.width - 1,
                                      round(filtered[0])))
        y = max(self.screen.top, min(self.screen.top + self.screen.height - 1,
                                     round(filtered[1])))
        return PixelPreview("pointer_preview", "mapped", x, y)
