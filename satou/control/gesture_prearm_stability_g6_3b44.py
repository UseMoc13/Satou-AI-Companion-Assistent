"""C16 G6.3B.4.4: experimental PRE-ARM cursor stability policy (offline only).

This helper cannot move or click the OS cursor, open camera, read input, or
start gesture control. Its output is a proposal for when a future controller
may take a NEW cursor baseline, not authorization to drive Windows.

Important: observed position changes cannot be attributed to a human/driver.
Before arming there is no gesture-driven pointer control to take over.
Once armed, production FingerMoveGate must keep its unchanged 6px physical
takeover stop. F12 and held-button stops always override stabilization.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math

from satou.control.gesture_pointer_mapping_g6_2 import ScreenRect

MAX_PREARM_MS = 1800
MIN_STABLE_MS = 200
MIN_STABLE_SAMPLES = 3
MAX_STABLE_STEP_PX = 6


@dataclass(frozen=True)
class PrearmDecision:
    state: str  # waiting / ready / stopped
    reason: str
    # Never echo raw coordinates through repr/terminal diagnostics.
    origin: tuple[int, int] | None = field(default=None, repr=False)


class CursorPrearmStability:
    """Single-threaded, no-IO stabilizer. A 'ready' decision is terminal.

    Caller must independently check GESTURE lease, explicit user approval,
    F12/button state before camera access and at each frame. This pure
    prototype does NOT provide physical emergency polling or hand validation.
    """

    def __init__(self, screen: ScreenRect):
        if not isinstance(screen, ScreenRect):
            raise ValueError("Trusted desktop rectangle required")
        self.screen = screen
        self.start_ms: int | None = None
        self.last_ms: int | None = None
        self.last_xy: tuple[int, int] | None = None
        self.stable_origin: tuple[int, int] | None = None
        self.stable_since_ms: int | None = None
        self.stable_samples = 0
        self.finished = False

    def _stop(self, reason: str) -> PrearmDecision:
        self.finished = True
        self.last_xy = None
        self.stable_origin = None
        return PrearmDecision("stopped", reason)

    def observe(self, xy: tuple[int, int], timestamp_ms: int, *,
                f12: bool = False, buttons_held: bool = False
                ) -> PrearmDecision:
        """Require short consecutive stable samples; never inject OS input."""
        if self.finished:
            return PrearmDecision("stopped", "prearm_finished")
        if type(f12) is not bool or type(buttons_held) is not bool:
            return self._stop("invalid_stop_signal")
        if f12:
            return self._stop("emergency_f12")
        if buttons_held:
            return self._stop("mouse_button_held")
        if type(timestamp_ms) is not int or timestamp_ms < 0:
            return self._stop("invalid_timestamp")
        if self.last_ms is not None and timestamp_ms <= self.last_ms:
            return self._stop("nonmonotonic_timestamp")
        if (type(xy) is not tuple or len(xy) != 2
                or any(type(v) is not int for v in xy)
                or not (self.screen.left <= xy[0] <
                        self.screen.left + self.screen.width)
                or not (self.screen.top <= xy[1] <
                        self.screen.top + self.screen.height)):
            return self._stop("invalid_cursor_position")

        if self.start_ms is None:
            self.start_ms = timestamp_ms
        if timestamp_ms - self.start_ms >= MAX_PREARM_MS:
            return self._stop("startup_unstable")

        if self.last_xy is None:
            self.stable_since_ms = timestamp_ms
            self.stable_origin = xy
            self.stable_samples = 1
            reason = "initial_sample"
        elif (math.hypot(xy[0] - self.last_xy[0],
                         xy[1] - self.last_xy[1]) > MAX_STABLE_STEP_PX
              or math.hypot(xy[0] - self.stable_origin[0],
                            xy[1] - self.stable_origin[1]) > MAX_STABLE_STEP_PX):
            # No actual gesture cursor move has been enabled yet.
            # Do not attribute the motion to human takeover; restart the
            # bounded stability window. A real mouse during startup cannot
            # currently be distinguished from driver/window-induced drift.
            self.stable_since_ms = timestamp_ms
            self.stable_origin = xy
            self.stable_samples = 1
            reason = "prearm_drift"
        else:
            self.stable_samples += 1
            reason = "waiting_stable"
        self.last_xy = xy
        self.last_ms = timestamp_ms

        if (self.stable_samples >= MIN_STABLE_SAMPLES
                and timestamp_ms - self.stable_since_ms >= MIN_STABLE_MS):
            self.finished = True
            return PrearmDecision("ready", "stable_baseline", origin=xy)
        return PrearmDecision("waiting", reason)
