"""C16 G19.3a: opt-in, one-session, bounded mouse-only mapping gate.

Reuses G14's exact cursor position takeover guard, release-on-stop,
fractional smooth movement, scroll bounds and existing Win32 cursor backend.
No OS, camera, microphone, keyboard, provider or cloud is imported here.
The public G14 gate and non-mapped G15 behavior are unchanged.
"""
from __future__ import annotations

from satou.control.exclusive_modes_c16 import ControlLease, ExclusiveControl
from satou.control.gesture_finger_move_gate_g6_3b import _require_gesture
from satou.control.gesture_pose_catalog_g18 import recognize_pose
from satou.control.gesture_three_modes_g14 import (
    ThreeGestureGate, _safe_point, MAX_SESSION_MS, MAX_FRAME_GAP_MS,
    MAX_ACTIONS, MAX_DRAGS, MAX_HOLD_MS,
    NEUTRAL_DWELL_MS, HOVER_SETTLE_MS,
    SCROLL_MAX_PER_SESSION, SCROLL_MAX_CONTINUOUS_MS,
)
from satou.control.gesture_mapping_profile_g193 import (
    MappingSnapshot, SUPPORTED_RUNTIME_ACTIONS,
)
from satou.control.gesture_rate_budget_g193 import SlidingActionBudget
from satou.control.gesture_keyboard_slots_g242 import (
    KEYBOARD_ACTIONS, MIN_ACTION_COOLDOWN_MS,
    keyboard_slot_index, keyboard_rule_allowed,
)
from satou.control.gesture_mouse_dispatch_g211 import (
    button_route, scroll_route, guarded_dispatch, SCROLL_ROUTES,
    NAVIGATION_ROUTES, navigation_route,
)

# G19.3c: action quotas are safety RATE limits, not permanent session
# lockouts. They refill automatically while explicit consent stays valid.
# F12/Stop, physical takeover and 10min session expiration remain intact.
BUTTON_WINDOW_MS = 30_000
SCROLL_WINDOW_MS = 60_000
# One non-action classifier blip may interrupt a PRE-ACTION pose. Never
# bridge no-hand/open-palm, another enabled action, or an active mouse DOWN.
# This is not a new permission or a debounce on release.
PRE_ACTION_BLIP_MS = 100
# G24.5c: ONLY pre-DOWN Left/Right Hold may absorb a small burst
# of *non-action* classifier noise. Do not extend release tolerance
# once a synthetic button is actually down. No-hand/Open Palm remain
# immediate release; another mapped action never inherits authorization.
HOLD_PREPRESS_BLIP_MS = 150
HOLD_PREPRESS_MAX_BLIPS = 3
HOLD_PREPRESS_RECONFIRM_MS = 90

_BUTTON_ACTIONS = frozenset((
    "left_click", "right_click", "left_hold", "right_hold",
    "middle_click", "drag", "forward", "backward",
)) | KEYBOARD_ACTIONS
_SCROLL_ACTIONS = SCROLL_ROUTES
_NAV_ACTIONS = frozenset(NAVIGATION_ROUTES)


