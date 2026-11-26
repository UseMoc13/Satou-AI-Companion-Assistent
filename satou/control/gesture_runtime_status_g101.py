"""C16-G10.1: sanitized local-only runtime status projection.

This adapter translates *already decided* G6.3B gate results into an
inert display model. It neither grants an input lease nor reads camera,
cursor, system/window contents, private memory, disk or cloud.

The optional sink receives only a whitelisted five-field JSON string.
No landmarks, coordinates, frames or raw error details can enter it.
"""
from __future__ import annotations

from satou.control.gesture_status_g10 import (
    GesturePhase, GestureStatusTracker, _ALLOWED_STOP_REASONS,
)


class LocalStatusPublishError(RuntimeError):
    """Observer failure means the host controller should stop fail-closed."""


class LocalGestureStatusObserver:
    def __init__(self, sink):
        if not callable(sink):
            raise TypeError("Trusted local status callback required")
        self._sink = sink
        self._tracker = GestureStatusTracker()
        self._last_json: str | None = None

    @property
    def phase(self) -> GesturePhase:
        return self._tracker.phase

    def _emit(self, status) -> None:
        # Emit transitions, not all camera frames; cap and redact before sink.
        payload = status.json()
        if payload == self._last_json:
            return
        try:
            self._sink(payload)
        except Exception:
            raise LocalStatusPublishError("status_sink_unavailable") from None
        self._last_json = payload

    def begin(self, *, consent_confirmed: bool, lease_valid: bool,
              lock_held: bool) -> None:
        result = self._tracker.begin(
            approved=consent_confirmed,
            gesture_lease_valid=lease_valid,
            input_lock_held=lock_held)
        self._emit(result)
        if result.phase == "stopped":
            raise LocalStatusPublishError("status_start_denied")

    def stable(self) -> None:
        if self.phase is GesturePhase.PREARM:
            self._emit(self._tracker.event("stable"))

    def observe_gate(self, *, status: str, reason: str) -> None:
        """Feed only normalized G6 gate enums; no preview/coordinates."""
        if self.phase in (GesturePhase.OFF, GesturePhase.STOPPED):
            return
        if status == "stopped":
            self.stop(reason)
            return
        if status == "armed" and reason == "first_open_frame":
            self._emit(self._tracker.event("open_anchor"))
            return
        if status == "moved" and reason == "bounded_motion":
            self._emit(self._tracker.event("move"))
            return
        if status == "paused" and reason in (
            "waiting_for_hand", "reacquiring_hand", "tracking_lost",
            "hand_unreliable", "hand_not_open", "frame_gap",
        ):
            if self.phase in (GesturePhase.ARMED, GesturePhase.MOVING):
                self._emit(self._tracker.event("tracking_pause"))
            elif self.phase in (GesturePhase.WAITING_HAND, GesturePhase.PAUSED):
                self._emit(self._tracker.event("no_hand"))
            return
        # Deadzone, motion limit, and ordinary no-op frames never invent
        # a capability transition. Unsupported decisions are not echoed.

    def stop(self, reason: str) -> None:
        if self.phase is not GesturePhase.STOPPED:
            # A runtime stop reason is not a lifecycle transition token.
            # Unknown/error values must be mapped to one constant, never
            # echoed to the local UI; 'event' itself rightly rejects
            # unknown transition tokens as invalid_transition.
            safe_reason = (
                reason if type(reason) is str and reason in _ALLOWED_STOP_REASONS
                else "operator_stop"
            )
            self._emit(self._tracker.event(safe_reason))

    def cleaned_up(self, *, released: bool) -> None:
        """Call ONLY after camera cleanup and G7 lock release are verified."""
        self._emit(self._tracker.reset_after_cleanup(released=released))
