"""G23.3g: map trusted G14 runtime *exit outcomes* to owner cancellation.

This is a pure bridge. Never derive authority from child stdout text.
The parent managing the G14 subprocess must independently authenticate its
process session before passing an exit reason to the VoiceEngine owner loop.
"""
from __future__ import annotations

from dataclasses import dataclass

from satou.voice.gesture_mic_interrupt_g233f import validate_owner_interrupt


F12_REASONS = frozenset({"emergency_f12"})
CAMERA_FAILURE_REASONS = frozenset({
    "camera_unavailable", "camera_read_failed", "camera_frame_stalled",
    "camera_release_failed", "camera_worker_join_timeout",
})
CAMERA_STOP_REASONS = frozenset({
    "operator_stop", "user_stop", "window_closed", "session_limit",
    "frame_limit", "console_interrupt",
})
OTHER_FAILURE_REASONS = frozenset({
    "lease_revoked", "manual_pointer_takeover", "session_runtime_failed",
    "drag_release_failed", "preview_cleanup_failed",
    "desktop_input_busy_or_unavailable",
})


@dataclass(frozen=True)
class RuntimeExitInterrupt:
    session_id: str
    reason: str


def translate_trusted_runtime_exit(session_id, runtime_reason):
    """Return an owned cancellation request, or None for invalid inputs.

    A child return code alone is not proof of a matching microphone session.
    """
    if type(runtime_reason) is not str:
        return None
    if runtime_reason in F12_REASONS:
        reason = "f12"
    elif runtime_reason in CAMERA_FAILURE_REASONS:
        reason = "camera_disconnected"
    elif runtime_reason in CAMERA_STOP_REASONS:
        reason = "camera_stopped"
    elif runtime_reason in OTHER_FAILURE_REASONS:
        reason = "bridge_disconnected"
    else:
        return None
    parsed = validate_owner_interrupt({"session_id": session_id, "reason": reason})
    if parsed is None:
        return None
    return RuntimeExitInterrupt(parsed.session_id, parsed.reason)
