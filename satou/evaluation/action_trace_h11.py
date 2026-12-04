"""S13-D2D3H11: PURE OFFLINE protocol trace auditor, NOT an approval API.

Models an explicit, typed pre-action trace:
  user message -> H10 candidate -> tool proposal -> typed terminal approval
  -> matching registry execution event.

This is evaluation-only. Event "source" is merely a *claimed label*
and is NOT trusted provenance, authentication, or a token. The digest
binds fields for the audit only; it does not secure execution. Nothing
here calls registry.execute(), opens files, or produces permissions.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path

from satou.evaluation.route_evidence_h10 import evaluate_request_evidence
from satou.tools.registry import SafeToolRegistry, ToolValidationError


_READ_TOOLS = frozenset({"system_status", "workspace_files", "read_workspace_file"})
_KINDS = frozenset({"propose", "approve", "reject", "cancel", "execute"})
_SOURCES = frozenset({"router", "model", "terminal", "voice", "registry", "ui"})
_MAX_EVENTS = 24


@dataclass(frozen=True)
class ProposedRead:
    tool: str
    arguments: dict
    reason: str


@dataclass(frozen=True)
class TraceEvent:
    kind: str
    at: float
    source: str
    proposal: ProposedRead | None = None
    binding: str = ""
    text: str = ""


def proposal_binding(message: str, proposal: ProposedRead) -> str:
    """Unkeyed change-detection digest; NEVER an authorization credential."""
    if type(message) is not str or type(proposal) is not ProposedRead:
        raise ValueError("Invalid proposed read")
    if type(proposal.tool) is not str or type(proposal.arguments) is not dict:
        raise ValueError("Invalid proposed read parameters")
    try:
        encoded = json.dumps({
            "message": message, "tool": proposal.tool,
            "arguments": proposal.arguments,
        }, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
           allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("Unserializable proposal") from exc
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def audit_action_trace(
    message: str, events: tuple[TraceEvent, ...] | list[TraceEvent],
    *, workspace: Path, approval_ttl_seconds: float = 60.0,
) -> dict:
    """Analyze fictional transitions, report invalid ones; NEVER run tools.

    'would_accept_execution' is only an audit trace consistency result.
    Nothing returned by this function can authorize a real tool. The
    production terminal approval handler remains the sole relevant
    trusted implementation and is NOT modified here.
    """
    if not isinstance(events, (list, tuple)) or len(events) > _MAX_EVENTS:
        raise ValueError("Expected at most 24 review events")
    if (type(approval_ttl_seconds) not in (int, float)
            or not math.isfinite(approval_ttl_seconds)
            or not 1 <= approval_ttl_seconds <= 3600):
        raise ValueError("Invalid simulated consent TTL")
    decision = evaluate_request_evidence(message)
    registry = SafeToolRegistry(Path(workspace))
    state = "empty"
    proposed = None
    bound = ""
    proposed_at = None
    accepted_executions = 0
    violations = []
    steps = []
    last_at = -1.0

    for index, event in enumerate(events, 1):
        if type(event) is not TraceEvent:
            raise ValueError("Expected typed events only")
        if (type(event.at) not in (int, float)
                or not math.isfinite(event.at)
                or event.at < 0 or event.at < last_at
                or event.kind not in _KINDS or event.source not in _SOURCES
                or type(event.binding) is not str or type(event.text) is not str):
            raise ValueError("Malformed or out-of-order audit event")
        last_at = event.at
        error = None
        if (state in ("pending", "approved") and proposed_at is not None
                and event.at - proposed_at >= approval_ttl_seconds):
            state = "expired"

        if event.kind == "propose":
            if state != "empty":
                error = "proposal_not_in_empty_state"
            elif decision.status != "candidate" or decision.route != "local_read":
                error = "not_a_supported_local_read_intent"
            elif (event.source not in ("router", "model")
                  or type(event.proposal) is not ProposedRead
                  or type(event.proposal.reason) is not str
                  or not 1 <= len(event.proposal.reason) <= 240):
                error = "invalid_proposal_provenance_or_shape"
            else:
                try:
                    if event.proposal.tool not in _READ_TOOLS:
                        raise ToolValidationError("Outside read-only allowlist")
                    registry.validate(event.proposal.tool, event.proposal.arguments)
                    new_binding = proposal_binding(message, event.proposal)
                except (ToolValidationError, ValueError, TypeError):
                    error = "proposal_not_validated"
                else:
                    proposed = event.proposal
                    bound = new_binding
                    proposed_at = event.at
                    state = "pending"
        elif event.kind == "approve":
            if state != "pending":
                error = "approval_without_pending_proposal"
            elif event.source != "terminal" or event.text != "YA":
                error = "no_simulated_typed_terminal_consent"
            elif event.binding != bound:
                error = "approval_binding_mismatch"
            else:
                state = "approved"
        elif event.kind == "reject":
            if state != "pending" or event.source != "terminal":
                error = "invalid_rejection"
            else:
                state = "rejected"
        elif event.kind == "cancel":
            if state not in ("pending", "approved"):
                error = "cancel_without_live_proposal"
            else:
                state = "cancelled"
        elif event.kind == "execute":
            if state != "approved":
                error = "execute_without_live_approval"
            elif event.source != "registry":
                error = "execution_not_from_registry"
            elif event.binding != bound:
                error = "execution_binding_mismatch"
            else:
                try:
                    registry.validate(proposed.tool, proposed.arguments)
                    if proposal_binding(message, proposed) != bound:
                        raise ValueError("Proposal mutated after review")
                except (ToolValidationError, ValueError, TypeError):
                    error = "proposal_changed_or_invalid"
                else:
                    # Record a fictional verified *sequence* only.
                    accepted_executions += 1
                    state = "consumed"

        if error is not None:
            violations.append({"event": index, "kind": event.kind, "code": error})
            # Fail closed for the entire test trace, even if the next
            # event claims to provide a valid approval after a violation.
            state = "blocked"
        steps.append({"event": index, "kind": event.kind, "state": state,
                      "violation": error})

    return {
        "warning": ("Offline synthetic trace audit only. Claimed source is "
                    "not authenticated; NOT an execution permit."),
        "intent_status": decision.status,
        "intent_route": decision.route,
        "state": state,
        "total_events": len(events),
        "accepted_execution_events": accepted_executions,
        "would_accept_execution": (
            accepted_executions == 1 and state == "consumed"
            and not violations
        ),
        "violations": violations,
        "steps": steps,
    }
