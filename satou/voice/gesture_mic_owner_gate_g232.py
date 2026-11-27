"""G23.2 owner-loop preflight, intentionally disconnected from live mic dispatch.

Transforms verified G23.1 ledger decisions into bounded owner-scoped IPC
requests. This module never opens/stops a recorder and is not registered with
VisualVoiceFeed or VoiceEngine. A later live integration needs an authoritative
owner-loop ACK, independent mic opt-in and Windows owner testing.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

from satou.voice.gesture_mic_protocol_g231 import (
    GestureMicOwnerLedger, validate_gesture_mic_request,
)


@dataclass(frozen=True)
class MicIntent:
    action: str
    packet: str


class OwnerLoopMicPreflight:
    """Single-session synthetic bridge; no callbacks or OS-side effects."""

    def __init__(self):
        self.ledger = GestureMicOwnerLedger()

    @staticmethod
    def _packet(action, session_id, request_id, owner_token=""):
        raw = json.dumps({
            "version": 1, "type": "gesture.mic.request",
            "request_id": request_id,
            "payload": {
                "action": action, "session_id": session_id,
                "owner_token": owner_token, "character": "capri",
            },
        }, separators=(",", ":"))
        parsed = validate_gesture_mic_request(raw)
        if parsed is None or parsed.action != action:
            return None
        return MicIntent(action, raw)

    def start(self, *, session_id, request_id, now_ms,
              gesture_consented, mic_consented, exact_hold_only,
              pose_stable_ms, managed_capri, voice_ready,
              voice_phase, bridge_connected):
        self.ledger.expire(now_ms)
        if not self.ledger.prepare(
                session_id, request_id, now_ms,
                gesture_consented=gesture_consented,
                mic_consented=mic_consented,
                exact_hold_only=exact_hold_only,
                pose_stable_ms=pose_stable_ms,
                managed_capri=managed_capri, voice_ready=voice_ready,
                voice_phase=voice_phase, bridge_connected=bridge_connected):
            return None
        intent = self._packet("start", session_id, request_id)
        if intent is None:
            self.ledger.revoke_session(session_id)
        return intent

    def acknowledge_start(self, *, session_id, request_id, owner_token,
                          now_ms, voice_phase, accepted,
                          owner_loop_verified):
        # Never treat an untrusted GUI/gesture ACK as VoiceEngine authority.
        if type(owner_loop_verified) is not bool or not owner_loop_verified:
            return False
        return self.ledger.accept_started(
            session_id, request_id, owner_token, now_ms,
            voice_phase=voice_phase, accepted=accepted)

    def stop(self, *, session_id, owner_token, request_id, now_ms,
             voice_phase, pose_released, emergency_stop, bridge_connected):
        action = self.ledger.release(
            session_id, owner_token, request_id, now_ms,
            voice_phase=voice_phase, pose_released=pose_released,
            emergency_stop=emergency_stop,
            bridge_connected=bridge_connected)
        if action == "none":
            return None
        kind = "submit" if action == "submit_owner_only" else "cancel"
        # An intent is not a confirmation of recorder stop or audio delivery.
        return self._packet(kind, session_id, request_id, owner_token)

    def disconnect(self, session_id):
        self.ledger.revoke_session(session_id)
