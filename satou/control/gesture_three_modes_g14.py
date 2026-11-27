"""G14: bounded full-desktop three-gesture desktop interaction policy.

ONE explicitly approved LOCAL session only. No camera, Win32, networking,
screen reading, files, cloud or OS input imports in this module.
FIST -> direction-aware vertical/horizontal wheel scroll (NO cursor move),
THUMB+INDEX -> hold LEFT, PEACE -> hold RIGHT. OPEN PALM freezes cursor
and releases buttons; other visible poses move cursor only. Missing hands
freeze, uncertain poses cannot arm actions. Explicit dwell, gated scroll
and button release protect every exit/stop path.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

from satou.control.exclusive_modes_c16 import ControlLease, ExclusiveControl
from satou.control.gesture_finger_move_gate_g6_3b import _require_gesture
from satou.control.gesture_finger_states_g12 import FingerPattern
from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_pointer_mapping_g6_2 import ScreenRect
from satou.control.gesture_tuning_g15 import GestureTuning

GESTURES = {
    (False, False, False, False, False): "SCROLL",
    (True, True, False, False, False): "LEFT_CLICK",
    (False, True, True, False, False): "RIGHT_CLICK",
}
SPEEDS = {"balanced": (2.4, 54), "fast": (4.2, 96)}
MAX_SESSION_MS = 600000
MAX_FRAMES = 120000
MAX_FRAME_GAP_MS = 700
TAKEOVER_PX = 6
NEUTRAL_DWELL_MS = 150
POSE_STABLE_MS = 100
SCROLL_START_MS = 160
CLICK_POSE_MS = 490
HOVER_SETTLE_MS = 250
ACTION_COOLDOWN_MS = 1400
MAX_ACTIONS = 12
MAX_DRAGS = 4
DEADZONE = 0.0025
PALM_MOTION_DEADZONE = 0.0012
SMOOTH_ALPHA_MIN = 0.30
SMOOTH_ALPHA_MAX = 0.82
SCROLL_DISPLACEMENT = 0.014
# Wider dominant-axis acceptance for natural wrist movement.
# An ambiguous 45-degree diagonal still produces no input.
SCROLL_AXIS_DOMINANCE = 1.10
SCROLL_RETURN_ZONE = 0.008
SCROLL_INTERVAL_MS = 85
SCROLL_MAX_PER_SESSION = 100
SCROLL_MAX_CONTINUOUS_MS = 15000
MAX_HOLD_MS = 15000  # hard failsafe, never leave a synthetic button held


@dataclass(frozen=True)
class InteractionDecision:
    state: str
    reason: str
    moves: int
    left_clicks: int
    right_clicks: int
    drags: int
    pose: str
    scrolls: int = 0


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
                 speed: str = "fast",
                 tuning: GestureTuning | None = None,
                 session_limit_ms: int | None = MAX_SESSION_MS) -> None:
        if (not isinstance(bounds, ScreenRect) or
                type(speed) is not str or speed not in SPEEDS or
                tuning is not None and
                (not isinstance(tuning, GestureTuning)
                 or tuning.speed != speed) or
                (session_limit_ms is not None and
                 (type(session_limit_ms) is not int or
                  not 300000 <= session_limit_ms <= 3600000))):
            raise ValueError("invalid_g14_profile")
        origin = cursor.position()
        if (type(origin) is not tuple or len(origin) != 2 or
                any(type(x) is not int for x in origin) or
                not self._inside(bounds, origin)):
            raise ValueError("invalid_initial_cursor")
        self.bounds = bounds
        self.cursor = cursor
        self.cursor_landmark = (
            tuning.cursor_landmark if tuning is not None else 8)
        self.session_limit_ms = session_limit_ms
        # Explicit manual session permits extended use. F12, Stop,
        # physical takeover, camera/lease failures still terminate.
        # Retain the original legacy 10min move watchdog, but do not
        # prematurely end a newly selected longer/manual G15 session.
        self.move_cap = (120000 if session_limit_ms == MAX_SESSION_MS
                         else None)
        self.gain, self.max_step = SPEEDS[speed]
        if tuning is not None:
            self.gain *= tuning.sensitivity / 100.0
        self.smooth_low, self.smooth_high = (
            tuning.smoothing_range() if tuning is not None else
            (SMOOTH_ALPHA_MIN, SMOOTH_ALPHA_MAX))
        self.scroll_threshold = (
            tuning.scroll_trigger(SCROLL_DISPLACEMENT)
            if tuning is not None else SCROLL_DISPLACEMENT)
        self.allow_left = tuning is None or tuning.left_enabled
        self.allow_right = tuning is None or tuning.right_enabled
        self.allow_scroll = tuning is None or tuning.scroll_enabled
        self.expected = origin
        self.started_ts = None
        self.last_ts = None
        self.neutral_since = None
        self.ready = False
        self.pose = "MOVE"
        self.pose_since = None
        self.point = None
        self.filtered_point = None
        self.pointer_fractional = (float(origin[0]), float(origin[1]))
        self.hold_since = None
        self.hold_button = None
        self.last_motion_ts = None
        self.last_motion_sample_ts = None
        self.action_done = False
        self.pose_authorized = False
        self.last_action_ts = None
        self.drag_held = False
        self.moves = 0
        self.left_clicks = 0
        self.right_clicks = 0
        self.drags = 0  # legacy G14 metric, always 0 in G14.3
        self.scrolls = 0
        self.scroll_anchor = None
        self.scroll_started_ms = None
        self.scroll_last_ms = None
        self.scroll_last_direction = None
        self.finished = False
        # G17: bounded non-sensitive counters, no landmarks or coordinates.
        self.move_denied = 0
        self.move_readback_mismatch = 0
        self.move_os_adjusted = 0
        self.takeover_detected = 0
        self.scroll_attempted = 0
        self.scroll_denied = 0

    @staticmethod
    def _inside(b: ScreenRect, p: tuple[int, int]) -> bool:
        return (b.left <= p[0] < b.left + b.width and
                b.top <= p[1] < b.top + b.height)

    def _result(self, state, reason):
        return InteractionDecision(
            state, reason, self.moves, self.left_clicks,
            self.right_clicks, self.drags, self.pose, self.scrolls)

    def _release(self):
        if self.hold_button is not None or self.drag_held:
            # Never retry DOWN. On failed UP retain the held marker so
            # shutdown can retry UP only. A synthetic RIGHT hold has the
            # same safety and cleanup contract as a LEFT drag.
            name = "release_right" if self.hold_button == "RIGHT" else "release_left"
            try:
                released = getattr(self.cursor, name)() is True
                if released:
                    self.drag_held = False
                    self.hold_button = None
                    self.hold_since = None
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
        self.filtered_point = None
        self._reset_scroll()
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
                or not self._inside(self.bounds, position)):
            # Invalid native cursor state is not proof of physical takeover.
            return "cursor_position_unavailable"
        if math.hypot(position[0] - self.expected[0],
                      position[1] - self.expected[1]) > TAKEOVER_PX:
            self.takeover_detected += 1
            return "manual_pointer_takeover"
        return None

    def resume_after_external_pointer(self, timestamp_ms: int) -> bool:
        """Re-arm after a physical mouse handoff without ending a Capri session.

        A trusted runtime invokes this ONLY after ALL physical buttons are
        released. Never suppress F12, invalid cursor readings, lease expiry,
        failed synthetic UP, or an actual camera fault.
        """
        if (self.finished or type(timestamp_ms) is not int or
                timestamp_ms < 0 or self.cursor.f12_pressed() or
                self.cursor.buttons_pressed()):
            return False
        if not self._release():
            return False
        position = self.cursor.position()
        if (type(position) is not tuple or len(position) != 2 or
                any(type(v) is not int for v in position) or
                not self._inside(self.bounds, position)):
            return False
        self.expected = position
        self.last_ts = timestamp_ms - 1
        self.ready = False
        self.neutral_since = None
        self.pose_authorized = False
        self.pose_since = None
        self.hold_since = None
        self.hold_button = None
        self.action_done = False
        self._reset_motion()
        self._reset_scroll()
        return True

    def _checked_action(self, method: str):
        reason = self._input_safe()
        if reason is not None:
            return reason
        action = getattr(self.cursor, method, None)
        if not callable(action) or action() is not True:
            return "gesture_input_failed"
        return None

    def _reset_motion(self):
        self.point = None
        self.filtered_point = None
        self.last_motion_sample_ts = None
        # Reset fractional integrator at gesture boundaries. During one
        # continuous gesture, keep subpixel movement instead of discarding
        # it when the rounded Windows cursor position has not changed.
        self.pointer_fractional = (
            float(self.expected[0]), float(self.expected[1]))

    def _reset_scroll(self):
        self.scroll_anchor = None
        self.scroll_started_ms = None
        self.scroll_last_ms = None
        self.scroll_last_direction = None

    def _scroll_capacity_available(self, timestamp_ms: int) -> bool:
        # G14/G15 retain their original fixed per-session safety cap.
        # G19.3c mapped sessions override this hook with a rolling cap.
        return self.scrolls < SCROLL_MAX_PER_SESSION

    def _on_scroll_recorded(self, timestamp_ms: int) -> None:
        # G14/G15 do not need rolling bookkeeping. G19 mapping overrides.
        pass

    def _scroll_limit_reason(self) -> str:
        return "scroll_session_cap"

    def _scroll(self, current: tuple[float, float],
                timestamp_ms: int) -> str | None:
        if self.scroll_anchor is None:
            self.scroll_anchor = current
            self.scroll_started_ms = timestamp_ms
            return None
        if (self.scroll_started_ms is not None
                and timestamp_ms - self.scroll_started_ms
                >= SCROLL_MAX_CONTINUOUS_MS):
            self.pose_authorized = False
            return "scroll_hold_cap"
        dx = current[0] - self.scroll_anchor[0]
        dy = current[1] - self.scroll_anchor[1]
        if abs(dx) < SCROLL_RETURN_ZONE and abs(dy) < SCROLL_RETURN_ZONE:
            self.scroll_last_direction = None
            return None
        if max(abs(dx), abs(dy)) < self.scroll_threshold:
            return None
        if not self._scroll_capacity_available(timestamp_ms):
            self.pose_authorized = False
            return self._scroll_limit_reason()
        # Dominant axis avoids unintended diagonal scroll. Camera frame is
        # mirrored by the runtime before landmarks are classified.
        if abs(dy) >= abs(dx) * SCROLL_AXIS_DOMINANCE:
            direction = "up" if dy < 0 else "down"
        elif abs(dx) >= abs(dy) * SCROLL_AXIS_DOMINANCE:
            direction = "left" if dx < 0 else "right"
        else:
            return None
        if (self.scroll_last_ms is not None
                and timestamp_ms - self.scroll_last_ms < SCROLL_INTERVAL_MS):
            return None
        reason = self._input_safe()
        if reason:
            return reason
        scroll_wheel = getattr(self.cursor, "scroll_wheel", None)
        self.scroll_attempted += 1
        if not callable(scroll_wheel) or scroll_wheel(direction) is not True:
            self.scroll_denied += 1
            return "scroll_injection_failed"
        self.scroll_last_ms = timestamp_ms
        self.scroll_last_direction = direction
        self.scrolls += 1
        self._on_scroll_recorded(timestamp_ms)
        return direction

    def _move(self, current: tuple[float, float], timestamp_ms: int,
              *, palm_mode: bool = False):
        if self.point is None or self.filtered_point is None:
            self.point = current
            self.filtered_point = current
            self.last_motion_sample_ts = timestamp_ms
            return None
        # Smooth landmarks before conversion to screen pixels. Keep a
        # fractional pixel accumulator so slow subpixel displacement does
        # not vanish under int(round(...)) on every webcam frame.
        last = self.filtered_point
        speed = math.hypot(current[0] - last[0], current[1] - last[1])
        base_alpha = max(self.smooth_low, min(
            self.smooth_high, self.smooth_low + speed * 6.0))
        # Time-consistent EWMA: at low FPS a sample must compensate for
        # elapsed wall time rather than applying the SAME per-frame alpha.
        # Reference 33.3ms retains previous tuning at roughly 30 FPS.
        dt = (timestamp_ms - self.last_motion_sample_ts
              if self.last_motion_sample_ts is not None else 33)
        self.last_motion_sample_ts = timestamp_ms
        dt = max(8, min(140, dt))
        alpha = min(0.97, 1.0 - (1.0 - base_alpha) ** (dt / 33.333))
        # G19.5.1: cap the response to tiny alternating landmark noise.
        # For a two-position +/-0.001 palm wobble, 0.45 still exceeds the
        # 0.0012 movement deadzone when the initial anchor is offset.
        # 0.28 retains the deadzone even on sparse camera frames, while
        # alpha rises for purposeful travel (>0.003 normalized units).
        # This is O(1): no growing cache or relaxation of input safety.
        noise_alpha_cap = min(0.97, 0.28 + max(0.0, speed - 0.003) * 65.0)
        alpha = min(alpha, noise_alpha_cap)
        smooth = (last[0] + alpha * (current[0] - last[0]),
                  last[1] + alpha * (current[1] - last[1]))
        self.filtered_point = smooth
        dx_n = smooth[0] - self.point[0]
        dy_n = smooth[1] - self.point[1]
        zone = PALM_MOTION_DEADZONE if palm_mode else DEADZONE
        if abs(dx_n) < zone and abs(dy_n) < zone:
            # Relative to the last ACCEPTED hand anchor: jitter should
            # not repeatedly shift the pointer; gradual real motion
            # accumulates until it exceeds the threshold.
            return None
        self.point = smooth
        dx = max(-self.max_step, min(
            self.max_step, dx_n * self.bounds.width * self.gain))
        dy = max(-self.max_step, min(
            self.max_step, dy_n * self.bounds.height * self.gain))
        fx, fy = self.pointer_fractional
        fx = max(float(self.bounds.left), min(
            float(self.bounds.left + self.bounds.width - 1), fx + dx))
        fy = max(float(self.bounds.top), min(
            float(self.bounds.top + self.bounds.height - 1), fy + dy))
        # A fractional remainder from prior frames must never push
        # one Windows SetCursorPos call beyond the profile max-step.
        fx = max(float(self.expected[0] - self.max_step),
                 min(float(self.expected[0] + self.max_step), fx))
        fy = max(float(self.expected[1] - self.max_step),
                 min(float(self.expected[1] + self.max_step), fy))
        target = (round(fx), round(fy))
        # Preserve fractional remainder even when rounded position does
        # not change, so several tiny motions become a 1px step instead
        # of disappearing, without accumulating unlimited velocity.
        self.pointer_fractional = (fx, fy)
        if target == self.expected:
            return None
        reason = self._input_safe()
        if reason:
            return reason
        if self.cursor.move(*target) is not True:
            # Windows rejected SetCursorPos: no automatic retry or a
            # weaker physical-takeover guard.
            self.move_denied += 1
            return "cursor_move_failed"
        # The OS can make a small cursor adjustment after an accepted move.
        # Synchronize to an actual bounded readback instead of accumulating
        # a false divergence across frames. A >6px mismatch still stops.
        observed = self.cursor.position()
        if (type(observed) is not tuple or len(observed) != 2
                or any(type(x) is not int for x in observed)
                or not self._inside(self.bounds, observed)):
            # Invalid/unreadable OS position is NOT a safe handoff and
            # remains an immediate fail-closed stop in all modes.
            self.move_readback_mismatch += 1
            return "cursor_postcheck_failed"
        if math.hypot(observed[0] - target[0],
                      observed[1] - target[1]) > TAKEOVER_PX:
            # Foreground apps can clip/warp the cursor even when Win32
            # reports SetCursorPos success. A *valid* observed position
            # can safely become a new origin after neutral rearm, but
            # must NOT be treated as a successful gesture movement.
            self.move_readback_mismatch += 1
            return ("cursor_output_constrained"
                    if getattr(self, "external_handoff_enabled", False)
                    else "cursor_postcheck_failed")
        offset_x = observed[0] - target[0]
        offset_y = observed[1] - target[1]
        if offset_x or offset_y:
            self.move_os_adjusted += 1
            self.pointer_fractional = (fx + offset_x, fy + offset_y)
        self.expected = observed
        self.moves += 1
        self.last_motion_ts = timestamp_ms
        postcheck = self._input_safe()
        if postcheck is not None:
            self.move_readback_mismatch += 1
            if (getattr(self, "external_handoff_enabled", False) and
                    postcheck in ("manual_pointer_takeover",
                                  "mouse_button_held")):
                return "external_pointer_handoff"
            if postcheck == "emergency_f12":
                return "emergency_f12"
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
        if ((self.session_limit_ms is not None and
             timestamp_ms - self.started_ts >= self.session_limit_ms)
                or (self.move_cap is not None and
                    self.moves >= self.move_cap)):
            return self._halt("session_limit")
        gap = timestamp_ms - self.last_ts if self.last_ts is not None else 0
        self.last_ts = timestamp_ms
        try:
            unsafe = self._input_safe()
            if unsafe is not None:
                if (getattr(self, "external_handoff_enabled", False) and
                        unsafe in ("manual_pointer_takeover",
                                   "mouse_button_held")):
                    if not self._release():
                        return self._halt("drag_release_failed")
                    return self._result("paused", "external_pointer_handoff")
                return self._halt(unsafe)
            if gap > MAX_FRAME_GAP_MS:
                if not self._release():
                    return self._halt("drag_release_failed")
                self.pose, self.ready = "NEUTRAL", False
                self._reset_motion()
                self._reset_scroll()
                self.pose_authorized = False
                self.neutral_since = None
                return self._result("paused", "tracking_gap")

            palm = _safe_point(hand, 9)
            label = (GESTURES.get(pattern.states, "MOVE")
                     if isinstance(pattern, FingerPattern) else "MOVE")
            # Explicit per-session Capri action toggles. Disabled buttons
            # become cursor-only; a disabled fist remains stationary.
            if label == "LEFT_CLICK" and not self.allow_left:
                label = "MOVE"
            if label == "RIGHT_CLICK" and not self.allow_right:
                label = "MOVE"
            if label == "SCROLL" and not self.allow_scroll:
                label = "OPEN_PALM"
            if palm is None:
                label = "NO_HAND"
            # G21.5: always use INDEX TIP (8) for cursor motion,
            # regardless of opened fingers / current moving pose.
            # Landmark 9 remains the scroll-only palm anchor.
            landmark = 9 if label == "SCROLL" else self.cursor_landmark
            pt = _safe_point(hand, landmark)
            if pt is None:
                label = "NO_HAND"

            if (isinstance(pattern, FingerPattern)
                    and pattern.states == (True, True, True, True, True)
                    and palm is not None):
                label = "OPEN_PALM"

            if label in ("MOVE", "NO_HAND", "OPEN_PALM"):
                # Other visible poses move cursor only. A fully open palm
                # deliberately freezes cursor. All nonaction poses release
                # any held synthetic mouse button immediately.
                if not self._release():
                    return self._halt("drag_release_failed")
                previous_pose = self.pose
                self.pose = label
                self.pose_since = None
                self._reset_scroll()
                self.action_done = False
                self.pose_authorized = False
                if label == "NO_HAND":
                    self._reset_motion()
                    self.ready = False
                    self.neutral_since = None
                    return self._result("paused", "no_hand_no_interaction")
                if label == "OPEN_PALM":
                    self._reset_motion()
                    # Open palm is the deliberate stationary NEUTRAL pose:
                    # after NEUTRAL_DWELL_MS it can rearm without ever
                    # moving the cursor or pressing a button.
                    if previous_pose != "OPEN_PALM" or self.neutral_since is None:
                        self.neutral_since = timestamp_ms
                        self.ready = False
                    if timestamp_ms - self.neutral_since >= NEUTRAL_DWELL_MS:
                        self.ready = True
                    return self._result("paused", "open_palm_cursor_frozen")
                if previous_pose != "MOVE":
                    self._reset_motion()  # avoid jumps on gesture change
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
                # Preserve G14.4 fine-motion deadzone even with the
                # newly selected fixed landmark anchor.
                problem = self._move(pt, timestamp_ms, palm_mode=True)
                if problem:
                    if (problem in ("cursor_move_failed", "cursor_output_constrained",
                                "external_pointer_handoff") and
                            getattr(self, "external_handoff_enabled", False)):
                        if not self._release():
                            return self._halt("drag_release_failed")
                        self.ready = False
                        self.pose_authorized = False
                        self._reset_motion()
                        return self._result(
                        "paused",
                        "cursor_output_constrained"
                        if problem == "cursor_output_constrained" else
                        "external_pointer_handoff"
                        if problem == "external_pointer_handoff" else
                        "cursor_output_blocked")
                    return self._halt(problem)
                return self._result("moving", "cursor_only_no_action")

            if label != self.pose:
                if not self._release():
                    return self._halt("drag_release_failed")
                self.pose = label
                self.pose_since = timestamp_ms
                self._reset_motion()
                self._reset_scroll()
                self.last_motion_ts = timestamp_ms
                self.action_done = False
                self.pose_authorized = self.ready
                self.ready = False
                if not self.pose_authorized:
                    return self._result("paused", "requires_neutral")
                if label == "SCROLL":
                    # Calibrate at the FIRST eligible fist frame, not after
                    # dwell. An already deliberate displacement can then
                    # scroll on the first frame that passes SCROLL_START_MS.
                    self.scroll_anchor = palm
                    self.scroll_started_ms = timestamp_ms
                return self._result("waiting", "pose_dwell")

            if not self.pose_authorized:
                return self._result("paused", "requires_neutral")
            if self.pose_since is None:
                return self._result("paused", "requires_neutral")
            if timestamp_ms - self.pose_since < POSE_STABLE_MS:
                return self._result("waiting", "pose_dwell")

            # Fist scroll is anchored at first stable pose. No pointer move,
            # no LEFTDOWN, no drag. The backend accepts four named directions.
            if label == "SCROLL":
                if timestamp_ms - self.pose_since < SCROLL_START_MS:
                    return self._result("waiting", "scroll_pose_dwell")
                if self.hold_button is not None:
                    return self._halt("conflicting_hold")
                scroll_reason = self._scroll(palm, timestamp_ms)
                if scroll_reason in ("scroll_hold_cap", "scroll_session_cap"):
                    return self._result("paused", scroll_reason)
                if scroll_reason in ("up", "down", "left", "right"):
                    return self._result("scrolling", "scroll_" + scroll_reason)
                if scroll_reason is not None:
                    return self._halt(scroll_reason)
                return self._result("scrolling", "scroll_idle")

            problem = self._move(pt, timestamp_ms)
            if problem:
                if (problem == "cursor_move_failed" and
                        getattr(self, "external_handoff_enabled", False)):
                    if not self._release():
                        return self._halt("drag_release_failed")
                    self.ready = False
                    self.pose_authorized = False
                    self._reset_motion()
                    return self._result(
                        "paused",
                        "cursor_output_constrained"
                        if problem == "cursor_output_constrained" else
                        "external_pointer_handoff"
                        if problem == "external_pointer_handoff" else
                        "cursor_output_blocked")
                return self._halt(problem)
            if self.hold_button is not None:
                if (self.hold_since is not None
                        and timestamp_ms - self.hold_since >= MAX_HOLD_MS):
                    if not self._release():
                        return self._halt("click_release_failed")
                    self.pose_authorized = False
                    self.action_done = True
                    return self._result("paused", "hold_safety_limit")
                return self._result("holding", "left_hold" if
                                    self.hold_button == "LEFT"
                                    else "right_hold")
            if self.action_done:
                return self._result("paused", "requires_new_neutral")
            if (timestamp_ms - self.pose_since < CLICK_POSE_MS or
                    timestamp_ms - self.last_motion_ts < HOVER_SETTLE_MS or
                    self.left_clicks + self.right_clicks >= MAX_ACTIONS or
                    (self.last_action_ts is not None and
                     timestamp_ms - self.last_action_ts < ACTION_COOLDOWN_MS)):
                return self._result("moving", "hover_before_hold")

            side = "LEFT" if label == "LEFT_CLICK" else "RIGHT"
            method = "press_left" if side == "LEFT" else "press_right"
            problem = self._checked_action(method)
            if problem:
                return self._halt(problem)
            self.hold_button = side
            self.hold_since = timestamp_ms
            self.drag_held = side == "LEFT"
            self.action_done = True
            self.last_action_ts = timestamp_ms
            if side == "LEFT":
                self.left_clicks += 1
            else:
                self.right_clicks += 1
            return self._result("holding", "left_hold_started" if side == "LEFT"
                                else "right_hold_started")
        except (OSError, ValueError, TypeError, AttributeError):
            return self._halt("gesture_backend_failed")
