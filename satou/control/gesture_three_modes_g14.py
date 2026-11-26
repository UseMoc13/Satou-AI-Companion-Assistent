"""G14: bounded full-desktop three-gesture desktop interaction policy.

ONE explicitly approved LOCAL session only. No camera, Win32, networking,
screen reading, files, cloud or OS input imports in this module.
Only: FIST -> hold left for drag, THUMB+INDEX -> single left click,
PEACE -> single right click. All other VISIBLE hand poses MOVE the cursor
only. Missing/invalid hands stop movement; uncertain poses never arm actions.
Stable cursor-only pose rearming prevents immediate repeated actions.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

from satou.control.exclusive_modes_c16 import ControlLease, ExclusiveControl
from satou.control.gesture_finger_move_gate_g6_3b import _require_gesture
from satou.control.gesture_finger_states_g12 import FingerPattern
from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_pointer_mapping_g6_2 import ScreenRect

GESTURES = {
    (False, False, False, False, False): "DRAG",
    (True, True, False, False, False): "LEFT_CLICK",
    (False, True, True, False, False): "RIGHT_CLICK",
}
SPEEDS = {"balanced": (2.4, 54), "fast": (4.2, 96)}
MAX_SESSION_MS = 600000
MAX_FRAMES = 120000
MAX_FRAME_GAP_MS = 700
TAKEOVER_PX = 6
NEUTRAL_DWELL_MS = 280
POSE_STABLE_MS = 180
DRAG_START_MS = 500
CLICK_POSE_MS = 700
HOVER_SETTLE_MS = 460
ACTION_COOLDOWN_MS = 1400
MAX_ACTIONS = 12
MAX_DRAGS = 4
DEADZONE = 0.004
PALM_MOTION_DEADZONE = 0.012  # suppress small wrist/palm tracking jitter


@dataclass(frozen=True)
class InteractionDecision:
    state: str
    reason: str
    moves: int
    left_clicks: int
    right_clicks: int
    drags: int
    pose: str


def _safe_point(hand, landmark: int) -> tuple[float, float] | None:
    if not isinstance(hand, (tuple, list)) or len(hand) != 21:
        return None
    p = hand[landmark]
    if not isinstance(p, NormalizedPoint):
        return None
    if (type(p.x) not in (int, float)
            or type(p.y) not in (int, float)
            or not math.isfinite(p.x) or not math.isfinite(p.y)
            or not (0 <= p.x <= 1 and 0 <= p.y <= 1)):
        return None
    return float(p.x), float(p.y)


class ThreeGestureGate:
    """No action on an unspecified pose. All input methods are injected."""

    def __init__(self, bounds: ScreenRect, cursor, *,
                 speed: str = "fast") -> None:
        if (not isinstance(bounds, ScreenRect) or
                type(speed) is not str or speed not in SPEEDS):
            raise ValueError("invalid_g14_profile")
        origin = cursor.position()
        if (type(origin) is not tuple or len(origin) != 2 or
                any(type(x) is not int for x in origin) or
                not self._inside(bounds, origin)):
            raise ValueError("invalid_initial_cursor")
        self.bounds = bounds
        self.cursor = cursor
        self.gain, self.max_step = SPEEDS[speed]
        self.expected = origin
        self.started_ts = None
        self.last_ts = None
        self.neutral_since = None
        self.ready = False
        self.pose = "MOVE"
        self.pose_since = None
        self.point = None
        self.last_motion_ts = None
        self.action_done = False
        self.pose_authorized = False
        self.last_action_ts = None
        self.drag_held = False
        self.moves = 0
        self.left_clicks = 0
        self.right_clicks = 0
        self.drags = 0
        self.finished = False

    @staticmethod
    def _inside(b: ScreenRect, p: tuple[int, int]) -> bool:
        return (b.left <= p[0] < b.left + b.width and
                b.top <= p[1] < b.top + b.height)

    def _result(self, state, reason):
        return InteractionDecision(
            state, reason, self.moves, self.left_clicks,
            self.right_clicks, self.drags, self.pose)

    def _release(self):
        if self.drag_held:
            # Never retry DOWN. If UP fails, retain the held marker so a
            # subsequent finally cleanup can retry UP-only (bounded calls).
            try:
                released = self.cursor.release_left() is True
                if released:
                    self.drag_held = False
                return released
            except (OSError, TypeError, ValueError, AttributeError):
                return False
        return True

    def stop(self):
        self.finished = True
        self.pose = "NEUTRAL"
        self.ready = False
        self.pose_authorized = False
        self.point = None
        return self._release()

    def _halt(self, reason):
        released = self.stop()
        return self._result("stopped", reason if released else "drag_release_failed")

    def _input_safe(self):
        if self.cursor.f12_pressed():
            return "emergency_f12"
        if self.cursor.buttons_pressed():
            return "mouse_button_held"
        position = self.cursor.position()
        if (type(position) is not tuple or len(position) != 2
                or any(type(x) is not int for x in position)
                or not self._inside(self.bounds, position)
                or math.hypot(position[0] - self.expected[0],
                              position[1] - self.expected[1]) > TAKEOVER_PX):
            return "manual_pointer_takeover"
        return None

    def _checked_action(self, method: str):
        reason = self._input_safe()
        if reason is not None:
            return reason
        action = getattr(self.cursor, method, None)
        if not callable(action) or action() is not True:
            return "gesture_input_failed"
        return None

    def _move(self, current: tuple[float, float], timestamp_ms: int,
              *, palm_mode: bool = False):
        if self.point is None:
            self.point = current
            return None
        dx_n = current[0] - self.point[0]
        dy_n = current[1] - self.point[1]
        zone = PALM_MOTION_DEADZONE if palm_mode else DEADZONE
        if abs(dx_n) < zone and abs(dy_n) < zone:
            # For palm-only movement, keep the stable reference so a slow
            # deliberate displacement accumulates. Oscillating fingertip
            # jitter remains inside the deadzone without cursor drift.
            if not palm_mode:
                self.point = current
            return None
        self.point = current
        dx = max(-self.max_step, min(
            self.max_step, round(dx_n * self.bounds.width * self.gain)))
        dy = max(-self.max_step, min(
            self.max_step, round(dy_n * self.bounds.height * self.gain)))
        x = max(self.bounds.left, min(
            self.bounds.left + self.bounds.width - 1, self.expected[0] + dx))
        y = max(self.bounds.top, min(
            self.bounds.top + self.bounds.height - 1, self.expected[1] + dy))
        target = (x, y)
        if target == self.expected:
            return None
        reason = self._input_safe()
        if reason:
            return reason
        if self.cursor.move(*target) is not True:
            return "cursor_move_failed"
        self.expected = target
        self.moves += 1
        self.last_motion_ts = timestamp_ms
        if self._input_safe() is not None:
            return "cursor_postcheck_failed"
        return None

    def tick(self, hand, pattern: FingerPattern, timestamp_ms: int, *,
             control: ExclusiveControl,
             lease: ControlLease) -> InteractionDecision:
        try:
            _require_gesture(control, lease)
        except PermissionError:
            self.stop()
            raise
        if self.finished:
            return self._result("stopped", "session_finished")
        if type(timestamp_ms) is not int or timestamp_ms < 0:
            return self._halt("invalid_timestamp")
        if self.last_ts is not None and timestamp_ms <= self.last_ts:
            return self._halt("nonmonotonic_timestamp")
        if self.started_ts is None:
            self.started_ts = timestamp_ms
        if (timestamp_ms - self.started_ts >= MAX_SESSION_MS
                or self.moves >= 120000):
            return self._halt("session_limit")
        gap = timestamp_ms - self.last_ts if self.last_ts is not None else 0
        self.last_ts = timestamp_ms
        try:
            unsafe = self._input_safe()
            if unsafe is not None:
                return self._halt(unsafe)
            if gap > MAX_FRAME_GAP_MS:
                if not self._release():
                    return self._halt("drag_release_failed")
                self.pose, self.point, self.ready = "NEUTRAL", None, False
                self.pose_authorized = False
                self.neutral_since = None
                return self._result("paused", "tracking_gap")

            palm = _safe_point(hand, 9)
            label = (GESTURES.get(pattern.states, "MOVE")
                     if isinstance(pattern, FingerPattern) else "MOVE")
            if palm is None:
                label = "NO_HAND"
            landmark = 8 if label in ("LEFT_CLICK", "RIGHT_CLICK") else 9
            pt = _safe_point(hand, landmark)
            if pt is None:
                label = "NO_HAND"

            if label in ("MOVE", "NO_HAND"):
                # Other visible poses always control cursor position only.
                # On missing tracking release drag and freeze the cursor.
                if not self._release():
                    return self._halt("drag_release_failed")
                previous_pose = self.pose
                self.pose = label
                self.pose_since = None
                self.action_done = False
                self.pose_authorized = False
                if label == "NO_HAND":
                    self.point = None
                    self.ready = False
                    self.neutral_since = None
                    return self._result("paused", "no_hand_no_interaction")
                if previous_pose != "MOVE":
                    self.point = None  # avoid jumping when returning from drag
                    self.ready = False
                    self.neutral_since = timestamp_ms
                # Only a continuously visible *certain* movement-only
                # pose can arm a later click or drag. Unknown = move-only.
                if not isinstance(pattern, FingerPattern) or pattern.count is None:
                    self.ready = False
                    self.neutral_since = None
                else:
                    if self.neutral_since is None:
                        self.neutral_since = timestamp_ms
                    if timestamp_ms - self.neutral_since >= NEUTRAL_DWELL_MS:
                        self.ready = True
                problem = self._move(pt, timestamp_ms, palm_mode=True)
                if problem:
                    return self._halt(problem)
                return self._result("moving", "cursor_only_no_action")

            if label != self.pose:
                if not self._release():
                    return self._halt("drag_release_failed")
                self.pose = label
                self.pose_since = timestamp_ms
                self.point = None
                self.last_motion_ts = timestamp_ms
                self.action_done = False
                self.pose_authorized = self.ready
                self.ready = False
                if not self.pose_authorized:
                    return self._result("paused", "requires_neutral")
                return self._result("waiting", "pose_dwell")

            if not self.pose_authorized:
                return self._result("paused", "requires_neutral")
            if self.pose_since is None:
                return self._result("paused", "requires_neutral")
            if timestamp_ms - self.pose_since < POSE_STABLE_MS:
                return self._result("waiting", "pose_dwell")

            # Action poses still move, but every OS mouse action requires
            # its own stable dwell. Fist movement starts only after DOWN.
            if label == "DRAG":
                if not self.drag_held:
                    if (timestamp_ms - self.pose_since < DRAG_START_MS
                            or self.drags >= MAX_DRAGS):
                        return self._result("waiting", "drag_dwell_or_cap")
                    problem = self._checked_action("press_left")
                    if problem:
                        return self._halt(problem)
                    self.drag_held = True
                    self.drags += 1
                    self.point = pt
                    return self._result("dragging", "drag_started")
                problem = self._move(pt, timestamp_ms)
                if problem:
                    return self._halt(problem)
                return self._result("dragging", "drag_holding")

            problem = self._move(pt, timestamp_ms)
            if problem:
                return self._halt(problem)
            if self.action_done:
                return self._result("moving", "action_already_sent")
            if (timestamp_ms - self.pose_since < CLICK_POSE_MS or
                    timestamp_ms - self.last_motion_ts < HOVER_SETTLE_MS or
                    self.left_clicks + self.right_clicks >= MAX_ACTIONS or
                    (self.last_action_ts is not None and
                     timestamp_ms - self.last_action_ts < ACTION_COOLDOWN_MS)):
                return self._result("moving", "hover_before_click")

            method = ("click_left" if label == "LEFT_CLICK"
                      else "click_right")
            problem = self._checked_action(method)
            if problem:
                return self._halt(problem)
            self.action_done = True
            self.last_action_ts = timestamp_ms
            if label == "LEFT_CLICK":
                self.left_clicks += 1
            else:
                self.right_clicks += 1
            return self._result("clicked", "left_click" if label == "LEFT_CLICK"
                                else "right_click")
        except (OSError, ValueError, TypeError, AttributeError):
            return self._halt("gesture_backend_failed")
