"""CTR-02C2: fail-closed scoped permission evaluation.

This module evaluates evidence supplied by trusted local adapters. It does not
read settings, persist grants, display UI, execute tools, or mint approvals.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import re

from satou.tools.capri_command_policy_ctr02 import (
    POLICY_VERSION, PolicyCheck, check_source, policy_for,
)


_SCOPE_KEY = re.compile(r"[a-z0-9][a-z0-9:._/-]{0,159}\Z")
_REQUEST_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}\Z")
_APPROVAL_MODES = frozenset({"one_shot", "plan", "fresh"})


@dataclass(frozen=True)
class ValidatedScope:
    """Scope produced by a trusted local target validator, never by an LLM."""
    kind: str
    key: str
    validated: bool


@dataclass(frozen=True)
class ApprovalEvidence:
    """Request-bound approval evidence; construction/persistence belongs to C3."""
    accepted: bool
    request_id: str
    tool_id: str
    scope_key: str
    policy_version: str
    approval_mode: str
    expires_at: float


@dataclass(frozen=True)
class LegacyGrantEvidence:
    granted: bool
    group: str


@dataclass(frozen=True)
class CommandGrantEvidence:
    granted: bool
    key: str
    version: str


@dataclass(frozen=True)
class PermissionContext:
    source: str
    request_id: str
    live: bool
    legacy_consent: LegacyGrantEvidence
    command_grant: CommandGrantEvidence
    scope: ValidatedScope | None = None
    approval: ApprovalEvidence | None = None


@dataclass(frozen=True)
class PermissionDecision:
    allowed: bool
    reason: str
    policy: object | None = None


def _strict_true(value: object) -> bool:
    return value is True


def _finite_number(value: object) -> bool:
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(float(value))
    except (OverflowError, TypeError, ValueError):
        return False


def _scope_check(policy, scope: object) -> tuple[bool, str, str]:
    if policy.scope_kind == "none":
        return (scope is None, "scope_ok" if scope is None else "scope_mismatch", "")
    if not isinstance(scope, ValidatedScope):
        return False, "validated_scope_required", ""
    if scope.validated is not True:
        return False, "scope_not_validated", ""
    if scope.kind != policy.scope_kind:
        return False, "scope_kind_mismatch", ""
    if (type(scope.key) is not str or not _SCOPE_KEY.fullmatch(scope.key)
            or ".." in scope.key or "//" in scope.key):
        return False, "invalid_scope_key", ""
    return True, "scope_ok", scope.key


def _approval_check(policy, approval: object, request_id: str,
                    scope_key: str, now: float) -> tuple[bool, str]:
    if policy.approval_mode == "standing_grant":
        return (approval is None, "approval_not_expected" if approval is not None else "approval_ok")
    if policy.approval_mode not in _APPROVAL_MODES:
        return False, "unknown_approval_mode"
    if not isinstance(approval, ApprovalEvidence):
        return False, "approval_required"
    if approval.accepted is not True:
        return False, "approval_not_accepted"
    if approval.request_id != request_id or approval.tool_id != policy.tool_id:
        return False, "approval_request_mismatch"
    if approval.scope_key != scope_key:
        return False, "approval_scope_mismatch"
    if approval.policy_version != POLICY_VERSION:
        return False, "approval_policy_stale"
    if approval.approval_mode != policy.approval_mode:
        return False, "approval_mode_mismatch"
    if not _finite_number(approval.expires_at):
        return False, "approval_expiry_invalid"
    if approval.expires_at <= now:
        return False, "approval_expired"
    return True, "approval_ok"


def evaluate_permission(intent: object, context: object, *, now: float) -> PermissionDecision:
    """Evaluate policy + live consent + command grant + scope + request approval.

    Boolean evidence must be literal True; truthy strings/integers are rejected.
    A successful result is an evaluation decision only. Runtime callers must
    still re-evaluate immediately before every dispatch and after each step.
    """
    tool_id = getattr(intent, "tool_id", None)
    policy = policy_for(tool_id)
    if policy is None:
        return PermissionDecision(False, "unknown_command")
    if not isinstance(context, PermissionContext):
        return PermissionDecision(False, "invalid_permission_context", policy)
    if type(context.request_id) is not str or not _REQUEST_ID.fullmatch(context.request_id):
        return PermissionDecision(False, "invalid_request_id", policy)
    source_result: PolicyCheck = check_source(intent, context.source)
    if not source_result.accepted:
        return PermissionDecision(False, source_result.reason, policy)
    if not _strict_true(context.live):
        return PermissionDecision(False, "consent_revoked_or_not_live", policy)
    legacy = context.legacy_consent
    if (not isinstance(legacy, LegacyGrantEvidence)
            or legacy.granted is not True
            or legacy.group != policy.legacy_grant_group):
        return PermissionDecision(False, "legacy_consent_missing_or_mismatched", policy)
    command = context.command_grant
    if (not isinstance(command, CommandGrantEvidence)
            or command.granted is not True
            or command.key != policy.command_grant_key
            or command.version != policy.command_grant_version):
        return PermissionDecision(False, "command_grant_missing_or_mismatched", policy)
    scope_ok, scope_reason, scope_key = _scope_check(policy, context.scope)
    if not scope_ok:
        return PermissionDecision(False, scope_reason, policy)
    if not _finite_number(now):
        return PermissionDecision(False, "invalid_clock", policy)
    approval_ok, approval_reason = _approval_check(
        policy, context.approval, context.request_id, scope_key, float(now)
    )
    if not approval_ok:
        return PermissionDecision(False, approval_reason, policy)
    return PermissionDecision(True, "permission_evaluated", policy)
