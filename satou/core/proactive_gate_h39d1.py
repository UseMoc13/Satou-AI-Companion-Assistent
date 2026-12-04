"""H39-D1: opt-in local-only *shadow* gate for optional Capri initiative.

This pure module never starts a timer, sends a message, uses a model,
reads the desktop, writes to SQLite, or interacts with the operating system.
An eligible candidate is NOT authorization to interrupt or perform tools.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta
import re

_MIN_IDLE_SECONDS = 600
_MIN_INTERVAL = timedelta(hours=8)
_MAX_CANDIDATES_PER_DAY = 1
_QUIET_PATTERN = re.compile(
    r"\A([01][0-9]|2[0-3]):([0-5][0-9])-([01][0-9]|2[0-3]):([0-5][0-9])\Z"
)


@dataclass(frozen=True)
class ProactiveSnapshot:
    # Inputs come only from a future owner-authoritative lifecycle.
    # This module never fetches them by itself.
    opted_in: bool = False
    character: str = ""
    mode: str = ""
    route: str = ""
    session_ready: bool = False
    voice_phase: str = ""
    user_idle_seconds: int = 0
    fullscreen: bool = True
    modal_open: bool = True
    approval_pending: bool = True
    gesture_active: bool = True
    quiet_hours: str = "22:00-07:00"
    now_local: datetime | None = None
    last_candidate_at: datetime | None = None
    candidates_today: int = 0


@dataclass(frozen=True)
class ProactiveDecision:
    eligible: bool
    reason: str
    candidate_only: bool = True


def _in_quiet_hours(value: str, now: time) -> bool | None:
    """None means invalid configuration, which always fails closed.

    Equal endpoints disable quiet hours, as in UI-R5.
    """
    if type(value) is not str:
        return None
    match = _QUIET_PATTERN.fullmatch(value)
    if match is None:
        return None
    start = time(int(match[1]), int(match[2]))
    end = time(int(match[3]), int(match[4]))
    if start == end:
        return False
    current = now.replace(tzinfo=None)
    if start < end:
        return start <= current < end
    return current >= start or current < end


def evaluate_proactive_candidate(snapshot: ProactiveSnapshot) -> ProactiveDecision:
    """Return only a fixed reason code; never execute or produce user text."""
    def reject(reason: str) -> ProactiveDecision:
        return ProactiveDecision(False, reason)

    if type(snapshot) is not ProactiveSnapshot:
        return reject("invalid_snapshot")
    if snapshot.opted_in is not True:
        return reject("disabled")
    if snapshot.character != "capri" or snapshot.mode != "companion":
        return reject("wrong_character_or_mode")
    if snapshot.route != "local":
        return reject("nonlocal_route")
    if snapshot.session_ready is not True or snapshot.voice_phase != "idle":
        return reject("session_busy")
    if (snapshot.fullscreen is not False or snapshot.modal_open is not False
            or snapshot.approval_pending is not False
            or snapshot.gesture_active is not False):
        return reject("interruption_guard")
    if (type(snapshot.user_idle_seconds) is not int
            or snapshot.user_idle_seconds < _MIN_IDLE_SECONDS):
        return reject("not_idle_long_enough")
    if (type(snapshot.candidates_today) is not int
            or not (0 <= snapshot.candidates_today < _MAX_CANDIDATES_PER_DAY)):
        return reject("daily_limit")
    now = snapshot.now_local
    if (type(now) is not datetime or now.tzinfo is None
            or now.utcoffset() is None):
        return reject("invalid_local_time")
    quiet = _in_quiet_hours(snapshot.quiet_hours, now.timetz())
    if quiet is None:
        return reject("invalid_quiet_hours")
    if quiet:
        return reject("quiet_hours")
    if snapshot.last_candidate_at is not None:
        previous = snapshot.last_candidate_at
        if (type(previous) is not datetime or previous.tzinfo is None
                or previous.utcoffset() is None):
            return reject("invalid_previous_time")
        if now - previous < _MIN_INTERVAL:
            return reject("cooldown")
    return ProactiveDecision(True, "candidate_shadow_only")
