"""H39-B3.20 opt-in preview for explicit manual mode selection.

This command is an *in-memory UI demonstration*, not the actual dual-model
runtime. No model is loaded and it does not affect the assistant's chat/tool
routing, character, memory or permissions.
"""
from __future__ import annotations

from satou.core.interaction_mode_state_h39 import (
    InteractionEvent, InteractionState, apply_interaction_event,
)

_PREFIX = "/mode-preview"
_OPTIONS = frozenset({"assistant", "companion"})


def handle_mode_preview(command: str, ai, *, emit=print) -> bool:
    """Return True only when this exact opt-in command family was handled."""
    if not isinstance(command, str):
        return False
    if command != _PREFIX and not command.startswith(_PREFIX + " "):
        return False
    if not getattr(ai.settings, "interaction_mode_preview_enabled", False):
        emit("[Satou] Mode preview belum diaktifkan. "
             "Set SATOU_INTERACTION_MODE_PREVIEW_ENABLED=true untuk pengujian.")
        return True
    args = command[len(_PREFIX):].strip().lower().split()
    if len(args) > 1 or (args and args[0] not in _OPTIONS | {"status"}):
        emit("[Satou] Format: /mode-preview [status|assistant|companion]")
        return True

    state = getattr(ai, "_interaction_mode_preview_state", None)
    if not isinstance(state, InteractionState):
        state = InteractionState()
    if not args or args[0] == "status":
        emit(f"[Satou] Preview mode={state.active_mode}; "
             "hanya indikator in-memory; chat, model dan tool tidak berubah.")
        return True
    outcome = apply_interaction_event(
        state, InteractionEvent(
            "select_mode", "user_ui", target_mode=args[0],
        ),
    )
    if outcome.status == "changed":
        setattr(ai, "_interaction_mode_preview_state", outcome.state)
        emit(f"[Satou] Preview mode menjadi {outcome.state.active_mode}. "
             "Belum mengubah model, tool, persona, atau mode produksi.")
    elif outcome.status == "unchanged":
        emit(f"[Satou] Preview sudah berada di mode {state.active_mode}.")
    else:
        emit(f"[Satou] Perubahan preview ditolak: {outcome.reason}.")
    return True
