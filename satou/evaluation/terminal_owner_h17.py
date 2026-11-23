"""S13-D2D3H17: owner-thread terminal prompt / single-use REVIEW (offline).

Crucial: this is NOT a production authorization or execution service.
No registry.execute(), model call, real screen access, or file read.
An in-process thread identity and builtin input() are not cryptographic
authentication against a compromised interpreter. The returned
'consistent_once' boolean MUST NOT be wired to desktop control.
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


@dataclass(frozen=True)
class ReviewReceipt:
    consistent_once: bool
    state: str
    authorization: str = "not_granted"
    execution: str = "not_performed"


@dataclass
class _Session:
    owner_thread: int
    closed: bool = False


@dataclass
class _Request:
    session: str
    text: str
    proposal: ToolProposalRecord
    created_at: float
    state: str = "pending"


class TerminalOwnerReviewH17:
    """A non-executing, one-process simulation with direct terminal input.

    The session is created here, and a callback cannot directly supply an
    approval string through the public interface. The builtin input() call
    is replaceable by test mocks, which is why this remains an audit-only
    prototype, NOT a trusted production consent provider.
    """

    def __init__(self, *, workspace: Path,
                 clock: Callable[[], float] = time.monotonic,
                 ttl_seconds: float = 60.0) -> None:
        if (not callable(clock) or type(ttl_seconds) not in (int, float)
                or not math.isfinite(ttl_seconds)
                or not 1 <= ttl_seconds <= 3600):
            raise ValueError("Invalid local review clock or TTL")
        self._workspace = Path(workspace)
        self._clock = clock
        self._ttl = float(ttl_seconds)
        self._lock = threading.RLock()
        self._sessions: dict[str, _Session] = {}
        self._requests: dict[str, _Request] = {}

    def _now(self) -> float:
        moment = self._clock()
        if (type(moment) not in (int, float) or not math.isfinite(moment)
                or moment < 0):
            raise ValueError("Invalid monotonic clock")
        return float(moment)

    def _expire(self, entry: _Request, now: float) -> None:
        if entry.state in ("pending", "prompting", "approved"):
            if now < entry.created_at or now - entry.created_at >= self._ttl:
                entry.state = "expired"

    def open_session(self) -> str:
        with self._lock:
            session = secrets.token_hex(16)
            while session in self._sessions:
                session = secrets.token_hex(16)
            self._sessions[session] = _Session(threading.get_ident())
            return session

    def begin(self, *, session: str, text: str,
              review: ActionReview | None = None) -> str:
        """Bind an existing H11 *read-only* proposal and request to a ticket."""
        if (type(text) is not str or not 4 <= len(text) <= 1000
                or any(ord(c) < 32 or ord(c) == 127 for c in text)):
            raise ValueError("Invalid request")
        with self._lock:
            owner = self._sessions.get(session)
            if owner is None or owner.closed or owner.owner_thread != threading.get_ident():
                raise ValueError("Not an active owner-thread session")
            candidate = assess_action_request(text, workspace=self._workspace)
            if review is None:
                review = candidate
            if (type(review) is not ActionReview
                    or review.next_step != "await_external_typed_approval"
                    or review.intent.status != "candidate"
                    or review.intent.route != "local_read"
                    or review.proposal is None
                    or review.proposal.tool not in ("system_status", "workspace_files")
                    or review.proposal.arguments != ()
                    or review.authorization != "not_granted"
                    or review.execution != "not_performed"):
                raise ValueError("No eligible H11 read-only proposal")
            if candidate.proposal is not None:
                if candidate.proposal != review.proposal:
                    raise ValueError("Proposal changed after the original request")
            elif (candidate.next_step != "await_validated_planner"
                  or review.proposal.source != "validated_planner"):
                raise ValueError("No supported grounding for this request")
            if sum(entry.session == session for entry in self._requests.values()) >= 128:
                raise ValueError("Review-only per-session limit reached")
            ticket = secrets.token_hex(16)
            while ticket in self._requests:
                ticket = secrets.token_hex(16)
            self._requests[ticket] = _Request(
                session, text, review.proposal, self._now(),
            )
            return ticket

    def state(self, *, session: str, ticket: str) -> str:
        with self._lock:
            owner = self._sessions.get(session)
            entry = self._requests.get(ticket)
            if (owner is None or owner.closed or entry is None
                    or entry.session != session):
                return "not_found"
            self._expire(entry, self._now())
            return entry.state

    def request_owner_input(self, *, session: str, ticket: str) -> str:
        """Prompt via builtin input() on session's creator thread ONCE.

        A second simultaneous prompt cannot be started on the same ticket.
        Calling this method again when already approved is a no-op.
        """
        with self._lock:
            owner = self._sessions.get(session)
            entry = self._requests.get(ticket)
            if (owner is None or owner.closed or entry is None
                    or entry.session != session):
                return "not_found"
            if owner.owner_thread != threading.get_ident():
                return "wrong_thread"
            self._expire(entry, self._now())
            if entry.state != "pending":
                return entry.state
            entry.state = "prompting"
            prompt = (
                f"[Satou H17 SIMULATION] {entry.proposal.tool} "
                f"{dict(entry.proposal.arguments)!r} "
                f"untuk {entry.text!r}. Ketik YA atau lainnya untuk batal > "
            )
        try:
            response = input(prompt)
        except (EOFError, OSError, KeyboardInterrupt):
            response = None
        with self._lock:
            owner = self._sessions.get(session)
            if owner is None or owner.closed or self._requests.get(ticket) is not entry:
                return "not_found"
            self._expire(entry, self._now())
            if entry.state != "prompting":
                return entry.state
            entry.state = "approved" if type(response) is str and response == "YA" else "denied"
            return entry.state

    def consume_once(self, *, session: str, ticket: str, text: str,
                     proposal: ToolProposalRecord) -> ReviewReceipt:
        """Atomic consistency consumption, NEVER real tool authorization."""
        with self._lock:
            owner = self._sessions.get(session)
            entry = self._requests.get(ticket)
            if (owner is None or owner.closed or entry is None
                    or entry.session != session):
                return ReviewReceipt(False, "not_found")
            self._expire(entry, self._now())
            if entry.state != "approved":
                return ReviewReceipt(False, entry.state)
            if (type(proposal) is not ToolProposalRecord
                    or entry.text != text or entry.proposal != proposal):
                entry.state = "blocked"
                return ReviewReceipt(False, "scope_mismatch")
            entry.state = "consumed"
            return ReviewReceipt(True, "consumed")

    def cancel(self, *, session: str, ticket: str) -> bool:
        with self._lock:
            owner = self._sessions.get(session)
            entry = self._requests.get(ticket)
            if (owner is None or owner.closed or entry is None
                    or entry.session != session):
                return False
            self._expire(entry, self._now())
            if entry.state not in ("pending", "prompting", "approved"):
                return False
            entry.state = "cancelled"
            return True

    def close_session(self, session: str) -> int:
        with self._lock:
            owner = self._sessions.get(session)
            if owner is None or owner.closed:
                return 0
            owner.closed = True
            changed = 0
            for entry in self._requests.values():
                if entry.session == session:
                    self._expire(entry, self._now())
                    if entry.state in ("pending", "prompting", "approved"):
                        entry.state = "cancelled"
                        changed += 1
            return changed
