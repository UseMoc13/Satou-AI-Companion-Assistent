"""H36-C2: bounded, local Capri PC session lifecycle over the managed GUI pipe.

This is a state bridge, NOT an Agent Desktop tool, PC input permission,
an action executor or cloud model context. Child process holds a per-launch
nonce from its parent's private environment; nonce is never logged/exported.
Trusted UI confirms start/resume; Python validates state, generation, lease TTL
and Gesture collision before future execution paths may rely on this guard.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re
import time
import threading
from functools import wraps

_NONCE = re.compile(r"[a-f0-9]{64}\Z")
_ID = re.compile(r"[a-f0-9]{32}\Z")
_REQUEST = re.compile(r"pc-[a-f0-9]{32}\Z")
_ACTIONS = frozenset({"start", "pause", "resume", "stop", "heartbeat"})
TTL_SECONDS = 2.5
MAX_BYTES = 512
MAX_GENERATION = 2**53 - 1


def _unique(pairs):
    output = {}
    for key, value in pairs:
        if key in output:
            raise ValueError("duplicate_key")
        output[key] = value
    return output


def _owner_locked(fn):
    @wraps(fn)
    def inner(self, *args, **kwargs):
        with self._lock:
            return fn(self, *args, **kwargs)
    return inner


@dataclass(frozen=True)
class PcSessionEvent:
    action: str
    session_id: str
    generation: int
    request_id: str
    confirmed: bool
    sequence: int


def validate_pc_session_packet(line: str, *, expected_nonce: str | None) -> PcSessionEvent | None:
    """Strict schema + exact parent-generated nonce. Never echo input."""
    if (type(line) is not str or type(expected_nonce) is not str
            or not _NONCE.fullmatch(expected_nonce)):
        return None
    try:
        if len(line.encode("utf-8", "strict")) > MAX_BYTES:
            return None
        obj = json.loads(line, object_pairs_hook=_unique)
    except (ValueError, TypeError, UnicodeError):
        return None
    if (type(obj) is not dict or set(obj) !=
            {"version", "type", "request_id", "payload"} or
            type(obj["version"]) is not int or obj["version"] != 1 or
            obj["type"] != "pc.session" or
            type(obj["request_id"]) is not str or
            not _REQUEST.fullmatch(obj["request_id"])):
        return None
    p = obj["payload"]
    if (type(p) is not dict or set(p) !=
            {"action", "session_id", "generation", "sequence", "confirmed", "character", "nonce"}):
        return None
    action, session, generation, confirmed, sequence = (
        p["action"], p["session_id"], p["generation"], p["confirmed"],
        p["sequence"])
    if (type(action) is not str or action not in _ACTIONS
            or type(session) is not str or not _ID.fullmatch(session)
            or type(generation) is not int or not 1 <= generation <= MAX_GENERATION
            or type(sequence) is not int or not 1 <= sequence <= MAX_GENERATION
            or type(confirmed) is not bool
            or p["character"] != "capri" or
            type(p["nonce"]) is not str or
            p["nonce"] != expected_nonce
            or (action in {"start", "resume"}) != confirmed):
        return None
    return PcSessionEvent(action, session, generation, obj["request_id"], confirmed,
                          sequence)


class PcSessionOwner:
    """One-session fail-closed Python mirror, no PC input authority.

    All methods must run on the VoiceEngine owner event-loop thread.
    Replayed request IDs, duplicate/older generations, expired heartbeats,
    out-of-order transitions and concurrent managed Gesture are rejected.
    """

    def __init__(self):
        # C3B executes one approved focus in a worker while owner-loop STOP
        # and PAUSE must revoke the same lease without a torn snapshot.
        self._lock = threading.RLock()
        self._state = "off"
        self._session_id: str | None = None
        self._generation = 0
        self._last_heartbeat: float | None = None
        self._last_sequence = 0
        self._last_request_id: str | None = None

    @property
    @_owner_locked
    def state(self) -> str:
        return self._state

    @property
    @_owner_locked
    def generation(self) -> int:
        return self._generation

    @property
    @_owner_locked
    def session_id(self) -> str | None:
        """Identity only, not permission; callers must require fresh()."""
        return self._session_id

    @_owner_locked
    def revoke(self) -> None:
        """Disconnect/character switch/STOP invalidates the current session."""
        self._state = "off"
        self._session_id = None
        self._last_heartbeat = None

    @_owner_locked
    def fresh(self, *, now: float | None = None, connected: bool = True) -> bool:
        """Future PC executor must call this just before every operation."""
        if not connected or self._state != "read_only":
            if not connected:
                self.revoke()
            return False
        moment = time.monotonic() if now is None else now
        if (self._last_heartbeat is None or moment < self._last_heartbeat or
                moment - self._last_heartbeat > TTL_SECONDS):
            self.revoke()
            return False
        return True

    def lease(self, *, now: float | None = None, connected: bool = True) -> tuple[str, int] | None:
        """Atomic snapshot for a sole authorised worker; OFF on expiry."""
        with self._lock:
            if not self.fresh(now=now, connected=connected):
                return None
            if self._session_id is None:
                return None
            return self._session_id, self._generation

    @_owner_locked
    def accept(self, e: PcSessionEvent, *, now: float | None = None,
               gesture_running: bool = False) -> bool:
        if type(e) is not PcSessionEvent:
            return False
        moment = time.monotonic() if now is None else now
        # An expired session must not be re-armed with a late heartbeat/resume.
        if self._state == "read_only":
            self.fresh(now=moment)
        # Monotonic wire sequence makes replay detection constant-memory,
        # including for hours-long sessions with frequent heartbeats.
        if (e.sequence <= self._last_sequence or
                e.request_id == self._last_request_id):
            return False
        if e.action == "heartbeat":
            if (self._state != "read_only" or gesture_running or
                    e.session_id != self._session_id or
                    e.generation != self._generation):
                if gesture_running:
                    self.revoke()
                return False
            self._last_heartbeat = moment
        elif e.action == "start":
            if (self._state != "off" or gesture_running or not e.confirmed
                    or e.generation <= self._generation):
                return False
            self._session_id = e.session_id
            self._generation = e.generation
            self._state = "read_only"
            self._last_heartbeat = moment
        elif e.action == "pause":
            if (self._state != "read_only" or
                    e.session_id != self._session_id or
                    e.generation <= self._generation):
                return False
            self._generation = e.generation
            self._state = "paused"
            self._last_heartbeat = None
        elif e.action == "resume":
            if (self._state != "paused" or gesture_running or not e.confirmed
                    or e.session_id != self._session_id or
                    e.generation <= self._generation):
                return False
            self._generation = e.generation
            self._state = "read_only"
            self._last_heartbeat = moment
        elif e.action == "stop":
            if (self._state == "off" or e.session_id != self._session_id
                    or e.generation <= self._generation):
                return False
            self._generation = e.generation
            self.revoke()
        else:
            return False
        self._last_sequence = e.sequence
        self._last_request_id = e.request_id
        return True
