"""H39-B3.23 synthetic Qwen Assistant + Gemma Companion preview.

Offline unless --live-local. Never executes tools, never reads real chat history
or memory, never changes the production role/model routing.
"""
from __future__ import annotations

import argparse
from time import perf_counter

from satou.core.dual_model_dialogue_preview_h39 import (
    SCENARIO, append_history, build_messages, route_for_turn, select_mode,
)
from satou.core.interaction_mode_state_h39 import InteractionState
from satou.core.dual_model_readiness_h39 import TARGETS
from satou.evaluation.character_dialogue import ReviewOllama
from satou.providers.ollama import ProviderError


def main(argv=None, *, emit=print, provider_factory=ReviewOllama):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-local", action="store_true",
                        help="Opt into synthetic local inference on two Ollama ports")
    parser.add_argument("--limit-turns", type=int, default=len(SCENARIO))
    args = parser.parse_args(argv)
    if not 1 <= args.limit_turns <= len(SCENARIO):
        parser.error("limit-turns is out of range")
    emit("[H39-B3.23] Isolated synthetic preview. NO real memory, "
         "camera, screen, tools, task execution, or production mode changes.")
    emit("[H39-B3.23] Qwen Assistant=11434; Gemma Companion CPU-only=11435.")
    if not args.live_local:
        for i, turn in enumerate(SCENARIO[:args.limit_turns], 1):
            marker = (f"manual_select={turn.selected_mode}" if turn.selected_mode
                      else "temporary_assistant_help" if turn.assistant_help
                      else "normal")
            emit(f"  preview {i}: {marker}; text={turn.text!r}")
        emit("[H39-B3.23] OFFLINE: No models contacted; use --live-local.")
        return 0

    providers = {}
    try:
        # Verify exact model names exist at the expected local endpoints
        # before starting; this is NOT a test of CPU-only profile or headroom.
        for target in TARGETS:
            provider = provider_factory(target.url)
            provider.installed_model(target.model)
            providers[target.role] = provider
        history: list[dict] = []
        state = InteractionState()
        for i, turn in enumerate(SCENARIO[:args.limit_turns], 1):
            if turn.selected_mode:
                state = select_mode(state, turn.selected_mode)
                emit(f"  manual selection -> persistent_mode={state.active_mode}")
            target = (next(t for t in TARGETS if t.role == state.active_mode)
                      if turn.selected_mode else route_for_turn(state, turn))
            messages = build_messages(history, turn.text, active_role=target.role)
            started = perf_counter()
            try:
                reply = providers[target.role].chat(
                    target.model, messages, num_ctx=3072, max_tokens=160,
                    keep_alive="30s",
                    sampling_options={"temperature": 0.5 if target.role == "companion" else 0.2},
                ).strip()
            except ProviderError as exc:
                emit(f"[H39-B3.23] Turn {i} model error "
                     f"({type(exc).__name__}); no fabricated fallback.")
                return 2
            duration_ms = round((perf_counter() - started) * 1000)
            append_history(history, turn.text, reply)
            emit(f"\nTURN {i} route={target.role} model={target.model} "
                 f"persistent_mode={state.active_mode} "
                 f"temporary_help={turn.assistant_help} elapsed_ms={duration_ms}")
            emit(f"  User: {turn.text}")
            emit(f"  Satou: {reply}")
        emit("\n[H39-B3.23] Completed synthetic dialogue. "
             "Human review needed for continuity, character, hallucination, "
             "latency, and mode changes. NO tools were executed.")
        return 0
    except (ProviderError, ValueError, OSError) as exc:
        emit(f"[H39-B3.23] Cannot start preview: {type(exc).__name__}: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