class MappedGestureGate(ThreeGestureGate):
    """Same approved cursor, controls and lease as G14; one frozen snapshot.

    No mapping change during a session. A visible Open Palm (always), or
    a stable mapped Cursor Move pose permitted by the frozen G22.3 rearm
    selection, must REARM before an action can fire. Direct action-to-action
    switching cannot bypass rearm. One-frame unknown /
    no hand and open palm immediately release any held OS mouse button.
    """

    def __init__(self, bounds, cursor, *, speed, tuning,
                 mapping: MappingSnapshot,
                 session_limit_ms: int | None = MAX_SESSION_MS):
        if not isinstance(mapping, MappingSnapshot):
            raise ValueError("invalid_mapping_snapshot")
        super().__init__(bounds, cursor, speed=speed, tuning=tuning,
                         session_limit_ms=session_limit_ms)
        self.mapping = mapping
        self.neutral_rearm_pose = (tuning.neutral_rearm_pose if tuning is
                                   not None else "cursor_move")
        self.pose = "neutral_none"
        self._trigger_fired = False
        self._hold_lockout = False
        self._last_confirmed_pose_ts = None
        self._blip_used = False
        self._hold_prepress_blips = 0
        self._hold_reconfirm_since = None
        # G24.6: no repeat authority without an already SUCCESSFUL action.
        self._same_pose_repeat_count = 0
        self._same_pose_repeat_anchor = None
        # G22.2: selected bounded window applies to click and navigation
        # only. Legacy G14/G15 30s remains the default for direct callers.
        # Drag 4/30s and scroll 100/60s remain independent safety limits.
        button_window = (tuning.action_rate_window_seconds * 1000
                         if tuning is not None else BUTTON_WINDOW_MS)
        self._button_budget = SlidingActionBudget(
            limit=(tuning.button_action_limit if tuning is not None
                   else MAX_ACTIONS), window_ms=button_window)
        # G21.2: bound drag starts separately (4 per rolling 30s);
        # no permanent session lockout, requires neutral rearm to retry.
        self._drag_budget = SlidingActionBudget(
            limit=(tuning.drag_action_limit if tuning is not None
                   else MAX_DRAGS),
            window_ms=(tuning.drag_rate_window_seconds * 1000
                       if tuning is not None else BUTTON_WINDOW_MS))
        self._scroll_budget = SlidingActionBudget(
            limit=(tuning.scroll_action_limit if tuning is not None
                   else SCROLL_MAX_PER_SESSION),
            window_ms=(tuning.scroll_rate_window_seconds * 1000
                       if tuning is not None else SCROLL_WINDOW_MS))
        self.navs = 0  # G22.1: successful XBUTTON navigation count only
        self.keyboards = 0  # G24.2: successful SendInput submissions only

    def resume_after_external_pointer(self, timestamp_ms: int) -> bool:
        if not super().resume_after_external_pointer(timestamp_ms):
            return False
        # Restore action-rearm rules; a click into another application
        # must not permit a held pose to immediately fire another click.
        self.pose = "neutral_none"
        self._trigger_fired = False
        self._hold_lockout = False
        self._last_confirmed_pose_ts = None
        self._blip_used = False
        self._hold_prepress_blips = 0
        self._hold_reconfirm_since = None
        self._same_pose_repeat_count = 0
        self._same_pose_repeat_anchor = None
        return True

    def _scroll_capacity_available(self, timestamp_ms: int) -> bool:
        return self._scroll_budget.available(timestamp_ms)

    def _on_scroll_recorded(self, timestamp_ms: int) -> None:
        # Called only after successful wheel injection; never on denial.
        if not self._scroll_budget.record(timestamp_ms):
            raise ValueError("scroll_budget_desync")

    def _scroll_limit_reason(self) -> str:
        return "mapped_scroll_rate_limit"

    def _allows_cursor_rearm(self, pose: str, rule) -> bool:
        # Never turn a mapped click/scroll/hold or disabled pose into a
        # hidden neutral privilege. Open Palm remains separately protected.
        return (rule is not None and rule.enabled and
                rule.action == "cursor_move" and
                (self.neutral_rearm_pose == "cursor_move" or
                 pose == self.neutral_rearm_pose))

    def _extra_rearm_label(self) -> str:
        # Fixed text for small local preview. Never use a user-provided
        # display label or grant an action to unrecognized hands.
        if self.neutral_rearm_pose == "cursor_move":
            if any(rule.enabled and rule.action == "cursor_move"
                   for rule in self.mapping.rules.values()):
                return "CURSOR MOVE"
            return ""
        labels = {
            "index_only": "INDEX",
            "thumb_only": "THUMB",
            "middle_only": "MIDDLE",
            "ring_only": "RING",
            "pinky_only": "PINKY",
        }
        selected = self.neutral_rearm_pose
        rule = self.mapping.for_pose(selected)
        return (labels.get(selected, "") if
                self._allows_cursor_rearm(selected, rule) else "")

    def rate_status(self, now_ms: int, pose: str | None = None) -> str:
        """Safe fixed-format preview status; no user content."""
        # UI should not claim DRAG quota during a Shaka click pose (or
        # vice versa). Existing no-pose calls retain historical priority.
        active = self.mapping.for_pose(pose) if pose is not None else None
        kind = active.action if active is not None and active.enabled else None
        drag_wait = self._drag_budget.retry_after_ms(now_ms)
        button_wait = self._button_budget.retry_after_ms(now_ms)
        scroll_wait = self._scroll_budget.retry_after_ms(now_ms)
        window_s = self._button_budget.window_ms // 1000
        drag_s = self._drag_budget.window_ms // 1000
        scroll_s = self._scroll_budget.window_ms // 1000
        # A successful Trigger-only pose does not request more input on
        # subsequent frames. Do NOT call it rate-limited for holding still.
        if (pose == self.pose and active is not None and active.enabled
                and active.trigger and not active.hold
                and self._trigger_fired):
            extra = self._extra_rearm_label()
            tail = " / " + extra if extra else ""
            return (("NAV DONE | OPEN PALM" + tail) if kind in _NAV_ACTIONS
                    else ("CLICK DONE | OPEN PALM" + tail)
                    if kind in _BUTTON_ACTIONS else "ACTION DONE")
        if kind == "cursor_move":
            if not self._allows_cursor_rearm(pose, active):
                return "CURSOR MOVE | OPEN PALM TO REARM"
            return ("REARM READY | " + (self._extra_rearm_label() or "CURSOR")
                    if self.ready else "CURSOR MOVE | REARM HOLD 150ms")
        if kind in _SCROLL_ACTIONS:
            return (f"SCROLL RATE {self._scroll_budget.limit}/{scroll_s}s wait {(scroll_wait + 999)//1000}s"
                    if scroll_wait else "SCROLL READY")
        if kind in _NAV_ACTIONS:
            return (f"NAV RATE {self._button_budget.limit}/{window_s}s wait {(button_wait + 999)//1000}s"
                    if button_wait else
                    f"NAV READY {self._button_budget.in_window}/{self._button_budget.limit} ({window_s}s)")
        if kind in _BUTTON_ACTIONS:
            if kind == "drag" and drag_wait:
                return f"DRAG RATE {self._drag_budget.limit}/{drag_s}s wait {(drag_wait + 999)//1000}s"
            return (f"CLICK RATE {self._button_budget.limit}/{window_s}s wait {(button_wait + 999)//1000}s"
                    if button_wait else
                    f"CLICK READY {self._button_budget.in_window}/{self._button_budget.limit} ({window_s}s)")
        # Keep the historical no-pose status contract for old G19.3c
        # diagnostics, while avoiding misleading warnings in the live
        # pose-specific preview for disabled/neutral gestures.
        if pose is None:
            if drag_wait:
                return f"DRAG RATE {self._drag_budget.limit}/{drag_s}s wait {(drag_wait + 999)//1000}s"
            if button_wait:
                return (f"CLICK RATE {self._button_budget.limit}/{window_s}s wait "
                        f"{(button_wait + 999)//1000}s")
            if scroll_wait:
                return f"SCROLL RATE {self._scroll_budget.limit}/{scroll_s}s wait {(scroll_wait + 999)//1000}s"
            return "CLICK/SCROLL READY"
        return "GESTURE READY | OPEN PALM TO ARM"

    def active_rate_profile(self) -> str:
        """Read-only ACTIVE session settings; not sensitive input data."""
        return (
            f"CLICK/NAV {self._button_budget.limit}/"
            f"{self._button_budget.window_ms // 1000}s | "
            f"DRAG {self._drag_budget.limit}/"
            f"{self._drag_budget.window_ms // 1000}s | "
            f"SCROLL {self._scroll_budget.limit}/"
            f"{self._scroll_budget.window_ms // 1000}s | "
            f"NEUTRAL {self.neutral_rearm_pose}")

    def live_rate_summary(self, now_ms: int) -> str:
        """Expire the three windows and show their actual current counts."""
        budgets = (self._button_budget, self._drag_budget,
                   self._scroll_budget)
        for budget in budgets:
            budget.retry_after_ms(now_ms)
        button, drag, scroll = budgets
        return (
            f"ACTIVE QUOTA C {button.in_window}/{button.limit}@"
            f"{button.window_ms // 1000}s "
            f"D {drag.in_window}/{drag.limit}@"
            f"{drag.window_ms // 1000}s "
            f"S {scroll.in_window}/{scroll.limit}@"
            f"{scroll.window_ms // 1000}s")

    def live_rate_status(self, now_ms: int, pose: str,
                         reason: str) -> str:
        """Only call a rate an input BLOCK when tick really denied it.

        Avoid confusing filled-but-idle quota, rearm, cooldown and dwell.
        Existing rate_status(now, pose) remains backward-compatible.
        """
        quotas = {
            "mapped_action_rate_limit": ("CLICK/NAV", self._button_budget),
            "mapped_drag_rate_limit": ("DRAG", self._drag_budget),
            "mapped_scroll_rate_limit": ("SCROLL", self._scroll_budget),
        }
        if reason in quotas:
            label, budget = quotas[reason]
            wait = (budget.retry_after_ms(now_ms) + 999) // 1000
            return (f"BLOCKED {label} {budget.in_window}/{budget.limit} "
                    f"wait {wait}s")
        if reason in ("mapped_requires_neutral",
                      "mapped_requires_new_neutral",
                      "mapped_navigation_rearm"):
            return "REARM NEEDED (NOT RATE)"
        if reason == "mapped_cooldown":
            rule = self.mapping.for_pose(pose)
            ms = 0
            if rule is not None and self.last_action_ts is not None:
                ms = max(0, rule.cooldown_ms -
                         (now_ms - self.last_action_ts))
            return f"COOLDOWN wait {ms}ms (NOT RATE)"
        if reason == "mapped_navigation_target_unavailable":
            return "NAV TARGET unavailable (NOT RATE)"
        if reason in ("mapped_pose_dwell", "mapped_action_dwell",
                      "mapped_hover_settle", "mapped_scroll_dwell"):
            return "WAIT: POSE / STABILITY (NOT RATE)"
        state = self.rate_status(now_ms, pose)
        if " RATE " in state:
            # Fully consumed, but not *attempted* this frame.
            return state.replace(" RATE ", " QUOTA FULL ").replace(
                " wait ", " refill ")
        return state

    def action_hint(self, reason: str, now_ms: int) -> str:
        """Accurate fixed-vocabulary GUI hint, never a permission bypass."""
        if reason == "mapped_auto_rearm_wait":
            active = self.mapping.for_pose(self.pose)
            if (active is not None and active.auto_rearm_enabled and
                    self._same_pose_repeat_anchor is not None):
                left = max(0, active.auto_rearm_delay_ms -
                           (now_ms - self._same_pose_repeat_anchor))
                return (f"AUTO REARM {left}ms / " +
                        f"{self._same_pose_repeat_count}/" +
                        f"{active.auto_rearm_max_repeats} ulang")
            return "AUTO REARM: waiting for original pose"
        if reason in ("mapped_requires_neutral", "mapped_requires_new_neutral",
                      "mapped_navigation_rearm"):
            extra = self._extra_rearm_label()
            return ("OPEN PALM 150ms" +
                    (" / " + extra + " 150ms" if extra else "") +
                    " to rearm (NOT a rate limit)")
        active = self.mapping.for_pose(self.pose)
        is_nav = (active is not None and active.enabled
                  and active.action in _NAV_ACTIONS)
        budgets = {
            "mapped_action_rate_limit": (
                "NAV" if is_nav else "CLICK", self._button_budget),
            "mapped_drag_rate_limit": ("DRAG", self._drag_budget),
            "mapped_scroll_rate_limit": ("SCROLL", self._scroll_budget),
        }
        if reason in budgets:
            label, budget = budgets[reason]
            wait = budget.retry_after_ms(now_ms)
            extra = self._extra_rearm_label()
            suffix = " / " + extra if extra else ""
            if wait:
                return (f"{label} RATE: wait {(wait + 999)//1000}s "
                        f"then OPEN PALM{suffix}")
            return f"{label} RATE ready: OPEN PALM{suffix} to rearm"
        if reason == "mapped_cooldown":
            rule = self.mapping.for_pose(self.pose)
            if rule is not None and self.last_action_ts is not None:
                remaining = max(0, rule.cooldown_ms -
                                (now_ms - self.last_action_ts))
                return f"COOLDOWN wait {remaining}ms (NOT a rate limit)"
            return "COOLDOWN waiting (NOT a rate limit)"
        if reason == "mapped_navigation_target_unavailable":
            return ("NAV: target unavailable; OPEN PALM" +
                    ((" / " + self._extra_rearm_label()) if
                     self._extra_rearm_label() else ""))
        if reason in ("hold_safety_limit", "drag_safety_limit",
                      "scroll_hold_cap"):
            return "HOLD LIMIT: release + OPEN PALM to rearm"
        return ""

    @staticmethod
    def _is_auto_drag(rule) -> bool:
        # Only an explicitly saved left Hold-only + MoveCursor mapping.
        # Never infer permission from finger positions or current HWND.
        return (rule.auto_rearm_enabled and rule.enabled and
                rule.action == "left_hold" and rule.move_cursor and
                rule.hold and not rule.trigger)

    def _same_pose_repeat_gate(self, rule, ts: int):
        """Opt-in same-pose rearm only AFTER an input succeeded or Hold ended.

        Never creates a synthetic DOWN itself. The normal action path must
        still recheck native takeover, cooldown, rate quota and owner lease.
        No-hand/Open Palm/pose switch reset this entire counter first.
        """
        if (not rule.auto_rearm_enabled or
                rule.action not in (
                    "left_click", "right_click", "left_hold", "right_hold")
                or self.hold_button is not None or
                not self.pose_authorized or
                self._same_pose_repeat_anchor is None):
            return None
        completed = (self._trigger_fired if rule.trigger and not rule.hold
                     else self._hold_lockout if rule.hold and not rule.trigger
                     else False)
        if not completed:
            return None
        if self._same_pose_repeat_count >= rule.auto_rearm_max_repeats:
            return "mapped_requires_new_neutral"
        if ts - self._same_pose_repeat_anchor < rule.auto_rearm_delay_ms:
            return "mapped_auto_rearm_wait"
        if not self._button_budget.available(ts):
            self.pose_authorized = False
            self._same_pose_repeat_anchor = None
            return "mapped_action_rate_limit"
        # Repeated left-held movement also consumes the independent Drag
        # rolling quota. Never turn a rejected repeat into a future
        # automatic action after quota refill.
        if (self._is_auto_drag(rule) and
                not self._drag_budget.available(ts)):
            self.pose_authorized = False
            self._same_pose_repeat_anchor = None
            return "mapped_drag_rate_limit"
        # Still the EXACT original pose, only after the fresh button UP
        # (for Hold) or the previous click has completed. Never rearm
        # after unsafe no-hand, manual takeover, or another enabled action.
        self._same_pose_repeat_count += 1
        self._same_pose_repeat_anchor = None
        self._trigger_fired = False
        self._hold_lockout = False
        self._hold_prepress_blips = 0
        self._hold_reconfirm_since = None
        self._blip_used = False
        self.pose_since = ts
        return "mapped_auto_rearmed"

    def _enter(self, pose: str, ts: int, palm):
        if not self._release():
            return "drag_release_failed"
        self.pose = pose
        self.pose_since = ts
        self._last_confirmed_pose_ts = ts
        self._blip_used = False
        self._hold_prepress_blips = 0
        self._hold_reconfirm_since = None
        self._same_pose_repeat_count = 0
        self._same_pose_repeat_anchor = None
        self._trigger_fired = False
        self._hold_lockout = False
        self.action_done = False
        self._reset_motion()
        self._reset_scroll()
        self.last_motion_ts = ts
        self.pose_authorized = self.ready
        self.ready = False
        if pose == "fist" or self.mapping.for_pose(pose).action in _SCROLL_ACTIONS:
            self.scroll_anchor = palm
            self.scroll_started_ms = ts
        return None

    def _pause_release(self, pose: str, ts: int):
        if not self._release():
            return self._halt("drag_release_failed")
        previous = self.pose
        self.pose = pose
        self.pose_since = None
        self.pose_authorized = False
        self._last_confirmed_pose_ts = None
        self._blip_used = False
        self._hold_prepress_blips = 0
        self._hold_reconfirm_since = None
        self._same_pose_repeat_count = 0
        self._same_pose_repeat_anchor = None
        self._reset_motion()
        self._reset_scroll()
        self._trigger_fired = False
        self._hold_lockout = False
        if pose == "neutral_none":
            self.ready = False
            self.neutral_since = None
            return self._result("paused", "no_hand_no_interaction")
        if previous != "open_palm" or self.neutral_since is None:
            self.neutral_since = ts
            self.ready = False
        if ts - self.neutral_since >= NEUTRAL_DWELL_MS:
            self.ready = True
        return self._result("paused", "open_palm_cursor_frozen")

    def _scroll_once(self, rule, palm, ts: int) -> str | None:
        # G21.1: validate the *action* with a fixed no-cursor-move
        # whitelist before touching the existing G14/G19 wheel backend.
        if scroll_route(rule.action, move_cursor=rule.move_cursor) is None:
            return "invalid_mapping_action"
        # All direction/volume limits inherited from G14 or stronger.
        if self.scroll_started_ms is not None and (
                ts - self.scroll_started_ms >=
                min(rule.max_hold_ms, SCROLL_MAX_CONTINUOUS_MS)):
            self._hold_lockout = True
            return "scroll_hold_cap"
        if (self.scroll_last_ms is not None and
                ts - self.scroll_last_ms < max(85, rule.repeat_ms)):
            return None
        if rule.action == "scroll_universal":
            # Hand offset/axis determine whether scroll is due.
            # An idle hand does not produce a limit error merely because
            # the budget is full.
            return self._scroll(palm, ts)
        if not self._scroll_capacity_available(ts):
            # Fixed-direction scroll: quota only checked when due.
            self.pose_authorized = False
            return "mapped_scroll_rate_limit"
        reason = self._input_safe()
        if reason:
            return reason
        direction = "up" if rule.action == "scroll_up" else "down"
        method = getattr(self.cursor, "scroll_wheel", None)
        self.scroll_attempted += 1
        if not callable(method) or method(direction) is not True:
            self.scroll_denied += 1
            return "scroll_injection_failed"
        self.scrolls += 1
        self.scroll_last_ms = ts
        self._on_scroll_recorded(ts)
        return direction

    def tick(self, hand, pattern, timestamp_ms: int, *,
             control: ExclusiveControl,
             lease: ControlLease):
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
        gap = (timestamp_ms - self.last_ts
               if self.last_ts is not None else 0)
        self.last_ts = timestamp_ms
        try:
            danger = self._input_safe()
            if danger is not None:
                if (getattr(self, "external_handoff_enabled", False) and
                        danger in ("manual_pointer_takeover",
                                   "mouse_button_held")):
                    if not self._release():
                        return self._halt("drag_release_failed")
                    # A physical takeover invalidates all same-pose
                    # automatic retries, even if the next input frame
                    # happens to report the original gesture.
                    self._same_pose_repeat_anchor = None
                    self._same_pose_repeat_count = 0
                    self.pose_authorized = False
                    return self._result("paused", "external_pointer_handoff")
                return self._halt(danger)
            if gap > MAX_FRAME_GAP_MS:
                if not self._release():
                    return self._halt("drag_release_failed")
                self.pose = "neutral_none"
                self._last_confirmed_pose_ts = None
                self._blip_used = False
                self._hold_prepress_blips = 0
                self._hold_reconfirm_since = None
                self._same_pose_repeat_count = 0
                self._same_pose_repeat_anchor = None
                self.ready = False
                self.pose_authorized = False
                self.neutral_since = None
                self._trigger_fired = False
                self._reset_motion()
                self._reset_scroll()
                return self._result("paused", "tracking_gap")

            pose = recognize_pose(hand, pattern)
            palm = _safe_point(hand, 9)
            if palm is None:
                pose = "neutral_none"
            if pose in ("neutral_none", "open_palm"):
                return self._pause_release(pose, timestamp_ms)

            rule = self.mapping.for_pose(pose)
            if rule is None or (rule.enabled and
                                rule.action not in SUPPORTED_RUNTIME_ACTIONS):
                return self._halt("invalid_mapping_action")
            # G24.5c: selected Right/Left Hold needs pre-DOWN stability.
            # Keep the old ONE-blip policy for clicks, keyboard and drag.
            # Hold-only permits up to 3 short non-action classifier frames,
            # but none of those frames authorizes or injects a button DOWN.
            # Never bridge no hand/Open Palm (handled above), a switch to
            # another enabled action, or an ALREADY HELD mouse button.
            if (self.pose != pose and self.pose_authorized
                    and self.hold_button is None
                    and not self._trigger_fired
                    and self._last_confirmed_pose_ts is not None
                    and rule.action != "pause_release"):
                current_rule = self.mapping.for_pose(self.pose)
                if (current_rule is not None and current_rule.enabled
                        and current_rule.action in _BUTTON_ACTIONS
                        and (not rule.enabled or rule.action in (
                            "none", "cursor_move"))):
                    hold_only = (
                        current_rule.action in ("left_hold", "right_hold")
                        and current_rule.hold and not current_rule.trigger)
                    elapsed = timestamp_ms - self._last_confirmed_pose_ts
                    if (hold_only and not self._hold_lockout
                            and 0 < elapsed <= HOLD_PREPRESS_BLIP_MS
                            and self._hold_prepress_blips
                            < HOLD_PREPRESS_MAX_BLIPS):
                        self._hold_prepress_blips += 1
                        self._hold_reconfirm_since = None
                        return self._result("waiting",
                                            "mapped_pose_blip_guard")
                    if (not hold_only and not self._blip_used
                            and 0 < elapsed <= PRE_ACTION_BLIP_MS):
                        self._blip_used = True
                        return self._result("waiting",
                                            "mapped_pose_blip_guard")
            if (not rule.enabled or
                    rule.action in ("none", "pause_release")):
                # Disabling a pose never falls back to OS mouse movement.
                if not self._release():
                    return self._halt("drag_release_failed")
                self.pose = pose
                self.ready = False
                self.pose_authorized = False
                self._last_confirmed_pose_ts = None
                self._blip_used = False
                self._hold_prepress_blips = 0
                self._hold_reconfirm_since = None
                self._same_pose_repeat_count = 0
                self._same_pose_repeat_anchor = None
                self.neutral_since = None
                self._reset_motion()
                self._reset_scroll()
                return self._result("paused", "mapping_pose_disabled")

            if rule.action == "cursor_move":
                if not self._release():
                    return self._halt("drag_release_failed")
                old_pose = self.pose
                self.pose = pose
                self.pose_authorized = False
                self.pose_since = None
                self._last_confirmed_pose_ts = None
                self._blip_used = False
                self._hold_prepress_blips = 0
                self._hold_reconfirm_since = None
                self._same_pose_repeat_count = 0
                self._same_pose_repeat_anchor = None
                self._reset_scroll()
                self._trigger_fired = False
                if old_pose != pose:
                    self._reset_motion()
                    self.neutral_since = timestamp_ms
                    self.ready = False
                if self.neutral_since is None:
                    self.neutral_since = timestamp_ms
                if (self._allows_cursor_rearm(pose, rule) and
                        timestamp_ms - self.neutral_since >= NEUTRAL_DWELL_MS):
                    self.ready = True
                elif not self._allows_cursor_rearm(pose, rule):
                    # User-selected alternate mode deliberately does not
                    # arm on a DIFFERENT cursor-moving handshape.
                    self.ready = False
                if rule.move_cursor:
                    # G21.5: index fingertip (landmark 8) is the sole
                    # cursor anchor in both moving and mapped-action modes.
                    # Keep landmark 9 for scroll measurement ONLY.
                    point = _safe_point(hand, self.cursor_landmark)
                    if point is None:
                        return self._pause_release("neutral_none", timestamp_ms)
                    # Fine-motion deadzone remains unchanged by pointer anchor.
                    problem = self._move(point, timestamp_ms, palm_mode=True)
                    if problem:
                        return self._cursor_output_failure(problem)
                return self._result("moving", "mapped_cursor_only")

            if self.pose == pose:
                self._last_confirmed_pose_ts = timestamp_ms
                # Once classifier recovers, demand a fresh confirmed
                # uninterrupted window before a Hold DOWN can fire.
                if (self._hold_prepress_blips > 0
                        and self._hold_reconfirm_since is None):
                    self._hold_reconfirm_since = timestamp_ms
            if self.pose != pose:
                problem = self._enter(pose, timestamp_ms, palm)
                if problem:
                    return self._halt(problem)
                return self._result("waiting", "mapped_requires_neutral"
                                    if not self.pose_authorized
                                    else "mapped_pose_dwell")
            if not self.pose_authorized or self.pose_since is None:
                return self._result("paused", "mapped_requires_neutral")
            age = timestamp_ms - self.pose_since
            if age < 20:
                return self._result("waiting", "mapped_pose_dwell")
            if (self._hold_prepress_blips > 0
                    and self.hold_button is None
                    and rule.action in ("left_hold", "right_hold")
                    and rule.hold and not rule.trigger
                    and (self._hold_reconfirm_since is None or
                         timestamp_ms - self._hold_reconfirm_since
                         < HOLD_PREPRESS_RECONFIRM_MS)):
                # The original HoldStartMs still applies. This additional
                # post-blip confirmation PREVENTS a press on a single
                # lucky Horns frame after several ILY/cursor_only frames.
                return self._result("waiting", "mapped_action_dwell")

            if rule.auto_rearm_enabled:
                repeat = self._same_pose_repeat_gate(rule, timestamp_ms)
                if repeat is not None:
                    if repeat == "mapped_auto_rearmed":
                        # Keep ordinary TriggerMs / HoldStartMs per cycle.
                        return self._result("waiting",
                                            "mapped_auto_rearm_wait")
                    return self._result("waiting" if repeat in (
                        "mapped_auto_rearm_wait",
                        "mapped_requires_new_neutral") else "paused", repeat)

            if rule.action in _SCROLL_ACTIONS:
                if self.hold_button is not None:
                    return self._halt("conflicting_hold")
                due_trigger = rule.trigger and not self._trigger_fired and (
                    age >= rule.trigger_ms)
                due_hold = rule.hold and not self._hold_lockout and (
                    age >= rule.hold_start_ms)
                if not (due_trigger or due_hold):
                    return self._result("waiting", "mapped_scroll_dwell")
                direction = self._scroll_once(rule, palm, timestamp_ms)
                if direction in ("scroll_hold_cap", "scroll_session_cap",
                                 "mapped_scroll_rate_limit"):
                    return self._result("paused", direction)
                if direction in ("up", "down", "left", "right"):
                    if due_trigger:
                        self._trigger_fired = True
                    return self._result("scrolling", "scroll_" + direction)
                if direction is not None:
                    return self._cursor_output_failure(direction)
                return self._result("waiting", "mapped_scroll_idle")

            # G21.2: drag is never a click and never moves without cursor
            # permission. Validate again on each frame in addition to
            # strict pre-camera snapshot parsing (fail closed if forged).
            if rule.action == "drag" and (
                    rule.trigger or not rule.hold or not rule.move_cursor):
                return self._halt("invalid_mapping_action")

            # Check the hold deadline BEFORE a movement tick. A drag
            # must never produce another pointer move at/after its cap.
            if (rule.action == "drag" and self.hold_button is not None
                    and self.hold_since is not None and
                    timestamp_ms - self.hold_since >=
                    min(rule.max_hold_ms, MAX_HOLD_MS)):
                if not self._release():
                    return self._halt("drag_release_failed")
                self._hold_lockout = True
                self.pose_authorized = False  # no cursor movement until re-arm
                return self._result("paused", "drag_safety_limit")

            # G24.6b: for explicit auto-drag, check MaxHold BEFORE the
            # next movement. A due release must not move even one frame
            # while still holding the old LEFT DOWN.
            auto_drag = self._is_auto_drag(rule)
            hold_first_motion = rule.cursor_move_while_holding_only
            if ((auto_drag or hold_first_motion)
                    and self.hold_button is not None and
                    self.hold_since is not None and
                    timestamp_ms - self.hold_since >=
                    min(rule.max_hold_ms, MAX_HOLD_MS)):
                if not self._release():
                    return self._halt("drag_release_failed")
                self._hold_lockout = True
                if auto_drag:
                    self._same_pose_repeat_anchor = timestamp_ms
                self._reset_motion()
                return self._result("paused", "hold_safety_limit")

            # During the auto-drag cooldown/rearm/next HoldStart there
            # must be no pointer injection from the old pose. Movement
            # resumes only AFTER a fresh successful LEFT DOWN. Initial
            # prepress cursor positioning retains existing behavior.
            auto_drag_waiting = (auto_drag and self.hold_button is None
                                 and (self._hold_lockout or
                                      self._same_pose_repeat_count > 0))
            if rule.move_cursor and not auto_drag_waiting:
                point = _safe_point(hand, self.cursor_landmark)
                if point is None:
                    return self._pause_release("neutral_none", timestamp_ms)
                # G24.6c: selecting Hold-first only changes *when* the
                # ordinary bounded _move may run. LEFT/RIGHT DOWN must
                # succeed first, not merely be due or in its dwell.
                # Therefore cursor motion cannot indefinitely renew
                # the HOVER_SETTLE timer before the hold begins.
                if not hold_first_motion or self.hold_button is not None:
                    problem = self._move(point, timestamp_ms)
                    if problem:
                        return self._cursor_output_failure(problem)
            if self.hold_button is not None:
                if self.hold_since is not None and (
                        timestamp_ms - self.hold_since >=
                        min(rule.max_hold_ms, MAX_HOLD_MS)):
                    if not self._release():
                        return self._halt("click_release_failed")
                    self._hold_lockout = True
                    if (rule.auto_rearm_enabled and
                            rule.action in ("left_hold", "right_hold") and
                            not rule.trigger and self.pose_authorized):
                        self._same_pose_repeat_anchor = timestamp_ms
                    return self._result("paused", "hold_safety_limit")
                return self._result(
                    "dragging" if rule.action == "drag" else "holding",
                    "mapped_drag_moving" if rule.action == "drag"
                    else "mapped_button_hold")

            if (rule.move_cursor and not hold_first_motion and
                    self.last_motion_ts is not None and
                    timestamp_ms - self.last_motion_ts < HOVER_SETTLE_MS):
                return self._result("waiting", "mapped_hover_settle")
            # G24.2: five configured, one-shot keyboard presets. These
            # never borrow the mouse route, a held-button state, or a
            # disabled/empty slot. All consent, owner lease, Open Palm,
            # F12, focus, per-pose cooldown and button rate guards apply.
            if rule.action in KEYBOARD_ACTIONS:
                slots = self.mapping.keyboard_slots
                if (not keyboard_rule_allowed(rule, slots) or
                        self.hold_button is not None):
                    return self._halt("invalid_keyboard_mapping")
                if self._trigger_fired:
                    return self._result("waiting", "mapped_requires_new_neutral")
                if age < max(300, rule.trigger_ms):
                    return self._result("waiting", "mapped_keyboard_dwell")
                if (self.last_action_ts is not None and
                        timestamp_ms - self.last_action_ts <
                        max(MIN_ACTION_COOLDOWN_MS, rule.cooldown_ms)):
                    return self._result("waiting", "mapped_cooldown")
                if not self._button_budget.available(timestamp_ms):
                    self.pose_authorized = False
                    return self._result("paused", "mapped_action_rate_limit")
                slot = keyboard_slot_index(rule.action)
                preset = slots[slot]
                # Recheck lease/physical takeover immediately before
                # keyboard I/O, even though the tick already checked.
                _require_gesture(control, lease)
                problem = self._input_safe()
                if problem is not None:
                    return self._cursor_output_failure(problem)
                sender = getattr(self.cursor, "send_keyboard_shortcut", None)
                if not callable(sender):
                    return self._halt("keyboard_backend_unavailable")
                try:
                    submitted = sender(preset) is True
                except (OSError, AttributeError, TypeError, ValueError):
                    submitted = False
                if not submitted:
                    # Backend performs best-effort KEYUP-only on partial
                    # injection. Never auto-retry a keyboard DOWN.
                    return self._halt("keyboard_injection_failed")
                self._trigger_fired = True
                self.last_action_ts = timestamp_ms
                if not self._button_budget.record(timestamp_ms):
                    return self._halt("keyboard_budget_desync")
                self.keyboards += 1
                return self._result(
                    "triggered", "mapped_keyboard_slot_" + str(slot + 1))

            # G22.1: Trigger-only XBUTTON navigation is NOT a held mouse
            # button. It needs a known foreground browser/Explorer window
            # under the cursor; unsupported contexts never inject input.
            # Reuse the selected 12 actions per 10/15/30s, 20ms+ per-pose
            # cooldown, 150ms Open Palm rearm, F12 and active lease checks.
            if rule.action in _NAV_ACTIONS:
                method = navigation_route(
                    rule.action, trigger=rule.trigger, hold=rule.hold,
                    move_cursor=rule.move_cursor)
                if method is None or self.hold_button is not None:
                    return self._halt("invalid_mapping_action")
                # Already-fired one-shot NEVER tests the quota again.
                # Only check quota when a fresh authorized input is due.
                if self._trigger_fired:
                    return self._result("waiting", "mapped_navigation_rearm")
                if age < rule.trigger_ms:
                    return self._result("waiting", "mapped_action_dwell")
                if (self.last_action_ts is not None
                        and timestamp_ms - self.last_action_ts
                        < rule.cooldown_ms):
                    return self._result("waiting", "mapped_cooldown")
                if not self._button_budget.available(timestamp_ms):
                    self.pose_authorized = False
                    return self._result("paused", "mapped_action_rate_limit")
                context_check = getattr(
                    self.cursor, "navigation_target_allowed", None)
                if (not callable(context_check) or
                        context_check() is not True):
                    # NO auto-navigation when a browser later gains focus.
                    # Fresh Open Palm rearm is mandatory after bad context.
                    self.pose_authorized = False
                    return self._result(
                        "paused", "mapped_navigation_target_unavailable")
                result = guarded_dispatch(self.cursor, method, self._input_safe)
                if result is not None:
                    return self._cursor_output_failure(result)
                self._trigger_fired = True
                self.last_action_ts = timestamp_ms
                if not self._button_budget.record(timestamp_ms):
                    return self._halt("button_budget_desync")
                self.navs += 1
                return self._result(
                    "triggered", "mapped_navigation_" + rule.action)

            # G21.1: fixed allowlisted routing, never derive a native
            # method name from mutable pose/action text. G19.2.5 permits
            # both Trigger and Hold for left/right mouse mappings.
            route = button_route(
                rule.action, trigger=rule.trigger, hold=rule.hold)
            if route is None:
                return self._halt("invalid_mapping_action")
            side = route.side
            # G22.2: Do not mark an already completed Trigger-only gesture
            # RATE LIMITED just because the last click filled the quota.
            if rule.trigger and self._trigger_fired and not rule.hold:
                return self._result("waiting", "mapped_requires_new_neutral")

            if rule.trigger and not self._trigger_fired and age >= rule.trigger_ms:
                # Check only at actual injection time; not while posing.
                if not self._button_budget.available(timestamp_ms):
                    self.pose_authorized = False
                    return self._result("paused", "mapped_action_rate_limit")
                if (self.last_action_ts is not None and
                        timestamp_ms - self.last_action_ts < rule.cooldown_ms):
                    return self._result("waiting", "mapped_cooldown")
                result = guarded_dispatch(
                    self.cursor, route.click_method, self._input_safe)
                if result:
                    return self._cursor_output_failure(result)
                self._trigger_fired = True
                self.last_action_ts = timestamp_ms
                if not self._button_budget.record(timestamp_ms):
                    return self._halt("button_budget_desync")
                if (rule.auto_rearm_enabled and
                        rule.trigger and not rule.hold):
                    self._same_pose_repeat_anchor = timestamp_ms
                if side == "left":
                    self.left_clicks += 1
                elif side == "right":
                    self.right_clicks += 1
                return self._result("triggered", "mapped_" + side + "_click")

            if rule.hold and not self._hold_lockout and age >= rule.hold_start_ms:
                # G21.2 drag starts are rate-limited independently of
                # ordinary clicks. A refill must NOT auto-press until
                # a new neutral/open-palm authorization.
                if (rule.action == "drag" or auto_drag) and not self._drag_budget.available(
                        timestamp_ms):
                    self.pose_authorized = False
                    return self._result("paused", "mapped_drag_rate_limit")
                # Trigger+Hold: require the Trigger first; then a separate
                # bounded cooldown before DOWN so there is no reentrant press.
                if rule.trigger and not self._trigger_fired:
                    return self._result("waiting", "mapped_trigger_first")
                # A bounded Hold also consumes an action quota, but only
                # when a genuine fresh DOWN is about to be sent.
                if not self._button_budget.available(timestamp_ms):
                    self.pose_authorized = False
                    return self._result("paused", "mapped_action_rate_limit")
                if (self.last_action_ts is not None and
                        timestamp_ms - self.last_action_ts < rule.cooldown_ms):
                    return self._result("waiting", "mapped_cooldown")
                result = guarded_dispatch(
                    self.cursor, route.press_method, self._input_safe)
                if result:
                    return self._cursor_output_failure(result)
                self.hold_button = side.upper()
                self.hold_since = timestamp_ms
                self.drag_held = side == "left"
                if hold_first_motion:
                    # Anchor the next camera frame at the newly pressed
                    # pointer position; never apply accumulated movement
                    # from frames where no mouse button was held.
                    self._reset_motion()
                self.last_action_ts = timestamp_ms
                if not self._button_budget.record(timestamp_ms):
                    return self._halt("button_budget_desync")
                if rule.action == "drag" or auto_drag:
                    if not self._drag_budget.record(timestamp_ms):
                        return self._halt("drag_budget_desync")
                    self.drags += 1
                if side == "left":
                    self.left_clicks += 1
                else:
                    self.right_clicks += 1
                return self._result("holding",
                                    "mapped_drag_hold" if rule.action == "drag"
                                    else "mapped_" + side + "_hold")
            return self._result("waiting", "mapped_action_dwell")
        except (OSError, ValueError, TypeError, AttributeError):
            return self._halt("mapped_backend_failed")
