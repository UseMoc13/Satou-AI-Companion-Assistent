"""S13-D2D3H12 — in-memory, single-use approval *simulation*.

EVALUATION ONLY. This is NOT a trusted approval provider, does not
authenticate terminal input, and must NEVER be connected to the real
SafeToolRegistry.execute path. The simulated receipt's channel is just
a caller-supplied label, not a protected security principal.

Only H11 high-confidence *deterministic literal* read-only proposals
can enter this experiment. Planner-supplied files or ungrounded
indirect requests cannot become executable through this module.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import secrets
from typing import Literal

from satou.evaluation.typed_action_contract_h11 import (
    ActionReview, assess_action_request,
)


@dataclass(frozen=True)
class MockTerminalReceipt:
    """Fictional input for testing only; callers can forge this object."""
    text: str
    claimed_channel: str


@dataclass(frozen=True)
class LeaseStatus:
    state: str
    tool: str
    simulated_approval: bool
    simulated_consumption: bool
    real_authorization: Literal[False] = False
    real_execution: Literal[False] = False


@dataclass
class _Lease:
    session_key: str
    original_request: str
    original_review: ActionReview
    tool: str
    created_at: float
    expires_at: float
    state: str = "pending"


_ACTIVE_STATES = frozenset({"pending", "approved_simulated"})
_MAX_SIMULATED_LEASES = 128


def _time(value: float) -> float:
    if (type(value) not in (int, float)
            or not math.isfinite(value) or value < 0):
        raise ValueError("Invalid synthetic monotonic timestamp")
    return float(value)


class ConsentLeaseSimulator:
    """Bounded ephemeral state machine; intentionally has NO execute API.

    Every public method is a simulated contract check. Even when
    a receipt passes, real_authorization and real_execution stay False.
    """

    def __init__(self):
        self._leases: dict[str, _Lease] = {}

    @staticmethod
    def _session(session_key: str) -> str:
        if (type(session_key) is not str or not 1 <= len(session_key) <= 100
                or not session_key.isascii() or session_key.strip() != session_key):
            raise ValueError("Invalid fictional session key")
        return session_key

    @staticmethod
    def _lifetime(ttl_seconds: float) -> float:
        ttl = _time(ttl_seconds)
        if not 1 <= ttl <= 300:
            raise ValueError("Synthetic approval TTL must be 1..300 seconds")
        return ttl

    def prepare(self, *, review: ActionReview, original_request: str,
                session_key: str, at: float, ttl_seconds: float = 60) -> str:
        """Make an opaque *simulation handle* for one exact read-only proposal.

        The returned handle is not a credential, approval or permission.
        No user messages or handles are ever persisted.
        """
        now = _time(at)
        ttl = self._lifetime(ttl_seconds)
        session_key = self._session(session_key)
        if type(original_request) is not str:
            raise ValueError("Original request must be text")
        if (not isinstance(review, ActionReview)
                or review.next_step != "await_external_typed_approval"
                or review.proposal is None
                or review.proposal.source != "deterministic_literal"
                or review.proposal.tool not in {"system_status", "workspace_files"}
                or review != assess_action_request(original_request)):
            raise ValueError("Only exact H11 literal read-only proposals qualify")

        for entry in self._leases.values():
            if entry.session_key == session_key and entry.state in _ACTIVE_STATES:
                self._refresh(entry, now)
                if entry.state in _ACTIVE_STATES:
                    raise ValueError("A pending fictional approval already exists")
        if len(self._leases) >= _MAX_SIMULATED_LEASES:
            raise ValueError("Synthetic lease capacity reached")
        ticket = secrets.token_urlsafe(24)
        while ticket in self._leases:
            ticket = secrets.token_urlsafe(24)
        self._leases[ticket] = _Lease(
            session_key=session_key,
            original_request=original_request,
            original_review=review,
            tool=review.proposal.tool,
            created_at=now,
            expires_at=now + ttl,
        )
        return ticket

    @staticmethod
    def _refresh(lease: _Lease, now: float) -> None:
        if now < lease.created_at:
            raise ValueError("Synthetic clock moved backward")
        if lease.state in _ACTIVE_STATES and now >= lease.expires_at:
            lease.state = "expired"

    def _get(self, ticket: str, session_key: str,
             at: float) -> _Lease | None:
        now = _time(at)
        session_key = self._session(session_key)
        if type(ticket) is not str:
            return None
        lease = self._leases.get(ticket)
        if lease is None or lease.session_key != session_key:
            return None
        self._refresh(lease, now)
        return lease

    def acknowledge_mock_terminal(
        self, *, ticket: str, session_key: str,
        receipt: MockTerminalReceipt, at: float,
    ) -> bool:
        """One-time fictional 'YA' check; no real origin authentication."""
        lease = self._get(ticket, session_key, at)
        if lease is None or lease.state != "pending":
            return False
        if (type(receipt) is not MockTerminalReceipt
                or receipt.claimed_channel != "mock_terminal"
                or receipt.text != "YA"):
            lease.state = "rejected"
            return False
        lease.state = "approved_simulated"
        return True

    def consume_for_audit(
        self, *, ticket: str, session_key: str,
        original_request: str, review: ActionReview, at: float,
    ) -> bool:
        """Consume simulated approval once WITHOUT invoking any real tool."""
        lease = self._get(ticket, session_key, at)
        if lease is None or lease.state != "approved_simulated":
            return False
        if (type(original_request) is not str
                or original_request != lease.original_request
                or not isinstance(review, ActionReview)
                or review != lease.original_review
                or review.proposal is None
                or review.proposal.tool != lease.tool):
            lease.state = "rejected"
            return False
        lease.state = "consumed_simulated"
        return True

    def cancel(self, *, ticket: str, session_key: str, at: float) -> bool:
        lease = self._get(ticket, session_key, at)
        if lease is None or lease.state not in _ACTIVE_STATES:
            return False
        lease.state = "cancelled"
        return True

    def status(self, *, ticket: str, session_key: str, at: float) -> LeaseStatus | None:
        lease = self._get(ticket, session_key, at)
        if lease is None:
            return None
        return LeaseStatus(
            state=lease.state,
            tool=lease.tool,
            simulated_approval=lease.state in {"approved_simulated", "consumed_simulated"},
            simulated_consumption=lease.state == "consumed_simulated",
        )
