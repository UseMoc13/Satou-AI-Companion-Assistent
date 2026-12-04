"""H39-B3.19 — pure persistent-mode / temporary-task state machine.

A mode denotes interaction style, NOT an action permission or a backend route.
A tool request can be handled as a temporary task without switching mode.
This pure prototype has no I/O, Ollama access, model loading or tool execution.
"""
from __future__ import annotations

from dataclasses import dataclass

MODES = frozenset({"assistant", "companion"})
EVENTS = frozenset({
    "message", "select_mode", "task_requested", "task_completed",
    "task_failed", "task_cancelled",
})
SOURCES = frozenset({"user_ui", "user_explicit", "validated_router", "runtime_receipt"})


@dataclass(frozen=True)
class InteractionState:
    active_mode: str = "companion"
    task_id: str = ""
    task_kind: str = ""

    def __post_init__(self):
        if self.active_mode not in MODES:
            raise ValueError("invalid active_mode")
        if bool(self.task_id) != bool(self.task_kind):
            raise ValueError("task_id and task_kind must be set together")
        if len(self.task_id) > 80 or len(self.task_kind) > 80:
            raise ValueError("task metadata too long")

    @property
    def task_active(self) -> bool:
        return bool(self.task_id)


@dataclass(frozen=True)
class InteractionEvent:
    kind: str
    source: str
    target_mode: str = ""
    task_id: str = ""
    task_kind: str = ""
    receipt_verified: bool = False

    def __post_init__(self):
        if self.kind not in EVENTS or self.source not in SOURCES:
            raise ValueError("invalid event")
        if self.target_mode and self.target_mode not in MODES:
            raise ValueError("invalid target_mode")
        if len(self.task_id) > 80 or len(self.task_kind) > 80:
            raise ValueError("task metadata too long")


@dataclass(frozen=True)
class InteractionOutcome:
    state: InteractionState
    status: str  # unchanged | changed | task_pending | task_closed | rejected
    reason: str
    mode_changed: bool = False
    tool_authorized: bool = False
    task_executed: bool = False

    def __post_init__(self):
        if self.tool_authorized or self.task_executed:
            raise ValueError("mode state machine never executes/authorizes tools")
        if self.status not in {
            "unchanged", "changed", "task_pending", "task_closed", "rejected"
        }:
            raise ValueError("invalid status")


def apply_interaction_event(
    state: InteractionState, event: InteractionEvent,
) -> InteractionOutcome:
    """Apply only trusted event metadata; model-generated prose is not an event.

    The higher-level runtime must independently validate any NLP/tool intent,
    tool permissions, actual tool calls, and structured result receipts.
    """
    if not isinstance(state, InteractionState) or not isinstance(event, InteractionEvent):
        raise TypeError("typed state and event required")

    def done(next_state: InteractionState, status: str, reason: str,
             *, changed: bool = False) -> InteractionOutcome:
        return InteractionOutcome(next_state, status, reason, changed)

    if event.kind == "message":
        return done(state, "unchanged", "messages_do_not_change_modes")

    if event.kind == "select_mode":
        if event.source not in {"user_ui", "user_explicit"}:
            return done(state, "rejected", "model_or_router_cannot_select_mode")
        if not event.target_mode:
            return done(state, "rejected", "missing_target")
        if state.task_active:
            return done(state, "rejected", "task_lock")
        if event.target_mode == state.active_mode:
            return done(state, "unchanged", "already_selected")
        return done(InteractionState(event.target_mode), "changed",
                    "explicit_mode_selected", changed=True)

    if event.kind == "task_requested":
        if event.source not in {"user_explicit", "validated_router"}:
            return done(state, "rejected", "untrusted_task_request")
        if state.task_active:
            return done(state, "rejected", "task_already_pending")
        if not event.task_id or not event.task_kind:
            return done(state, "rejected", "incomplete_task_metadata")
        return done(
            InteractionState(state.active_mode, event.task_id, event.task_kind),
            "task_pending", "temporary_task_does_not_change_mode",
        )

    if event.kind in {"task_completed", "task_failed", "task_cancelled"}:
        if not state.task_active or not event.task_id or event.task_id != state.task_id:
            return done(state, "rejected", "no_matching_pending_task")
        if event.source != "runtime_receipt" or not event.receipt_verified:
            return done(state, "rejected", "verified_runtime_receipt_required")
        return done(InteractionState(state.active_mode), "task_closed",
                    event.kind)

    return done(state, "rejected", "unhandled_event")
