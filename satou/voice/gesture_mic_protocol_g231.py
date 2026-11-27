"""G23.1 proposed local gesture-to-single-recorder Mic contract.

**NOT registered with VisualVoiceFeed or VoiceEngine's live dispatch.**
No audio, camera, Windows input, network or subprocess APIs are imported.
The existing gui voice.control toggle stays entirely separate.

All state transitions represent *intent*, never a command to open/stop a
microphone. G23.2 must independently verify owner acknowledgements inside
the authoritative VoiceEngine loop and receive explicit Mic consent.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re

_SESSION = re.compile(r"[a-f0-9]{32}\Z")
_REQUEST = re.compile(r"gmic-[a-f0-9]{32}\Z")
_OWNER = re.compile(r"gown-[a-f0-9]{32}\Z")
MAX_WIRE_BYTES = 512
MAX_PENDING_ACK_MS = 2000
MIN_SUBMIT_MS = 500
MAX_GESTURE_CAPTURE_MS = 20000
MAX_REQUEST_IDS_PER_SESSION = 128  # bounded replay registry; fail closed when full


def _distinct_pairs(pairs):
    obj = {}
    for name, value in pairs:
        if name in obj:
            raise ValueError("duplicate_json_property")
        obj[name] = value
    return obj


def _valid(pattern, value) -> bool:
    return type(value) is str and pattern.fullmatch(value) is not None


@dataclass(frozen=True)
class GestureMicRequest:
    action: str
    session_id: str
    request_id: str
    owner_token: str


def validate_gesture_mic_request(line: str) -> GestureMicRequest | None:
    """Exact bounded proposed IPC grammar; *never* dispatch this packet.

    Start carries an empty owner. Submit/cancel require an explicit
    VoiceEngine-issued owner token; phase, text, content and keys are absent.
    """
    if type(line) is not str:
        return None
    try:
        if len(line.encode("utf-8")) > MAX_WIRE_BYTES:
            return None
        body = json.loads(line, object_pairs_hook=_distinct_pairs)
    except (ValueError, TypeError, UnicodeError):
        return None
    if (type(body) is not dict or
            set(body) != {"version", "type", "request_id", "payload"} or
            type(body["version"]) is not int or body["version"] != 1 or
            body["type"] != "gesture.mic.request" or
            not _valid(_REQUEST, body["request_id"])):
        return None
    data = body["payload"]
    if (type(data) is not dict or
            set(data) != {"action", "session_id", "owner_token", "character"} or
            data["character"] != "capri" or
            not _valid(_SESSION, data["session_id"]) or
            type(data["action"]) is not str or
            data["action"] not in ("start", "submit", "cancel") or
            type(data["owner_token"]) is not str):
        return None
    if data["action"] == "start":
        if data["owner_token"] != "":
            return None
    elif not _valid(_OWNER, data["owner_token"]):
        return None
    return GestureMicRequest(data["action"], data["session_id"],
                             body["request_id"], data["owner_token"])


@dataclass(frozen=True)
class GestureMicLease:
    session_id: str
    request_id: str
    owner_token: str
    started_ms: int


class GestureMicOwnerLedger:
    """Offline ownership proof for a *future* single-recorder adapter.

    No method calls VoiceEngine, F9, sounddevice or sends any IPC. A genuine
    live adapter must separately prove both human consents, active lease,
    voice.ready, idempotent VoiceEngine ACK, and owner token authenticity.
    """

    def __init__(self) -> None:
        self.pending: tuple[str, str, int] | None = None
        self.active: GestureMicLease | None = None
        self._consumed: set[str] = set()

    def prepare(self, session_id: str, request_id: str, now_ms: int, *,
                gesture_consented: bool, mic_consented: bool,
                exact_hold_only: bool, pose_stable_ms: int,
                managed_capri: bool, voice_ready: bool,
                voice_phase: str, bridge_connected: bool) -> bool:
        if (not _valid(_SESSION, session_id) or
                not _valid(_REQUEST, request_id) or
                type(now_ms) is not int or now_ms < 0 or
                type(pose_stable_ms) is not int or
                pose_stable_ms < 300 or pose_stable_ms > 15000 or
                not all(type(x) is bool for x in (
                    gesture_consented, mic_consented, exact_hold_only,
                    managed_capri, voice_ready, bridge_connected)) or
                not all((gesture_consented, mic_consented, exact_hold_only,
                         managed_capri, voice_ready, bridge_connected)) or
                voice_phase != "idle" or
                self.pending is not None or self.active is not None or
                request_id in self._consumed or
                len(self._consumed) >= MAX_REQUEST_IDS_PER_SESSION):
            return False
        self._consumed.add(request_id)
        self.pending = (session_id, request_id, now_ms)
        return True

    def accept_started(self, session_id: str, request_id: str,
                       owner_token: str, now_ms: int, *,
                       voice_phase: str, accepted: bool) -> bool:
        pending = self.pending
        if (pending is None or not _valid(_SESSION, session_id) or
                not _valid(_REQUEST, request_id) or
                not _valid(_OWNER, owner_token) or
                type(now_ms) is not int or type(accepted) is not bool or
                now_ms < pending[2] or
                now_ms - pending[2] > MAX_PENDING_ACK_MS or
                (session_id, request_id) != pending[:2] or
                accepted is not True or voice_phase != "recording" or
                self.active is not None):
            return False
        self.active = GestureMicLease(session_id, request_id,
                                      owner_token, now_ms)
        self.pending = None
        return True

    def release(self, session_id: str, owner_token: str,
                request_id: str, now_ms: int, *,
                voice_phase: str, pose_released: bool,
                emergency_stop: bool, bridge_connected: bool) -> str:
        """Returns 'submit_owner_only', 'cancel_owner_only', or 'none'.

        Both action types are *owner-only intents*. They must never be
        translated to generic 'voice.control' toggle.
        """
        active = self.active
        if (active is None or not _valid(_SESSION, session_id) or
                not _valid(_OWNER, owner_token) or
                not _valid(_REQUEST, request_id) or
                type(now_ms) is not int or
                not all(type(x) is bool for x in (
                    pose_released, emergency_stop, bridge_connected)) or
                not bridge_connected or voice_phase != "recording" or
                session_id != active.session_id or
                owner_token != active.owner_token or
                request_id == active.request_id or
                request_id in self._consumed or
                now_ms < active.started_ms or
                not (pose_released or emergency_stop)):
            return "none"
        self._consumed.add(request_id)
        self.active = None
        elapsed = now_ms - active.started_ms
        if (emergency_stop or elapsed < MIN_SUBMIT_MS or
                elapsed >= MAX_GESTURE_CAPTURE_MS):
            return "cancel_owner_only"
        return "submit_owner_only"

    def expire(self, now_ms: int) -> None:
        """Invalidate stale pending ACK; never auto-activate voice."""
        if (type(now_ms) is int and self.pending is not None and
                now_ms >= self.pending[2] and
                now_ms - self.pending[2] > MAX_PENDING_ACK_MS):
            self.pending = None

    def revoke_session(self, session_id: str) -> None:
        """Drop local proof on STOP/disconnect; does NOT toggle microphone.

        A future VoiceEngine must independently cancel its own matching
        recorder as part of authorized emergency cleanup, not here.
        """
        if _valid(_SESSION, session_id):
            if self.pending is not None and self.pending[0] == session_id:
                self.pending = None
            if self.active is not None and self.active.session_id == session_id:
                self.active = None
