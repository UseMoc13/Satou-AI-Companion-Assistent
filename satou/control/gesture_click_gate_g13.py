"""C16 G13: fail-closed opt-in left-click intent and dispatch policy.

Pure Python and no Win32 imports. Only an explicitly enabled G13 caller
may pass an injected cursor with click_left(). A click must pass:
  stable open-hand dwell -> continuous pinch hold -> pinch_confirmed,
  GESTURE lease, G11 movement gate, bounded cursor-position postcheck,
  F12 / manual mouse takeover / physical mouse-button checks,
  5-click cap, cooldown and full hand reopening.
A G6 click_preview event alone is NEVER mouse authorization.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

from satou.control.exclusive_modes_c16 import (
    ControlLease, ExclusiveControl,
)
from satou.control.gesture_intent_g6 import GesturePreview
from satou.control.gesture_finger_move_gate_g6_3b import (
    FingerMoveGate, _require_gesture,
)

OPEN_DWELL_MS = 350
MIN_PINCH_HOLD_MS = 420
MAX_PINCH_HOLD_MS = 1800
MAX_EVENT_GAP_MS = 500
CLICK_COOLDOWN_MS = 1500
MAX_SESSION_CLICKS = 5
CLICK_TAKEOVER_TOLERANCE_PX = 6


@dataclass(frozen=True)
class ClickDecision:
    state: str
    reason: str
    clicks: int


class PinchClickGate:
    """Per-session state. NEVER grants a click based on one noisy frame."""

    def __init__(self) -> None:
        self.clicks = 0
        self.open_since: int | None = None
        self.pinch_since: int | None = None
        self.armed = False
        self.last_ts: int | None = None
        self.last_click_ts: int | None = None
        self.finished = False

    def reset_pose(self) -> None:
        self.open_since = None
        self.pinch_since = None
        self.armed = False

    def stop(self) -> None:
        self.finished = True
        self.reset_pose()

    def observe(self, preview: GesturePreview, timestamp_ms: int,
                *, cursor, motion: FingerMoveGate,
                control: ExclusiveControl, lease: ControlLease
                ) -> ClickDecision:
        """Validate intent, then send a single bounded injected click.

        Caller MUST call motion.evaluate() on the same frame *before* this
        method; a stopped motion gate can never be bypassed here.
        """
        try:
            _require_gesture(control, lease)
        except PermissionError:
            self.stop()
            raise
        if self.finished:
            return ClickDecision("stopped", "click_gate_stopped", self.clicks)
        if (type(timestamp_ms) is not int or timestamp_ms < 0
                or not isinstance(preview, GesturePreview)
                or not isinstance(motion, FingerMoveGate)):
            self.stop()
            return ClickDecision("stopped", "invalid_click_evidence",
                                 self.clicks)
        if (self.last_ts is not None
                and (timestamp_ms <= self.last_ts
                     or timestamp_ms - self.last_ts > MAX_EVENT_GAP_MS)):
            self.reset_pose()
            self.last_ts = timestamp_ms
            return ClickDecision("paused", "click_tracking_gap", self.clicks)
        self.last_ts = timestamp_ms

        if motion.finished or motion.last_ts != timestamp_ms:
            self.stop()
            return ClickDecision("stopped", "motion_not_authorized",
                                 self.clicks)

        # Check physical takeover EVERY frame, not merely when pinching.
        try:
            if cursor.f12_pressed():
                self.stop()
                return ClickDecision("stopped", "emergency_f12", self.clicks)
            if cursor.buttons_pressed():
                self.stop()
                return ClickDecision("stopped", "mouse_button_held",
                                     self.clicks)
            current = cursor.position()
            if (type(current) is not tuple or len(current) != 2
                    or any(type(v) is not int for v in current)
                    or math.hypot(current[0] - motion.expected[0],
                                  current[1] - motion.expected[1])
                    > CLICK_TAKEOVER_TOLERANCE_PX):
                self.stop()
                return ClickDecision("stopped", "manual_pointer_takeover",
                                     self.clicks)
        except (AttributeError, OSError, TypeError, ValueError):
            self.stop()
            return ClickDecision("stopped", "cursor_unavailable", self.clicks)

        if self.clicks >= MAX_SESSION_CLICKS:
            self.reset_pose()
            return ClickDecision("paused", "click_cap_reached", self.clicks)

        if preview.kind == "move_preview" and preview.reason == "open":
            self.pinch_since = None
            if self.open_since is None:
                self.open_since = timestamp_ms
            if timestamp_ms - self.open_since >= OPEN_DWELL_MS:
                self.armed = True
            return ClickDecision("armed" if self.armed else "waiting",
                                 "open_dwell" if not self.armed
                                 else "ready_for_pinch", self.clicks)

        if preview.kind == "hold_preview" and preview.reason in (
                "pinch_start", "pinch_pending"):
            if not self.armed:
                self.reset_pose()
                return ClickDecision("paused", "pinch_not_prearmed",
                                     self.clicks)
            if self.pinch_since is None:
                self.pinch_since = timestamp_ms
            return ClickDecision("pending", "pinch_hold", self.clicks)

        if preview.kind == "click_preview" and preview.reason == "pinch_confirmed":
            valid = (
                self.armed
                and self.pinch_since is not None
                and MIN_PINCH_HOLD_MS <= timestamp_ms - self.pinch_since
                <= MAX_PINCH_HOLD_MS
                and motion.moves > 0
                and (self.last_click_ts is None
                     or timestamp_ms - self.last_click_ts
                     >= CLICK_COOLDOWN_MS)
            )
            self.reset_pose()  # Full release/open dwell required again.
            if not valid:
                return ClickDecision("paused", "click_evidence_rejected",
                                     self.clicks)

            # Recheck F12/physical mouse/takeover IMMEDIATELY before the
            # synchronous Win32 SendInput down+up dispatch.
            try:
                _require_gesture(control, lease)
                if cursor.f12_pressed() or cursor.buttons_pressed():
                    self.stop()
                    return ClickDecision("stopped", "physical_stop",
                                         self.clicks)
                actual = cursor.position()
                if (type(actual) is not tuple or len(actual) != 2
                        or any(type(v) is not int for v in actual)
                        or math.hypot(actual[0] - motion.expected[0],
                                      actual[1] - motion.expected[1])
                        > CLICK_TAKEOVER_TOLERANCE_PX):
                    self.stop()
                    return ClickDecision("stopped", "manual_pointer_takeover",
                                         self.clicks)
                click = getattr(cursor, "click_left", None)
                if not callable(click) or click() is not True:
                    self.stop()
                    return ClickDecision("stopped", "left_click_failed",
                                         self.clicks)
            except PermissionError:
                self.stop()
                raise
            except (AttributeError, OSError, TypeError, ValueError):
                self.stop()
                return ClickDecision("stopped", "left_click_failed",
                                     self.clicks)

            self.clicks += 1
            self.last_click_ts = timestamp_ms
            return ClickDecision("clicked", "single_left_click",
                                 self.clicks)

        # No hand, fist, mid-hysteresis, multiple hands, or first-frame
        # pinch all disarm. No click is inferred from finger counts.
        self.reset_pose()
        return ClickDecision("paused", "click_pose_not_ready", self.clicks)
