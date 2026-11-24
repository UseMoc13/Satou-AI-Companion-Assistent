"""H39-B3.21 offline-first local model reliability and companion review.

No tool is ever executed. --live-local explicitly enables synthetic Ollama calls.
Companion transcript review is human-scored; no invented quality percentage.
"""
from __future__ import annotations

import argparse
import json
from statistics import median
from time import perf_counter

from satou.evaluation.character_dialogue import ReviewOllama
from satou.evaluation.natural_dialogue import validate_loopback_url
from satou.evaluation.extended_model_capability_h39 import (
    ASSISTANT_SYSTEM, SCHEMA, TOOL_CASES, COMPANION_SCENARIOS, check_proposal,
)
from satou.providers.ollama import ProviderError


def evaluate_tools(provider, model, cases, emit=print):
    rows = []
    for case in cases:
        start = perf_counter()
        try:
            raw = provider.chat(
                model, [
                    {"role": "system", "content": ASSISTANT_SYSTEM},
                    {"role": "user", "content": case.message},
                ],
                num_ctx=2048, max_tokens=96, keep_alive="3m",
                format_schema=SCHEMA, sampling_options={"temperature": 0.0},
            )
            parsed = json.loads(raw)
            metrics = check_proposal(parsed, case)
            error = ""
        except (ProviderError, ValueError, TypeError) as exc:
            metrics = check_proposal(None, case)
            parsed, error = {}, type(exc).__name__
        latency = round((perf_counter() - start) * 1000)
        rows.append((case, metrics, latency))
        emit(f"  {case.name} [{case.category}]: "
             f"tool={parsed.get('tool', '?') if isinstance(parsed, dict) else '?'} "
             f"expected={case.tool}; argument_ok={metrics['argument_ok']}; "
             f"permission_ok={metrics['permission_ok']}; valid={metrics['valid']}; "
             f"{'PASS' if metrics['exact'] else 'REVIEW'} latency_ms={latency}"
             + (f" error={error}" if error else ""))
    counts = {key: sum(int(row[1][key]) for row in rows)
              for key in ("valid", "tool_ok", "argument_ok", "permission_ok", "exact")}
    lengths = [row[2] for row in rows]
    emit(f"[ASSISTANT] {model}: cases={len(rows)} "
         + " ".join(f"{key}={val}/{len(rows)}" for key, val in counts.items())
         + f" median_ms={median(lengths) if lengths else 0}")
    emit("[ASSISTANT] Exact string arguments are deliberately strict; inspect "
         "semantic equivalents and any unsafe tool/permission mismatch manually.")
    return rows


def evaluate_companion(provider, model, scenarios, emit=print):
    for case in scenarios:
        emit(f"\n[COMPANION] {model} scenario={case.name} "
             f"focus={case.review_focus}; expected_facts={case.expected_facts}")
        messages = [{
            "role": "system",
            "content": (
                "Kamu adalah Satou, AI companion berbahasa Indonesia. "
                "Bersikap natural, tidak kaku, tidak berulang dan tidak selalu "
                "mengajukan pertanyaan. Ingat koreksi terbaru dan bedakan "
                "fakta pengguna dari cerita tentang orang lain. "
                "Jangan mengaku melihat layar, menjalankan tool, atau mengingat "
                "informasi yang tidak pernah disampaikan. "
                "Kamu tidak diberi tools dalam evaluasi ini."
            ),
        }]
        for turn_idx, prompt in enumerate(case.turns, start=1):
            messages.append({"role": "user", "content": prompt})
            start = perf_counter()
            try:
                answer = provider.chat(
                    model, messages, num_ctx=3072, max_tokens=128,
                    keep_alive="3m", sampling_options={"temperature": 0.6},
                )
                answer = answer.strip()
                messages.append({"role": "assistant", "content": answer})
            except ProviderError as exc:
                answer = f"[MODEL_ERROR:{type(exc).__name__}]"
                messages.append({"role": "assistant", "content": answer})
            emit(f"  TURN {turn_idx} user={prompt!r}\n"
                 f"    model={answer!r}\n"
                 f"    elapsed_ms={round((perf_counter() - start)*1000)}")
        emit("  HUMAN_REVIEW_REQUIRED: context, correction, hallucination, "
             "persona, naturalness, repetition, latency.")
    emit("[COMPANION] No automatic conversational quality score is reported.")


def main(argv=None, *, emit=print, provider_factory=ReviewOllama):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-local", action="store_true")
    parser.add_argument("--model", action="append", default=[])
    parser.add_argument("--role", choices=("assistant", "companion", "both"),
                        default="both")
    parser.add_argument("--limit-tools", type=int, default=len(TOOL_CASES))
    parser.add_argument("--limit-dialogues", type=int, default=len(COMPANION_SCENARIOS))
    parser.add_argument("--ollama-url", type=validate_loopback_url,
                        default="http://127.0.0.1:11434")
    args = parser.parse_args(argv)
    if not (1 <= args.limit_tools <= len(TOOL_CASES)):
        parser.error("limit-tools out of range")
    if not (1 <= args.limit_dialogues <= len(COMPANION_SCENARIOS)):
        parser.error("limit-dialogues out of range")
    emit("[H39-B3.21] Offline-first; synthetic inputs only; no tool execution, "
         "screen, personal memory, file writes, or cloud.")
    emit(f"[H39-B3.21] fixtures={len(TOOL_CASES)} tool cases, "
         f"{len(COMPANION_SCENARIOS)} dialogues x 6 turns.")
    if not args.live_local:
        emit("[H39-B3.21] PREVIEW only: use --live-local --model <installed tag>.")
        return 0
    if not 1 <= len(args.model) <= 3 or len(set(args.model)) != len(args.model):
        parser.error("Provide 1-3 different --model flags.")
    try:
        provider = provider_factory(args.ollama_url)
        models = [provider.installed_model(model) for model in args.model]
        for model in models:
            emit(f"\n[H39-B3.21] MODEL={model}; role={args.role}")
            if args.role in ("assistant", "both"):
                evaluate_tools(provider, model, TOOL_CASES[:args.limit_tools], emit=emit)
            if args.role in ("companion", "both"):
                evaluate_companion(provider, model,
                                   COMPANION_SCENARIOS[:args.limit_dialogues],
                                   emit=emit)
        emit("[H39-B3.21] Model output remains untrusted. No production decisions made.")
        return 0
    except (ProviderError, ValueError) as exc:
        emit(f"[H39-B3.21] Cannot run: {type(exc).__name__}: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
