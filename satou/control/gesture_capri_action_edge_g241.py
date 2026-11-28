"""G24.1: strictly local, one-shot gesture -> Capri UI status action.

This lane does NOT send any mouse/keyboard input, acquire camera/mic,
communicate over a network, inspect windows or authorize arbitrary tools.
The owner session (G20.2) supplies the already frozen mapping and consent.
Independent of the G19 mouse gate because Windows can reject pointer
movement in Discord. An action needs a fresh protected Open Palm dwell.
"""
from __future__ import annotations

from satou.control.gesture_mapping_profile_g193 import POSE_IDS, PoseRule

LOCAL_ACTION_ID = "capri_status_ping"
LOCAL_EVENT = "[C16-G24] action=capri_status_ping"
ARM_DWELL_MS = 150
MIN_TRIGGER_MS = 300
MIN_COOLDOWN_MS = 1200
MAX_ACTIONS = 12
MAX_FRAME_GAP_MS = 700
_LOCAL_POSES = POSE_IDS - frozenset((
    "neutral_none", "open_palm", "cursor_only",
))


def is_local_action_rule(rule) -> bool:
    """An enabled local rule cannot grant a cursor or microphone action."""
    return (isinstance(rule, PoseRule) and
            rule.action == LOCAL_ACTION_ID and rule.enabled is True and
            rule.trigger is True and rule.hold is False and
            rule.move_cursor is False and
            type(rule.trigger_ms) is int and 20 <= rule.trigger_ms <= 1500 and
            type(rule.cooldown_ms) is int and 20 <= rule.cooldown_ms <= 2000 and
            type(rule.pose) is str and rule.pose in _LOCAL_POSES)


class CapriLocalActionEdge:
    """No mutable mapping. Fail-closed monotonic one-shot local action."""

    def __init__(self):
        self.armed = False
        self.open_palm_since = None
        self.pose_since = None
        self.last_pose = None
        self.last_ts = None
        self.last_emit = None
        self.count = 0

    def reset(self) -> None:
        self.armed = False
        self.open_palm_since = None
        self.pose_since = None
        self.last_pose = None

    def observe(self, pose, rule, now_ms, *,
                consented: bool, f12: bool, buttons_held: bool,
                tracking_ok: bool = True) -> str | None:
        """Return one fixed event or None. No OS calls, output or side effects.

        Only an already consented session with one tracked hand can fire.
        No-hand resets arming; a mapped Mic pose cannot be a local action.
        """
        if (consented is not True or f12 is True or
                buttons_held is True or tracking_ok is not True or
                type(now_ms) is not int or now_ms < 0 or
                (self.last_ts is not None and (
                    now_ms <= self.last_ts or
                    now_ms - self.last_ts > MAX_FRAME_GAP_MS))):
            self.reset()
            return None
        self.last_ts = now_ms
        if pose == "neutral_none" or type(pose) is not str:
            self.reset()
            return None
        if pose == "open_palm":
            self.last_pose = "open_palm"
            self.pose_since = None
            if self.open_palm_since is None:
                self.open_palm_since = now_ms
            if now_ms - self.open_palm_since >= ARM_DWELL_MS:
                self.armed = True
            return None
        self.open_palm_since = None
        if not is_local_action_rule(rule) or pose != rule.pose:
            # No action-to-action privilege borrowing. Any intervening
            # non-local pose requires a NEW protected Open Palm dwell.
            self.armed = False
            self.last_pose = pose
            self.pose_since = None
            return None
        if pose != self.last_pose:
            self.last_pose = pose
            self.pose_since = now_ms
            return None
        if not self.armed or self.pose_since is None:
            return None
        if now_ms - self.pose_since < max(MIN_TRIGGER_MS, rule.trigger_ms):
            return None
        if self.last_emit is not None and (
                now_ms - self.last_emit < max(MIN_COOLDOWN_MS, rule.cooldown_ms)):
            return None
        if self.count >= MAX_ACTIONS:
            self.armed = False
            return None
        self.last_emit = now_ms
        self.count += 1
        self.armed = False
        return LOCAL_EVENT
