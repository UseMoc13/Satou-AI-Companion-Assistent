"""CTR-02C3 trusted local UI adapter for the durable approval ledger.

This object is owned by VoiceEngine. Only a decision accepted by the private
managed-child wire validator should reach decide(). The bridge matches the
decision to its exact pending request, then mints a ledger handle. It does not
consume the handle or dispatch a command; CTR-02D will consume it immediately
before permission re-evaluation and dispatch.
"""
from __future__ import annotations

from dataclasses import dataclass
import hmac
import math
import re
import secrets
import time
import uuid
from pathlib import Path
from typing import Callable

from satou.desktop_bridge.capri_command_approval_wire_ctr02 import (
    ApprovalDecision, ApprovalPrompt, validate_prompt_fields,
)
from satou.tools.capri_command_approval_ctr02 import (
    ApprovalHandle, ApprovalStoreError, issue_approval, revoke_approval,
)
from satou.tools.capri_command_permission_ctr02 import ValidatedScope
from satou.tools.capri_command_policy_ctr02 import policy_for

_REQUEST_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}\Z")
_MAX_PENDING = 8


@dataclass(frozen=True)
class _Pending:
    approval_id: str
    token: str
    request_id: str
    tool_id: str
    scope: ValidatedScope
    expires_at: float


class CapriCommandApprovalBridge:
    """One-process, one-child bridge. No persistence except the C3 ledger."""

    def __init__(self, *, root: str | Path, feed,
                 available: Callable[[], bool] | None = None,
                 monotonic: Callable[[], float] = time.monotonic,
                 wall_time: Callable[[], float] = time.time):
        self._root = Path(root)
        self._feed = feed
        self._available = available or (lambda: True)
        self._monotonic = monotonic
        self._wall_time = wall_time
        self._pending: dict[str, _Pending] = {}
        self._handles: dict[str, ApprovalHandle] = {}
        self._handle_expiry: dict[str, float] = {}

    def begin(self, *, request_id: str, tool_id: str, scope: ValidatedScope,
              ttl_seconds: int = 30) -> str | None:
        """Ask the trusted local UI to approve one exact canonical command scope."""
        self._expire_pending()
        if (not self._is_available() or type(request_id) is not str
                or _REQUEST_ID.fullmatch(request_id) is None
                or type(tool_id) is not str):
            return None
        policy = policy_for(tool_id)
        if (policy is None or policy.approval_mode not in {"one_shot", "plan", "fresh"}
                or not isinstance(scope, ValidatedScope)
                or scope.validated is not True or scope.kind != policy.scope_kind
                or type(scope.key) is not str or type(ttl_seconds) is not int
                or not 1 <= ttl_seconds <= 120
                or len(self._pending) + len(self._handles) >= _MAX_PENDING
                or request_id in self._handles
                or any(item.request_id == request_id for item in self._pending.values())):
            return None
        approval_id = "capproval-" + uuid.uuid4().hex
        token = secrets.token_hex(16)
        if not validate_prompt_fields(
            approval_id=approval_id, command_request_id=request_id,
            tool_id=tool_id, scope_kind=scope.kind, scope_key=scope.key,
            approval_mode=policy.approval_mode, expires_in=ttl_seconds,
        ):
            return None
        prompt = ApprovalPrompt(
            approval_id=approval_id, token=token, request_id=request_id,
            tool_id=tool_id, scope_kind=scope.kind, scope_key=scope.key,
            approval_mode=policy.approval_mode, expires_in=ttl_seconds,
        )
        issued_at = self._monotonic()
        if not isinstance(issued_at, (int, float)) or not math.isfinite(float(issued_at)):
            return None
        publish = getattr(self._feed, "publish_command_approval_prompt", None)
        if not callable(publish) or publish(prompt) is not True:
            return None
        self._pending[approval_id] = _Pending(
            approval_id, token, request_id, tool_id, scope,
            float(issued_at) + float(ttl_seconds),
        )
        return approval_id

    def decide(self, decision: ApprovalDecision, *, feed) -> str:
        """Accept only a matching decision from this live managed child."""
        if (type(decision) is not ApprovalDecision or feed is not self._feed
                or type(decision.approval_id) is not str
                or re.fullmatch(r"capproval-[a-f0-9]{32}", decision.approval_id) is None
                or type(decision.token) is not str
                or re.fullmatch(r"[a-f0-9]{32}", decision.token) is None
                or type(decision.accepted) is not bool):
            return "unavailable"
        pending = self._pending.get(decision.approval_id)
        if pending is None or not hmac.compare_digest(pending.token, decision.token):
            return "unavailable"
        self._pending.pop(decision.approval_id, None)
        try:
            current = self._monotonic()
        except Exception:
            current = float("nan")
        if not self._is_available():
            status = "unavailable"
        elif not isinstance(current, (int, float)) or not math.isfinite(float(current)):
            status = "unavailable"
        elif float(current) >= pending.expires_at:
            status = "expired"
        elif decision.accepted is not True:
            status = "denied"
        else:
            remaining = int(pending.expires_at - float(current))
            if remaining < 1:
                status = "expired"
            else:
                try:
                    handle = issue_approval(
                        tool_id=pending.tool_id, request_id=pending.request_id,
                        scope=pending.scope, confirmed=True, root=self._root,
                        now=self._wall_time(), ttl_seconds=remaining,
                    )
                except (ApprovalStoreError, OSError, ValueError):
                    handle = None
                if handle is None:
                    status = "unavailable"
                else:
                    self._handles[pending.request_id] = handle
                    self._handle_expiry[pending.request_id] = pending.expires_at
                    status = "recorded"
        self._publish_result(pending.approval_id, status)
        return status

    def take_handle(self, request_id: str) -> ApprovalHandle | None:
        """Transfer the opaque handle once to the owner runtime for pre-dispatch consume."""
        if type(request_id) is not str or _REQUEST_ID.fullmatch(request_id) is None:
            return None
        handle = self._handles.pop(request_id, None)
        expiry = self._handle_expiry.pop(request_id, None)
        if handle is None:
            return None
        try:
            expired = expiry is not None and self._monotonic() >= expiry
        except Exception:
            expired = True
        if expired:
            try:
                revoke_approval(handle, root=self._root)
            except (ApprovalStoreError, OSError, ValueError):
                pass
            return None
        return handle

    def cancel(self, request_id: str) -> bool:
        """Cancel pending UI and revoke any minted-but-not-consumed handle."""
        if type(request_id) is not str or _REQUEST_ID.fullmatch(request_id) is None:
            return False
        removed = False
        for approval_id, pending in tuple(self._pending.items()):
            if pending.request_id == request_id:
                self._pending.pop(approval_id, None)
                self._publish_result(approval_id, "cancelled")
                removed = True
        handle = self._handles.pop(request_id, None)
        self._handle_expiry.pop(request_id, None)
        if handle is not None:
            try:
                removed = revoke_approval(handle, root=self._root) or removed
            except (ApprovalStoreError, OSError, ValueError):
                # The caller must fail closed; a pending handle will also expire.
                return False
        return removed

    def clear(self) -> None:
        for request_id in {item.request_id for item in self._pending.values()} | set(self._handles):
            self.cancel(request_id)

    def _is_available(self) -> bool:
        try:
            return self._available() is True
        except Exception:
            return False

    def _expire_pending(self) -> None:
        try:
            now = self._monotonic()
        except Exception:
            return
        if not isinstance(now, (int, float)) or not math.isfinite(float(now)):
            return
        for approval_id, pending in tuple(self._pending.items()):
            if float(now) >= pending.expires_at:
                self._pending.pop(approval_id, None)
                self._publish_result(approval_id, "expired")
        for request_id, expiry in tuple(self._handle_expiry.items()):
            if float(now) >= expiry:
                handle = self._handles.pop(request_id, None)
                self._handle_expiry.pop(request_id, None)
                if handle is not None:
                    try:
                        revoke_approval(handle, root=self._root)
                    except (ApprovalStoreError, OSError, ValueError):
                        pass

    def _publish_result(self, approval_id: str, status: str) -> None:
        publish = getattr(self._feed, "publish_command_approval_result", None)
        if callable(publish):
            try:
                publish(approval_id, status)
            except Exception:
                pass
