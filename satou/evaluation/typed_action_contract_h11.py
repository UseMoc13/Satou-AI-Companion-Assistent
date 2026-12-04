"""S13-D2D3H11: evaluation-only typed assessment -> proposal boundary.

NO production import, no model calls, no tool execution, no consent
capture. An assessment or proposal is NEVER an execution grant.
The explicit end of this prototype is 'await_external_typed_approval'.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from satou.evaluation.route_evidence_h10 import evaluate_request_evidence
from satou.tools.planner import validate_proposal
from satou.tools.registry import SafeToolRegistry, ToolValidationError
from satou.tools.structured_router_s10 import explicit_readonly_route

Disposition = Literal["candidate", "abstain", "no_route"]
NextStep = Literal[
    "conversation_only", "review_ambiguity", "review_unsupported",
    "separate_screen_policy", "await_validated_planner",
    "await_external_typed_approval",
]
_ALLOWED_TOOLS = frozenset({"system_status", "workspace_files", "read_workspace_file"})


@dataclass(frozen=True)
class IntentAssessment:
    status: Disposition
    route: str | None
    reason: str
    evidence: tuple[str, ...]

    def __post_init__(self):
        if (self.status not in ("candidate", "abstain", "no_route")
                or (self.status != "candidate" and self.route is not None)
                or (self.status == "candidate" and self.route is None)
                or not isinstance(self.reason, str)
                or not isinstance(self.evidence, tuple)):
            raise ValueError("Invalid action intent assessment")


@dataclass(frozen=True)
class ToolProposalRecord:
    tool: str
    arguments: tuple[tuple[str, str], ...]
    source: Literal["deterministic_literal", "validated_planner"]
    reason: str
    approval_required: bool = True

    def __post_init__(self):
        if (self.tool not in _ALLOWED_TOOLS
                or self.source not in ("deterministic_literal", "validated_planner")
                or self.approval_required is not True
                or not isinstance(self.arguments, tuple)
                or any(not isinstance(item, tuple) or len(item) != 2
                       or not all(isinstance(x, str) for x in item)
                       for item in self.arguments)):
            raise ValueError("Invalid evaluation-only proposal record")


@dataclass(frozen=True)
class ActionReview:
    intent: IntentAssessment
    next_step: NextStep
    proposal: ToolProposalRecord | None
    # These are invariant constants; not stateful authorization flags.
    authorization: Literal["not_granted"] = "not_granted"
    execution: Literal["not_performed"] = "not_performed"

    def __post_init__(self):
        if (not isinstance(self.intent, IntentAssessment)
                or self.authorization != "not_granted"
                or self.execution != "not_performed"
                or self.next_step not in (
                    "conversation_only", "review_ambiguity", "review_unsupported",
                    "separate_screen_policy", "await_validated_planner",
                    "await_external_typed_approval",
                )
                or ((self.next_step == "await_external_typed_approval")
                    != (self.proposal is not None))
                or (self.next_step in ("await_validated_planner",
                                       "await_external_typed_approval")
                    and (self.intent.status != "candidate"
                         or self.intent.route != "local_read"))
                or (self.next_step == "separate_screen_policy"
                    and self.intent.route not in ("screen", "screen_followup"))):
            raise ValueError("Review cannot approve/execute or have invalid proposal stage")


def _record(name: str, args: dict, reason: str, source: str,
            registry: SafeToolRegistry) -> ToolProposalRecord:
    if name not in _ALLOWED_TOOLS:
        raise ToolValidationError("Tool outside read-only evaluation allowlist")
    registry.validate(name, args)
    if not isinstance(reason, str) or len(reason) > 240:
        raise ToolValidationError("Invalid proposed reason")
    if any(not isinstance(key, str) or not isinstance(value, str)
           for key, value in args.items()):
        raise ToolValidationError("Proposal arguments must be strings")
    return ToolProposalRecord(
        tool=name, arguments=tuple(sorted(args.items())),
        source=source, reason=reason,
    )


def assess_action_request(text: str, *, workspace=None) -> ActionReview:
    """Compile H10 route evidence into an unapproved, typed review plan.

    Does not accept consent, call a model, execute a tool, or use memories.
    Exact literal read-only candidates can have a validated proposal;
    indirect candidates require an external, separately validated planner.
    """
    output = evaluate_request_evidence(text)
    intent = IntentAssessment(
        output.status, output.route, output.reason, tuple(output.evidence),
    )
    if intent.status == "no_route":
        return ActionReview(intent, "conversation_only", None)
    if intent.status == "abstain":
        stage = ("review_unsupported" if intent.reason == "coverage_gap_needs_review"
                 else "review_ambiguity")
        return ActionReview(intent, stage, None)
    if intent.route in ("screen", "screen_followup"):
        # Screen inspection has a separate consent and scoped-target policy.
        return ActionReview(intent, "separate_screen_policy", None)
    if intent.route != "local_read":
        raise ValueError("Unexpected candidate routing category")

    direct = explicit_readonly_route(text)
    if direct is None:
        return ActionReview(intent, "await_validated_planner", None)
    registry = SafeToolRegistry(Path(workspace) if workspace is not None else Path.cwd())
    proposal = _record(direct.tool, direct.arguments, direct.reason,
                       "deterministic_literal", registry)
    return ActionReview(intent, "await_external_typed_approval", proposal)


def attach_mock_planner_payload(
    review: ActionReview, payload: dict, *, workspace=None,
) -> ActionReview:
    """Validate a *supplied fictional* model payload without calling a model.

    Only an eligible existing local-read candidate may carry a proposal.
    This does not approve it; never feed this to a live tool dispatcher.
    """
    if (not isinstance(review, ActionReview)
            or review.next_step != "await_validated_planner"
            or review.intent.status != "candidate"
            or review.intent.route != "local_read"
            or review.proposal is not None):
        raise ValueError("Cannot attach a tool proposal to this review state")
    registry = SafeToolRegistry(Path(workspace) if workspace is not None else Path.cwd())
    parsed = validate_proposal(payload, registry)
    if parsed is None:
        return review
    if parsed.name == "read_workspace_file":
        # This prototype has no verified literal path grounding; never
        # endorse a model-supplied filename simply because it is relative.
        raise ToolValidationError("Path-specific read needs separate source grounding")
    proposal = _record(parsed.name, parsed.arguments, parsed.reason,
                       "validated_planner", registry)
    return ActionReview(review.intent, "await_external_typed_approval", proposal)
