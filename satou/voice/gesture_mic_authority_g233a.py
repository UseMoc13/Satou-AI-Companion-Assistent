"""G23.3a: side-effect-free owner event-loop ACK contract.

This is a *simulation* of VoiceEngine ownership, not a live mic integration.
Only the owner event loop may call accept_recording after observing recorder
state. Never treat a GUI/gesture supplied boolean as an ACK or a token.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
import secrets

from satou.voice.gesture_mic_owner_gate_g232 import OwnerLoopMicPreflight

_SESSION = re.compile(r"[a-f0-9]{32}\\Z")
_REQUEST = re.compile(r"gmic-[a-f0-9]{32}\\Z")


@dataclass(frozen=True)
class OwnerStartAck:
    session_id: str
    request_id: str
    owner_token: str


class SimulatedVoiceOwner:
    """Proof of lease lifecycle; DOES NOT open, stop or inspect a microphone.

    All functions must later be wired exclusively on the VoiceEngine owner
    loop; recorder state must be checked against actual recording internals.
    """

    def __init__(self):
        self.gate = OwnerLoopMicPreflight()
        self._phase = "idle"
        self._owner = None

    def prepare(self, *, session_id, request_id, now_ms,
                gesture_consented, mic_consented, exact_hold_only,
                pose_stable_ms, managed_capri, voice_ready,
                bridge_connected):
        if self._owner is not None or self._phase != "idle":
            return None
        return self.gate.start(
            session_id=session_id, request_id=request_id, now_ms=now_ms,
            gesture_consented=gesture_consented, mic_consented=mic_consented,
            exact_hold_only=exact_hold_only, pose_stable_ms=pose_stable_ms,
            managed_capri=managed_capri, voice_ready=voice_ready,
            voice_phase=self._phase, bridge_connected=bridge_connected)

    def accept_recording(self, *, session_id, request_id, now_ms,
                         recorder_is_recording):
        """Model an authoritative owner-loop event after recorder start.

        The bool here is a test fixture, not live evidence. Real integration
        MUST derive it directly from the recorder on VoiceEngine's owner loop.
        """
        if (type(recorder_is_recording) is not bool or
                recorder_is_recording is not True or
                self._phase != "idle" or self._owner is not None or
                type(session_id) is not str or
                _SESSION.fullmatch(session_id) is None or
                type(request_id) is not str or
                _REQUEST.fullmatch(request_id) is None):
            return None
        token = "gown-" + secrets.token_hex(16)
        success = self.gate.acknowledge_start(
            session_id=session_id, request_id=request_id,
            owner_token=token, now_ms=now_ms,
            voice_phase="recording", accepted=True,
            owner_loop_verified=True)
        if not success:
            return None
        self._phase = "recording"
        self._owner = OwnerStartAck(session_id, request_id, token)
        return self._owner

    def release(self, *, session_id, request_id, now_ms,
                pose_released, emergency_stop, bridge_connected):
        owner = self._owner
        if owner is None or self._phase != "recording":
            return None
        intent = self.gate.stop(
            session_id=session_id, owner_token=owner.owner_token,
            request_id=request_id, now_ms=now_ms,
            voice_phase=self._phase, pose_released=pose_released,
            emergency_stop=emergency_stop,
            bridge_connected=bridge_connected)
        if intent is not None:
            # Intent represents intended effect, never recorder completion.
            self._phase = "idle"
            self._owner = None
        return intent

    def abort(self, session_id):
        """Invalidate proof only; actual recorder cancellation is external."""
        if type(session_id) is str and _SESSION.fullmatch(session_id):
            self.gate.disconnect(session_id)
            if self._owner is not None and self._owner.session_id == session_id:
                self._owner = None
                self._phase = "idle"

    @property
    def active_owner(self):
        return self._owner
