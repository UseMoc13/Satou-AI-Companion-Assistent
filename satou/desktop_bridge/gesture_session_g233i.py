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
            type(obj["version"]) is not int or obj["version"] != 1 or
            obj["type"] != "gesture.session" or
            type(obj["request_id"]) is not str or
            _REQUEST.fullmatch(obj["request_id"]) is None):
        return None
    payload = obj["payload"]
    if (type(payload) is not dict or
            set(payload) != {"action", "session_id", "character"} or
            payload["character"] != "capri" or
            type(payload["action"]) is not str or
            payload["action"] not in ("start", "exit") or
            type(payload["session_id"]) is not str or
            _SESSION.fullmatch(payload["session_id"]) is None):
        return None
    return ManagedGestureLifecycle(
        payload["action"], payload["session_id"], obj["request_id"])


class ManagedGestureSessionGuard:
    """A single live managed-process session with bounded replay history."""

    def __init__(self):
        self.session_id = None
        self._used = set()

    def handle(self, event):
        if (not isinstance(event, ManagedGestureLifecycle) or
                type(event.request_id) is not str):
            return None
        if event.request_id in self._used or len(self._used) >= 128:
            return None
        self._used.add(event.request_id)
        if event.action == "start":
            if self.session_id is not None:
                return None
            self.session_id = event.session_id
            return "start"
        if event.action == "exit" and self.session_id == event.session_id:
            self.session_id = None
            return "exit"
        return None
