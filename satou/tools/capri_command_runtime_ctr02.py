"""CTR-02D foundation: single-command pre-dispatch authorization gate.

This module is deliberately not wired to chat/voice dispatch yet. The owner
runtime must provide a fresh local PermissionContext and a canonical intent.
The gate consumes one-shot evidence, re-reads live permission state, evaluates
the immutable policy, and only then invokes the supplied local dispatcher.
Workflow/plan execution is rejected until its per-step contract is implemented.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
import math
from pathlib import Path
import time
from typing import Callable

from satou.tools.capri_command_approval_ctr02 import (
    ApprovalHandle,
    ApprovalStoreError,
    consume_approval,
)
from satou.tools.capri_command_permission_ctr02 import (
    PermissionContext,
    evaluate_permission,
)
from satou.tools.capri_command_policy_ctr02 import policy_for


@dataclass(frozen=True)
class CommandDispatchReceipt:
    """Local runtime outcome; 'dispatched' is not a claim of verified success."""

    status: str
    reason: str
    request_id: str
    tool_id: str
    result: object | None = field(default=None, repr=False, compare=False)


def _valid_clock(clock: Callable[[], float]) -> float | None:
    try:
        value = clock()
    except Exception:
        return None
    if type(value) not in (int, float):
        return None
    try:
        value = float(value)
    except (OverflowError, TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def dispatch_authorized_command(
    intent: object,
    *,
    request_id: str,
    source: str,
    scope: object,
    context_provider: Callable[[], PermissionContext],
    dispatch: Callable[[object], object],
    root: str | Path,
    approval_handle: ApprovalHandle | None = None,
    clock: Callable[[], float] = time.time,
) -> CommandDispatchReceipt:
    """Authorize and dispatch one canonical command, fail-closed.

    context_provider must read current settings, the authoritative live
    consent source, and the exact command grant at call time. For one-shot
    commands it is called after durable approval consumption, immediately
    before policy evaluation and dispatch. It must not use model-supplied
    targets or approval evidence.

    This gate intentionally refuses 'plan' policies. A plan needs a distinct
    bounded workflow executor with per-step authorization and cancellation.
    """
    tool_id = getattr(intent, "tool_id", None)

    def denied(reason: str) -> CommandDispatchReceipt:
        return CommandDispatchReceipt("denied", reason, request_id, tool_id or "")

    if (type(request_id) is not str or not request_id
            or type(source) is not str or not callable(context_provider)
            or not callable(dispatch)):
        return denied("invalid_runtime_arguments")

    policy = policy_for(tool_id)
    if policy is None:
        return denied("unknown_command")
    if policy.approval_mode == "plan":
        return denied("plan_executor_required")
    if policy.approval_mode == "standing_grant" and approval_handle is not None:
        return denied("unexpected_approval_handle")
    if policy.approval_mode in {"one_shot", "fresh"} and approval_handle is None:
        return denied("approval_handle_required")
    if policy.approval_mode not in {"standing_grant", "one_shot", "fresh"}:
        return denied("unsupported_approval_mode")

    # A one-shot handle is bound to the owner-validated target before it is
    # consumed. The ledger itself rejects untrusted or mismatched scopes.
    approval = None
    if policy.approval_mode in {"one_shot", "fresh"}:
        instant = _valid_clock(clock)
        if instant is None:
            return denied("invalid_clock")
        try:
            approval = consume_approval(
                approval_handle,
                tool_id=tool_id,
                request_id=request_id,
                scope=scope,
                root=root,
                now=instant,
            )
        except (ApprovalStoreError, OSError, TypeError, ValueError):
            return denied("approval_store_unavailable")
        if approval is None:
            return denied("approval_invalid_expired_or_replayed")

    # Re-read live consent and grants only after the durable one-shot consume.
    try:
        context = context_provider()
    except Exception:
        return denied("permission_context_unavailable")
    if not isinstance(context, PermissionContext):
        return denied("invalid_permission_context")
    if (context.request_id != request_id or context.source != source
            or context.scope != scope or context.approval is not None):
        return denied("permission_context_binding_mismatch")

    context = replace(context, approval=approval)
    instant = _valid_clock(clock)
    if instant is None:
        return denied("invalid_clock")
    decision = evaluate_permission(intent, context, now=instant)
    if not decision.allowed:
        return denied("permission_denied:" + decision.reason)

    # No awaits, prompts, model calls, or other policy-changing work between
    # the final evaluation and this single synchronous dispatch call.
    try:
        result = dispatch(intent)
    except Exception:
        return CommandDispatchReceipt(
            "failed", "dispatch_exception", request_id, tool_id,
        )
    return CommandDispatchReceipt(
        "dispatched", "dispatch_returned_unverified", request_id, tool_id, result,
    )
