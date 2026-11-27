"""G23.3b isolated recorder-bound preflight. NOT registered with live VoiceEngine.

Only the actual recorder owner loop may supply these synchronous callbacks.
It stays disabled until two independent explicit permissions are provided.
"""
from __future__ import annotations

from dataclasses import dataclass
import secrets

from satou.voice.gesture_mic_owner_gate_g232 import OwnerLoopMicPreflight


@dataclass(frozen=True)
class RecorderAck:
    session_id: str
    request_id: str
    owner_token: str


class RecorderBoundMicAdapter:
    def __init__(self, *, phase, stream_active, start_recording, stop_recording):
        self._phase = phase
        self._stream_active = stream_active
        self._start = start_recording
        self._stop = stop_recording
        self._ledger = OwnerLoopMicPreflight()
        self._enabled = False
        self._blocked = False
        self.owner = None

    def enable(self, gesture_consented, mic_consented):
        if (type(gesture_consented) is not bool or
                type(mic_consented) is not bool or
                self._blocked or self.owner is not None):
            return False
        self._enabled = gesture_consented and mic_consented
        return self._enabled

    def disable(self):
        # Does not stop any microphone; owner cleanup is a separate step.
        self._enabled = False

    def begin(self, *, session_id, request_id, now_ms,
              pose_stable_ms, exact_hold_only, managed_capri,
              voice_ready, bridge_connected):
        if (not self._enabled or self._blocked or
                self.owner is not None or self._phase() != "idle" or
                self._stream_active()):
            return None
        intent = self._ledger.start(
            session_id=session_id, request_id=request_id, now_ms=now_ms,
            gesture_consented=True, mic_consented=True,
            exact_hold_only=exact_hold_only, pose_stable_ms=pose_stable_ms,
            managed_capri=managed_capri, voice_ready=voice_ready,
            voice_phase="idle", bridge_connected=bridge_connected)
        if intent is None:
            return None
        try:
            self._start()
            if self._phase() != "recording" or not self._stream_active():
                raise RuntimeError("recorder_not_recording")
        except Exception:
            self._blocked = True
            self._enabled = False
            self._ledger.disconnect(session_id)
            return None
        token = "gown-" + secrets.token_hex(16)
        if not self._ledger.acknowledge_start(
                session_id=session_id, request_id=request_id,
                owner_token=token, now_ms=now_ms,
                voice_phase="recording", accepted=True,
                owner_loop_verified=True):
            self._blocked = True
            self._enabled = False
            return None
        self.owner = RecorderAck(session_id, request_id, token)
        return self.owner

    def finish(self, *, session_id, request_id, now_ms,
               pose_released, emergency_stop, bridge_connected):
        owner = self.owner
        if (owner is None or self._blocked or
                self._phase() != "recording" or not self._stream_active()):
            return None
        intent = self._ledger.stop(
            session_id=session_id, owner_token=owner.owner_token,
            request_id=request_id, now_ms=now_ms,
            voice_phase="recording", pose_released=pose_released,
            emergency_stop=emergency_stop,
            bridge_connected=bridge_connected)
        if intent is None:
            return None
        try:
            self._stop(intent.action == "cancel")
        except Exception:
            self._blocked = True
            self._enabled = False
            return None
        if self._stream_active() or self._phase() == "recording":
            self._blocked = True
            self._enabled = False
            return None
        self.owner = None
        return intent.action

    def cancel_owned(self, *, session_id: str) -> bool:
        """Owner-loop emergency cleanup: cancel only the owned recorder.

        F9/ESC/quit/timeouts must never submit gesture-owned audio by using
        a generic recorder toggle. A failed/uncertain close retains owner
        and latches a hard block for investigation.
        """
        owner = self.owner
        if owner is None or type(session_id) is not str or session_id != owner.session_id:
            return False
        self._enabled = False
        try:
            if self._phase() == "recording" and self._stream_active():
                self._stop(True)
            if self._stream_active() or self._phase() == "recording":
                raise RuntimeError("owned_recorder_not_closed")
        except Exception:
            self._blocked = True
            return False
        self._ledger.disconnect(session_id)
        self.owner = None
        return True

    @property
    def blocked(self):
        return self._blocked
