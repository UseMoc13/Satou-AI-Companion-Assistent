"""C16-G10: pure, read-only Gesture lifecycle status for future Capri UI.

This is a PRESENTATION CONTRACT, not permission to open a camera or control the
OS cursor. Real authority remains the separate exact consent, GESTURE lease,
G7 cooperative OS input lock, F12/held-button stop and FingerMoveGate.
No files, sensors, Win32, model, IPC, cloud or coordinate storage are used.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import json


class GesturePhase(str, Enum):
    OFF = "off"
    PREARM = "prearm"
    WAITING_HAND = "waiting_hand"
    ARMED = "armed"
    MOVING = "moving"
    PAUSED = "paused"
    STOPPED = "stopped"


_ALLOWED_STOP_REASONS = frozenset({
    "emergency_f12", "manual_pointer_takeover", "mouse_button_held",
    "user_stop", "window_closed", "move_limit", "frame_limit",
    "session_limit", "hand_not_found", "tracking_lost",
    "startup_unstable", "camera_read_failed", "camera_unavailable",
    "lease_revoked", "desktop_input_busy_or_unavailable",
    "consent_denied", "cursor_unavailable", "cursor_move_failed",
    "cursor_postcheck_failed", "session_runtime_failed",
    "invalid_transition", "authorization_missing", "invalid_event",
    "cleanup_failed", "operator_stop",
})


@dataclass(frozen=True)
class GestureStatus:
    phase: str
    reason: str
    # Advisory UI indicators only. They do not grant OS control.
    ready_for_gesture: bool
    camera_may_be_active: bool
    cursor_can_move_after_new_frame: bool

    def json(self) -> str:
        """Bounded, constant-only UI event. Never interpolate caller text."""
        return json.dumps({
            "phase": self.phase, "reason": self.reason,
            "ready_for_gesture": self.ready_for_gesture,
            "camera_may_be_active": self.camera_may_be_active,
            "cursor_can_move_after_new_frame": self.cursor_can_move_after_new_frame,
        }, separators=(",", ":"), sort_keys=True)


class GestureStatusTracker:
    """Display-only state machine with no ability to launch or arm hardware."""

    def __init__(self):
        self._phase = GesturePhase.OFF
        self._reason = "idle"
        # A stopped session may STILL have an open camera until cleanup.
        self._session_cleanup_pending = False

    @property
    def phase(self) -> GesturePhase:
        return self._phase

    def snapshot(self) -> GestureStatus:
        phase = self._phase
        return GestureStatus(
            phase=phase.value,
            reason=self._reason,
            ready_for_gesture=phase in (GesturePhase.ARMED, GesturePhase.MOVING),
            camera_may_be_active=self._session_cleanup_pending,
            cursor_can_move_after_new_frame=phase in (
                GesturePhase.ARMED, GesturePhase.MOVING),
        )

    def _stop(self, reason: str) -> GestureStatus:
        self._phase = GesturePhase.STOPPED
        self._reason = reason if reason in _ALLOWED_STOP_REASONS else "operator_stop"
        return self.snapshot()

    def begin(self, *, approved: bool, gesture_lease_valid: bool,
              input_lock_held: bool) -> GestureStatus:
        """Presentation only: caller must *already* have real permissions."""
        if self._phase is not GesturePhase.OFF:
            return self._stop("invalid_transition")
        if not all(type(v) is bool for v in
                   (approved, gesture_lease_valid, input_lock_held)):
            return self._stop("authorization_missing")
        if not (approved and gesture_lease_valid and input_lock_held):
            return self._stop("authorization_missing")
        self._phase = GesturePhase.PREARM
        self._session_cleanup_pending = True
        self._reason = "waiting_stability"
        return self.snapshot()

    def event(self, event: str) -> GestureStatus:
        """Consume only enumerated synthetic lifecycle signals.

        A finished session cannot restart without explicit release cleanup.
        Invalid/out-of-order data STOP the status display fail-closed.
        """
        if self._phase is GesturePhase.STOPPED:
            return self.snapshot()
        if type(event) is not str:
            return self._stop("invalid_event")
        if event in _ALLOWED_STOP_REASONS:
            return self._stop(event)

        transitions = {
            (GesturePhase.PREARM, "stable"): (GesturePhase.WAITING_HAND, "waiting_open_hand"),
            (GesturePhase.WAITING_HAND, "open_anchor"): (GesturePhase.ARMED, "anchor_ready"),
            (GesturePhase.ARMED, "move"): (GesturePhase.MOVING, "bounded_motion"),
            (GesturePhase.MOVING, "move"): (GesturePhase.MOVING, "bounded_motion"),
            (GesturePhase.ARMED, "tracking_pause"): (GesturePhase.PAUSED, "tracking_paused"),
            (GesturePhase.MOVING, "tracking_pause"): (GesturePhase.PAUSED, "tracking_paused"),
            (GesturePhase.PAUSED, "open_anchor"): (GesturePhase.ARMED, "anchor_ready"),
            (GesturePhase.WAITING_HAND, "no_hand"): (GesturePhase.WAITING_HAND, "waiting_open_hand"),
            (GesturePhase.PAUSED, "no_hand"): (GesturePhase.PAUSED, "tracking_paused"),
            (GesturePhase.ARMED, "gesture_hold"): (GesturePhase.PAUSED, "gesture_not_open"),
            (GesturePhase.MOVING, "gesture_hold"): (GesturePhase.PAUSED, "gesture_not_open"),
        }
        next_state = transitions.get((self._phase, event))
        if next_state is None:
            return self._stop("invalid_transition")
        self._phase, self._reason = next_state
        return self.snapshot()

    def reset_after_cleanup(self, *, released: bool) -> GestureStatus:
        """OFF only after caller confirms camera closed and lock released."""
        if type(released) is not bool or not released:
            return self._stop("cleanup_failed")
        if self._phase is not GesturePhase.STOPPED:
            return self._stop("invalid_transition")
        self._phase = GesturePhase.OFF
        self._session_cleanup_pending = False
        self._reason = "idle"
        return self.snapshot()
