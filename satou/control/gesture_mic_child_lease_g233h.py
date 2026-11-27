"""G23.3h trusted parent-side subprocess lease; never trust child stdout.

Pure lifecycle tracking only. The trusted parent must provide its process
object and a locally generated 32-hex session ID. This module does not spawn
or signal processes and never accesses audio, camera, GUI, or the OS.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
import secrets

from satou.control.gesture_mic_runtime_exit_g233g import (
    translate_trusted_runtime_exit,
)

_SESSION = re.compile(r"[a-f0-9]{32}")


@dataclass(frozen=True)
class ChildExitEvent:
    session_id: str
    reason: str


class TrustedGestureChildLease:
    """Single child lease with at-most-once owner-loop exit notification.

    Caller must verify process termination itself and enqueue the returned
    event on VoiceEngine's owning thread, NOT directly call recorder methods.
    """

    def __init__(self):
        self._session = None
        self._process = None
        self._terminated = False
        self._generation = 0

    @property
    def session_id(self):
        return self._session

    @property
    def generation(self):
        return self._generation

    def bind(self, process, *, session_id=None):
        if self._process is not None or process is None:
            return None
        if session_id is None:
            session_id = secrets.token_hex(16)
        if (type(session_id) is not str or
                _SESSION.fullmatch(session_id) is None):
            return None
        self._generation += 1
        self._process = process
        self._session = session_id
        self._terminated = False
        return session_id

    def complete(self, process, *, confirmed_terminated, runtime_reason=None):
        """Return a scoped cancellation once for the exact bound child.

        The exit reason can be a trusted G14 result ONLY if observed by the
        parent through an authenticated in-process result. Raw stdout text
        cannot be passed as the evidence of a reason. Without that proof,
        use bridge_disconnected, conservatively cancelling owned audio.
        """
        if (process is None or process is not self._process or
                type(confirmed_terminated) is not bool or
                confirmed_terminated is not True or self._terminated):
            return None
        self._terminated = True
        event = None
        if runtime_reason is not None:
            event = translate_trusted_runtime_exit(self._session, runtime_reason)
        # Fall back to parent-observed child termination; never trust exit code
        # or stdout to claim that the mic belongs to this child.
        self._process = None
        session_id, self._session = self._session, None
        if event is None:
            return ChildExitEvent(session_id, "bridge_disconnected")
        return ChildExitEvent(session_id, event.reason)

    def abandon(self, process):
        """Mark a child as lost only for its exact in-memory process handle."""
        return self.complete(
            process, confirmed_terminated=True,
            runtime_reason=None)
