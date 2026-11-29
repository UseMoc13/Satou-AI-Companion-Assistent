"""H36-C3A: one-shot Capri PC action proposal/permission gateway.

A *library-only* gate, intentionally not registered with SafeToolRegistry,
VoiceEngine, Groq, Chat or a Windows GUI control. It permits exactly one
future action: focus one preflight-verified Notepad window. No file, app
launch, arbitrary CLI, typing, clicking or background work.

A saved setting, model text, a PC lifecycle ACK or open_palm is NEVER an
action approval. A separate human decision binds an immutable proposal to a
fresh Python-owned PC session and an exact preflight window identity.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import secrets
import threading
import time
from collections.abc import Callable

from satou.control.agent_desktop_window_focus_h36c import (
    Outcome as FocusOutcome, preview_notepad, focus_notepad_once,
)
from satou.desktop_bridge.pc_session_h36c2 import PcSessionOwner

_ACTION = "focus_notepad"
_MAX_AGE_SECONDS = 30.0
_DESCRIPTION = "Fokuskan satu jendela Notepad yang sudah terbuka (tanpa mengetik atau klik)."


@dataclass(frozen=True)
class PcActionResult:
    ok: bool
    reason: str

    def public(self) -> dict[str, bool | str]:
        """No HWND, PID, document title, preview token or CLI output."""
        return {"ok": self.ok, "reason": self.reason}


@dataclass(frozen=True)
class PcActionProposal:
    action: str
    description: str
    token: str = field(repr=False)
    _target: FocusOutcome = field(repr=False, compare=False)
    _session_key: tuple[str, int] = field(repr=False, compare=False)
    _issued_at: float = field(repr=False, compare=False)

    def public(self) -> dict[str, str]:
        return {"action": self.action, "description": self.description}


class PcActionGateway:
    """Immutable once-only action proposal; exactly one owner UI decision.

    Call only from a trusted Python owner context. This is deliberately NOT
    a model-callable tool. C3B must add a managed, correlated UI preview and
    interruptible execution before activating real focus through chat.
    """

    def __init__(
        self,
        session: PcSessionOwner,
        *,
        connected: Callable[[], bool],
        gesture_running: Callable[[], bool],
        owner_idle: Callable[[], bool],
        preview: Callable[[], FocusOutcome] = preview_notepad,
        focus: Callable[..., FocusOutcome] = focus_notepad_once,
        clock: Callable[[], float] = time.monotonic,
    ):
        if type(session) is not PcSessionOwner:
            raise TypeError("trusted PcSessionOwner required")
        self._session = session
        self._connected = connected
        self._gesture_running = gesture_running
        self._owner_idle = owner_idle
        self._preview = preview
        self._focus = focus
        self._clock = clock
        self._lock = threading.Lock()
        self._proposal: PcActionProposal | None = None
        self._state = "new"

    @property
    def state(self) -> str:
        return self._state

    def _lease(self) -> tuple[str, int] | None:
        try:
            if not (self._connected() is True and
                    self._gesture_running() is False and
                    self._owner_idle() is True):
                return None
            if not self._session.fresh(now=self._clock(), connected=True):
                return None
            sid = self._session.session_id
            if sid is None:
                return None
            return sid, self._session.generation
        except (OSError, RuntimeError, ValueError, TypeError):
            return None

    def prepare(self, *, action: str, arguments: dict) -> tuple[PcActionProposal | None, PcActionResult]:
        """Preflight is read-only, exact action allowlist and empty schema."""
        if type(action) is not str or action != _ACTION or type(arguments) is not dict or arguments != {}:
            return None, PcActionResult(False, "invalid_action")
        with self._lock:
            if self._state != "new":
                return None, PcActionResult(False, "request_already_used")
            lease = self._lease()
            if lease is None:
                self._state = "closed"
                return None, PcActionResult(False, "pc_session_unavailable")
            try:
                observation = self._preview()
            except (OSError, ValueError, RuntimeError, TypeError):
                self._state = "closed"
                return None, PcActionResult(False, "preflight_failed")
            if (type(observation) is not FocusOutcome or
                    not observation.ok or observation.target is None):
                self._state = "closed"
                reason = (observation.reason if type(observation) is FocusOutcome and
                          observation.reason in {"notepad_missing", "ambiguous_notepad",
                                                 "unsupported_platform", "not_installed",
                                                 "desktop_input_busy"} else "preflight_failed")
                return None, PcActionResult(False, reason)
            # A changing process/window or expired PC lease revokes this preview.
            if self._lease() != lease:
                self._state = "closed"
                return None, PcActionResult(False, "session_changed")
            proposal = PcActionProposal(
                _ACTION, _DESCRIPTION, secrets.token_hex(16),
                observation, lease, self._clock())
            self._proposal = proposal
            self._state = "pending"
            return proposal, PcActionResult(True, "preview_ready")

    def decide(self, proposal: PcActionProposal, *, token: str, accepted: bool) -> PcActionResult:
        """A single explicit trusted UI decision. All denials burn the grant."""
        with self._lock:
            if self._state != "pending":
                return PcActionResult(False, "not_pending")
            valid = (proposal is self._proposal and
                     type(token) is str and token == proposal.token and
                     accepted is True and
                     self._clock() - proposal._issued_at <= _MAX_AGE_SECONDS and
                     self._clock() >= proposal._issued_at and
                     self._lease() == proposal._session_key)
            self._state = "approved" if valid else "closed"
            return PcActionResult(valid, "approved" if valid else "denied")

    def execute(self, proposal: PcActionProposal) -> PcActionResult:
        """Consume before action; every attempt either executes once or ends.

        This synchronous gateway is NOT yet exposed on the GUI event loop:
        the later C3B worker must support STOP during an in-flight call.
        """
        with self._lock:
            if self._state != "approved" or proposal is not self._proposal:
                return PcActionResult(False, "not_approved")
            self._state = "closed"  # no retry, including unknown delivery
            if (self._clock() < proposal._issued_at or
                    self._clock() - proposal._issued_at > _MAX_AGE_SECONDS or
                    self._lease() != proposal._session_key):
                return PcActionResult(False, "session_revoked")
        try:
            result = self._focus(proposal._target, confirmed=True)
        except (OSError, ValueError, RuntimeError, TypeError):
            return PcActionResult(False, "operation_failed")
        if type(result) is not FocusOutcome:
            return PcActionResult(False, "operation_failed")
        # STOP may have occurred while a foreground-focus command was
        # already delivered. Never report success if the session was revoked.
        if self._lease() != proposal._session_key:
            return PcActionResult(False, "session_revoked_during_action")
        if not result.ok:
            allowed = {"notepad_missing", "ambiguous_notepad", "stale_target",
                       "desktop_input_busy", "verification_failed",
                       "delivery_unknown", "command_failed", "timeout",
                       "unsupported_protocol"}
            return PcActionResult(False, result.reason if result.reason in allowed
                                  else "operation_failed")
        return PcActionResult(True, "focus_verified")

    def cancel(self) -> None:
        """Close local approval; cannot undo a delivered OS focus."""
        with self._lock:
            self._state = "closed"
            self._proposal = None
