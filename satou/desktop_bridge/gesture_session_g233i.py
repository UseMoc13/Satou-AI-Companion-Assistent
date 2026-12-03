"""G23.3i strict managed Capri process lifecycle envelope.

The trusted local desktop parent supplies a session ID, not camera child
stdout. This envelope is NEVER a mic start/submit/consent command.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re

_SESSION = re.compile(r"[a-f0-9]{32}")
_REQUEST = re.compile(r"gmic-[a-f0-9]{32}")


@dataclass(frozen=True)
class ManagedGestureLifecycle:
    action: str
    session_id: str
    request_id: str
    mic_allowed: bool = False
    hold_pose: str = ""
    dictation_pose: str = ""
    dictation_review: bool = False


@dataclass(frozen=True)
class ManagedGestureMicSignal:
    action: str
    session_id: str
    request_id: str
    purpose: str = "assistant"


# Preserve legacy assistant-only poses, restrict dual mode to the
# exact single-finger subset until physical dual-mode acceptance.
from satou.control.gesture_mic_pose_edges_g233k import POSES as _HOLD_POSES

_DICTATION_POSES = frozenset({"pinky_only", "ring_only", "middle_only", "thumb_only"})


def _unique(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("duplicate_property")
        result[k] = v
    return result


def validate_managed_gesture_lifecycle(line):
    if type(line) is not str:
        return None
    try:
        if len(line.encode("utf-8")) > 512:
            return None
        obj = json.loads(line, object_pairs_hook=_unique)
    except (TypeError, ValueError, UnicodeError):
        return None
    if (type(obj) is not dict or
            set(obj) != {"version", "type", "request_id", "payload"} or
            type(obj["version"]) is not int or obj["version"] not in (1, 2) or
            obj["type"] != "gesture.session" or
            type(obj["request_id"]) is not str or
            _REQUEST.fullmatch(obj["request_id"]) is None):
        return None
    payload = obj["payload"]
    if (type(payload) is not dict or
            set(payload) not in (
                ({"action", "session_id", "character"},
                 {"action", "session_id", "character", "mic_allowed", "hold_pose"})
                if obj["version"] == 1 else
                ({"action", "session_id", "character", "mic_allowed", "hold_pose",
                  "dictation_pose", "dictation_review"},)) or
            payload["character"] != "capri" or
            type(payload["action"]) is not str or
            payload["action"] not in ("start", "exit") or
            type(payload["session_id"]) is not str or
            _SESSION.fullmatch(payload["session_id"]) is None):
        return None
    allowed = payload.get("mic_allowed", False)
    pose = payload.get("hold_pose", "")
    if (type(allowed) is not bool or type(pose) is not str or
            (allowed and (payload["action"] != "start" or
                          pose not in _HOLD_POSES)) or
            (not allowed and pose != "")):
        return None
    dictation = payload.get("dictation_pose", "")
    review = payload.get("dictation_review", False)
    if (type(dictation) is not str or type(review) is not bool or
            (dictation and (dictation not in _DICTATION_POSES or
                            dictation == pose or (allowed and pose not in _DICTATION_POSES)
                            or payload["action"] != "start")) or
            (review and not dictation)):
        return None
    return ManagedGestureLifecycle(
        payload["action"], payload["session_id"], obj["request_id"],
        allowed, pose, dictation, review)


def validate_managed_gesture_mic_signal(line):
    """Strict local UI signal; owner loop independently proves consent."""
    if type(line) is not str:
        return None
    try:
        if len(line.encode("utf-8")) > 512:
            return None
        obj = json.loads(line, object_pairs_hook=_unique)
    except (TypeError, ValueError, UnicodeError):
        return None
    if (type(obj) is not dict or
            set(obj) != {"version", "type", "request_id", "payload"} or
            type(obj["version"]) is not int or obj["version"] not in (1, 2) or
            obj["type"] != "gesture.mic.signal" or
            type(obj["request_id"]) is not str or
            _REQUEST.fullmatch(obj["request_id"]) is None):
        return None
    data = obj["payload"]
    if (type(data) is not dict or
            set(data) != ({"action", "session_id", "character"}
                          if obj["version"] == 1 else
                          {"action", "session_id", "character", "purpose"}) or
            data["character"] != "capri" or
            type(data["action"]) is not str or
            data["action"] not in ("hold", "release", "cancel") or
            type(data["session_id"]) is not str or
            _SESSION.fullmatch(data["session_id"]) is None):
        return None
    purpose = data.get("purpose", "assistant")
    if type(purpose) is not str or purpose not in ("assistant", "dictation"):
        return None
    return ManagedGestureMicSignal(
        data["action"], data["session_id"], obj["request_id"], purpose)


class ManagedGestureSessionGuard:
    """A single live managed-process session with bounded replay history."""

    def __init__(self):
        self.session_id = None
        self.mic_allowed = False
        self.hold_pose = ""
        self.dictation_pose = ""
        self.dictation_review = False
        self._used = set()

    def handle(self, event):
        if (not isinstance(event, ManagedGestureLifecycle) or
                type(event.request_id) is not str):
            return None
        if event.request_id in self._used or len(self._used) >= 128:
            return None
        # An invalid/wrong-session event has no lifecycle effect and must
        # not consume a request ID. Otherwise a stale exit could poison
        # the matching authoritative exit that arrives later.
        if event.action == "start":
            if self.session_id is not None:
                return None
            self._used.add(event.request_id)
            self.session_id = event.session_id
            self.mic_allowed = event.mic_allowed
            self.hold_pose = event.hold_pose
            self.dictation_pose = event.dictation_pose
            self.dictation_review = event.dictation_review
            return "start"
        if event.action == "exit" and self.session_id == event.session_id:
            self._used.add(event.request_id)
            self.session_id = None
            self.mic_allowed = False
            self.hold_pose = ""
            self.dictation_pose = ""
            self.dictation_review = False
            return "exit"
        return None
