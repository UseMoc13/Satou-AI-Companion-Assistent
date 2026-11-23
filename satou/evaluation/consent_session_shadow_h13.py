"""S13-D2D3H13: evaluation-only per-session, single-use consent state machine.

An injected terminal callback is NOT authenticated by this prototype.
This module has no method to execute a real PC tool. A successful
'consistent_once' report is NEVER authorization or a reusable token.
No model, file reads, OS operations, or production handler changes.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
import secrets
import threading
import time
from typing import Callable

from satou.evaluation.typed_action_contract_h11 import (
    ActionReview, ToolProposalRecord, assess_action_request,
)
from satou.tools.registry import SafeToolRegistry, ToolValidationError


_ALLOWED = frozenset({"system_status", "workspace_files"})


@dataclass(frozen=True)
class ApprovalView:
    """Immutable fictional prompt shown ONLY by an injected test callback."""
    session: str
    request: str
    tool: str
    arguments: tuple[tuple[str, str], ...]
    expiry_seconds: float


@dataclass(frozen=True)
class ConsumeReview:
    """Never carries a permission to invoke a tool."""
    consistent_once: bool
    state: str
    authorization: str = "not_granted"
    execution: str = "not_performed"


@dataclass
class _Entry:
    session: str
    request: str
    proposal: ToolProposalRecord
    issued_at: float
    state: str = "pending"


class ConsentSessionShadow:
    """Thread-safe *fictional* protocol; NOT a security principal.

    The injected callback is only a model of a future trusted terminal/UI
    input function. A caller able to inject callbacks can lie, so no
    result here can be passed to production tool execution.
    """

    def __init__(
        self,
        *,
        workspace: Path,
        read_terminal: Callable[[ApprovalView], str],
        clock: Callable[[], float] = time.monotonic,
        ttl_seconds: float = 60.0,
    ) -> None:
        if (not callable(read_terminal) or not callable(clock)
                or type(ttl_seconds) not in (int, float)
                or not math.isfinite(ttl_seconds)
                or not 1 <= ttl_seconds <= 3600):
            raise ValueError("Invalid evaluation consent adapter configuration")
        self._registry = SafeToolRegistry(Path(workspace))
        self._read_terminal = read_terminal
        self._clock = clock
        self._ttl = float(ttl_seconds)
        self._lock = threading.RLock()
        self._entries: dict[str, _Entry] = {}

    def _now(self) -> float:
        value = self._clock()
        if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
            raise ValueError("Invalid monotonic clock reading")
        return float(value)

    def _expire(self, entry: _Entry, now: float) -> None:
        if entry.state in ("pending", "approved"):
            if now < entry.issued_at or now - entry.issued_at >= self._ttl:
                entry.state = "expired"

    def propose(self, *, session: str, request: str, review: ActionReview) -> str:
        """Create a non-authenticating ticket for an existing H11 proposal."""
        if (type(session) is not str or not 1 <= len(session) <= 100
                or type(request) is not str or not 4 <= len(request) <= 2000
                or type(review) is not ActionReview
                or review.next_step != "await_external_typed_approval"
                or review.intent.route != "local_read"
                or review.proposal is None
                or review.authorization != "not_granted"
                or review.execution != "not_performed"):
            raise ValueError("No valid local-read review for evaluation")
        # Re-evaluate the *same* text: another message or a quote cannot
        # borrow a previously reviewed proposal.
        baseline = assess_action_request(request, workspace=self._registry.workspace)
        if baseline.proposal is not None:
            if baseline.proposal != review.proposal:
                raise ValueError("Proposal differs from deterministic request")
        elif (baseline.next_step != "await_validated_planner"
              or review.proposal.source != "validated_planner"):
            raise ValueError("Proposal lacks supported request provenance")
        if review.proposal.tool not in _ALLOWED:
            raise ToolValidationError("Unsupported or path-specific proposal")
        args = dict(review.proposal.arguments)
        self._registry.validate(review.proposal.tool, args)
        now = self._now()
        with self._lock:
            # Ticket is a *lookup handle*, not consent or an authorization
            # capability. Only the in-memory state machine can consume it.
            ticket = secrets.token_hex(16)
            while ticket in self._entries:
                ticket = secrets.token_hex(16)
            self._entries[ticket] = _Entry(session, request, review.proposal, now)
        return ticket

    def state(self, ticket: str, *, session: str) -> str:
        with self._lock:
            entry = self._entries.get(ticket)
            if entry is None or entry.session != session:
                return "not_found"
            self._expire(entry, self._now())
            return entry.state

    def cancel(self, ticket: str, *, session: str) -> bool:
        with self._lock:
            entry = self._entries.get(ticket)
            if entry is None or entry.session != session:
                return False
            self._expire(entry, self._now())
            if entry.state not in ("pending", "approved"):
                return False
            entry.state = "cancelled"
            return True

    def cancel_session(self, session: str) -> int:
        """Simulated session close; prevents a waiting prompt from approving."""
        cancelled = 0
        with self._lock:
            now = self._now()
            for entry in self._entries.values():
                if entry.session == session:
                    self._expire(entry, now)
                    if entry.state in ("pending", "approved"):
                        entry.state = "cancelled"
                        cancelled += 1
        return cancelled

    def request_terminal_decision(self, ticket: str, *, session: str) -> str:
        """Ask injected input callback once; recheck after it returns.

        Cannot be driven by a text event claiming source='terminal'.
        This callback is NOT authenticated by the module; it must never
        be repurposed as a production confirmation mechanism.
        """
        with self._lock:
            entry = self._entries.get(ticket)
            if entry is None or entry.session != session:
                return "not_found"
            self._expire(entry, self._now())
            if entry.state != "pending":
                return entry.state
            view = ApprovalView(
                entry.session, entry.request, entry.proposal.tool,
                entry.proposal.arguments, self._ttl,
            )
        try:
            answer = self._read_terminal(view)
        except (EOFError, OSError, KeyboardInterrupt):
            answer = None
        with self._lock:
            if self._entries.get(ticket) is not entry:
                return "not_found"
            self._expire(entry, self._now())
            if entry.state != "pending":
                return entry.state
            entry.state = "approved" if answer == "YA" else "denied"
            return entry.state

    def consume_once(
        self, ticket: str, *, session: str, request: str,
        proposal: ToolProposalRecord,
    ) -> ConsumeReview:
        """Atomically consume one fictional approval; no PC tool runs."""
        with self._lock:
            entry = self._entries.get(ticket)
            if entry is None or entry.session != session:
                return ConsumeReview(False, "not_found")
            self._expire(entry, self._now())
            if entry.state != "approved":
                return ConsumeReview(False, entry.state)
            if (type(proposal) is not ToolProposalRecord
                    or entry.request != request or entry.proposal != proposal):
                entry.state = "blocked"
                return ConsumeReview(False, "scope_mismatch")
            try:
                if proposal.tool not in _ALLOWED:
                    raise ToolValidationError("Not allowed")
                self._registry.validate(proposal.tool, dict(proposal.arguments))
            except (ToolValidationError, ValueError, TypeError):
                entry.state = "blocked"
                return ConsumeReview(False, "invalid_proposal")
            entry.state = "consumed"
            return ConsumeReview(True, "consumed")
