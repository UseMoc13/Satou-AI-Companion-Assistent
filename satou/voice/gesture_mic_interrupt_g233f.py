"""G23.3f: strictly scoped internal gesture microphone interruption policy.

Pure validation only. Camera/F12/GUI transports remain disconnected.
Only the VoiceEngine owner loop can perform a recorder cancellation.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

_SESSION = re.compile(r"[a-f0-9]{32}" + chr(92) + "Z")
REASONS = frozenset({
    "f12", "camera_stopped", "camera_disconnected",
    "bridge_disconnected", "consent_revoked", "settings_disabled",
})


@dataclass(frozen=True)
class OwnerInterrupt:
    session_id: str
    reason: str


def validate_owner_interrupt(args):
    """No extra keys, implicit coercions, audio, text or owner tokens."""
    if type(args) is not dict or set(args) != {"session_id", "reason"}:
        return None
    session_id = args["session_id"]
    reason = args["reason"]
    if (type(session_id) is not str or
            _SESSION.fullmatch(session_id) is None or
            type(reason) is not str or reason not in REASONS):
        return None
    return OwnerInterrupt(session_id, reason)
