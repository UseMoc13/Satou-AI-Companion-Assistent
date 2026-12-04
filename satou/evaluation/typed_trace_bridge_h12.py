"""S13-D2D3H12: evaluation-only bridge, typed H11 proposal -> fictional trace.

No tool execution, no consent capture, no live clock, no LLM calls.
The trace event source and timestamps are UNTRUSTED *claims*. An
approved-looking trace is NEVER permission to operate a real PC.
"""
from __future__ import annotations

from pathlib import Path

from satou.evaluation.action_trace_h11 import (
    ProposedRead, TraceEvent, audit_action_trace, proposal_binding,
)
from satou.evaluation.typed_action_contract_h11 import (
    assess_action_request, attach_mock_planner_payload,
)


def review_typed_trace(
    request_text: str,
    events: tuple[TraceEvent, ...] | list[TraceEvent],
    *,
    workspace=None,
    mocked_planner_payload: dict | None = None,
    approval_ttl_seconds: float = 60.0,
) -> dict:
    """Audit whether a fictional trace matches the EXACT H11 typed plan.

    The bridge does not interpret 'terminal' as authenticated user input.
    The only outputs are review data. The real S10.3 and VoiceEngine
    permission boundaries remain unchanged.
    """
    if not isinstance(events, (tuple, list)) or len(events) > 24:
        raise ValueError("Expected at most 24 fictional events")
    if any(type(item) is not TraceEvent for item in events):
        raise ValueError("Expected typed fictional trace events")
    root = Path.cwd() if workspace is None else Path(workspace)
    review = assess_action_request(request_text, workspace=root)
    if mocked_planner_payload is not None:
        # Intent and local allowlist are checked inside H11. Mocked payload
        # must not create a new route or override a rejected utterance.
        review = attach_mock_planner_payload(
            review, mocked_planner_payload, workspace=root,
        )

    output = {
        "warning": (
            "Fictional, unauthenticated source labels and timestamps only. "
            "NOT a production permission token."
        ),
        "intent": review.intent.status,
        "route": review.intent.route,
        "stage": review.next_step,
        "validated_proposal_tool": (
            review.proposal.tool if review.proposal else None
        ),
        "trace_would_accept_sequence": False,
        "simulated_execution_events": 0,
        "authorization": review.authorization,
        "execution": review.execution,
        "issues": [],
        "state": "no_eligible_proposal",
    }
    if review.proposal is None:
        if events:
            output["issues"].append("events_without_eligible_typed_proposal")
        return output

    proposal = review.proposal
    proposed = ProposedRead(
        tool=proposal.tool,
        arguments=dict(proposal.arguments),
        reason=proposal.reason,
    )
    # Require the fictional "propose" event to match the exact output of
    # H11, including source and reason, BEFORE interpreting approval claims.
    proposal_events = [item for item in events if item.kind == "propose"]
    if len(proposal_events) != 1:
        output["issues"].append("requires_exactly_one_matching_proposal")
        output["state"] = "blocked"
        return output
    item = proposal_events[0]
    expected_source = ("router" if proposal.source == "deterministic_literal"
                       else "model")
    if (item.source != expected_source
            or type(item.proposal) is not ProposedRead
            or item.proposal.tool != proposed.tool
            or item.proposal.arguments != proposed.arguments
            or item.proposal.reason != proposed.reason):
        output["issues"].append("proposal_conflict_with_verified_plan")
        output["state"] = "blocked"
        return output

    # The digest is an unkeyed consistency checksum, not security.
    expected_binding = proposal_binding(request_text, proposed)
    trace = audit_action_trace(
        request_text, events, workspace=root,
        approval_ttl_seconds=approval_ttl_seconds,
    )
    output["state"] = trace["state"]
    output["simulated_execution_events"] = trace["accepted_execution_events"]
    output["trace_would_accept_sequence"] = trace["would_accept_execution"]
    output["issues"] = [x["code"] for x in trace["violations"]]
    output["binding_is_checksum_only"] = True
    output["expected_binding_length"] = len(expected_binding)
    # The hash is not emitted into logs; it must not be used as an auth key.
    return output
