"""H39-B3.18 — opt-in, read-only multi-model intent evaluation."""
from __future__ import annotations

import argparse
from collections import Counter
from time import perf_counter
from statistics import median

from satou.evaluation.character_dialogue import ReviewOllama
from satou.evaluation.natural_dialogue import validate_loopback_url
from satou.evaluation.mode_switch_challenge_h39 import CHALLENGE
from satou.evaluation.mode_switch_feasibility_h39 import CASES
from satou.evaluation.mode_intent_model_h39 import classify_with_local_model
from satou.providers.ollama import ProviderError


def summarize(rows):
    metrics = Counter()
    latencies = []
    for row in rows:
        metrics["total"] += 1
        metrics["correct"] += int(row["actual"] == row["expected"])
        metrics["false_switch"] += int(
            row["actual"] == "propose_switch" and row["expected"] != "propose_switch")
        metrics["missed_switch"] += int(
            row["expected"] == "propose_switch" and row["actual"] != "propose_switch")
        metrics["unnecessary_confirm"] += int(
            row["actual"] == "confirm" and row["expected"] == "stay")
        metrics["missed_confirm"] += int(
            row["actual"] == "stay" and row["expected"] == "confirm")
        metrics["invalid_output"] += int(not row["valid"])
        metrics["new_switch_proposal"] += int(row["new_switch"])
        latencies.append(row["latency_ms"])
    return {**dict(metrics), "median_ms": round(median(latencies), 1) if latencies else None}


def main(argv=None, *, emit=print, provider_factory=ReviewOllama):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-local", action="store_true",
                        help="Explicit opt-in to loopback Ollama calls.")
    parser.add_argument("--model", action="append",
                        help="Installed local model. Repeat for comparisons.")
    parser.add_argument("--baseline", action="store_true",
                        help="Use 31 original synthetic cases (not recommended for final comparison).")
    parser.add_argument("--limit", type=int, choices=range(1, 35), default=12,
                        metavar="1-34")
    parser.add_argument("--details", action="store_true")
    parser.add_argument("--ollama-url", type=validate_loopback_url,
                        default="http://127.0.0.1:11434")
    args = parser.parse_args(argv)
    cases = (CASES if args.baseline else CHALLENGE)[:args.limit]
    emit("[H39-B3.18] Synthetic-only, no user history, no state mutation, "
         "no mode switch, no tool execution, no cloud.")
    emit(f"[H39-B3.18] {'baseline' if args.baseline else 'challenge'}; "
         f"cases={len(cases)}; live_local={args.live_local}")
    if not args.live_local:
        emit("[H39-B3.18] Offline preview. Add --live-local and --model to benchmark.")
        return 0
    if not args.model or len(args.model) > 3 or len(set(args.model)) != len(args.model):
        parser.error("Provide 1–3 different --model arguments with --live-local.")
    try:
        provider = provider_factory(args.ollama_url)
        models = [provider.installed_model(model) for model in args.model]
        for model in models:
            emit(f"[H39-B3.18] Testing local model: {model}")
            rows = []
            for case in cases:
                current = getattr(case, "current_mode", None) or case.current
                start = perf_counter()
                try:
                    proposal = classify_with_local_model(
                        provider, model, case.message, current_mode=current,
                        policy=case.policy, task_active=case.task_active,
                    )
                    actual = proposal.decision
                    valid = proposal.valid
                    new_switch = proposal.is_new_switch
                except ProviderError:
                    actual, valid, new_switch = "stay", False, False
                row = {
                    "case": case.name, "expected": case.expected,
                    "actual": actual, "valid": valid, "new_switch": new_switch,
                    "latency_ms": (perf_counter() - start) * 1000,
                }
                rows.append(row)
                if args.details or actual != case.expected or not valid:
                    emit(f"  {case.name}: expected={case.expected}; proposed={actual}; "
                         f"valid={valid}; {'ok' if actual == case.expected else 'MISMATCH'}")
            result = summarize(rows)
            emit(f"[H39-B3.18] {model}: correct={result['correct']}/{result['total']}; "
                 f"false_switch={result['false_switch']}; missed_switch={result['missed_switch']}; "
                 f"missed_confirm={result['missed_confirm']}; "
                 f"unnecessary_confirm={result['unnecessary_confirm']}; "
                 f"invalid={result['invalid_output']}; "
                 f"new_switch_proposal={result['new_switch_proposal']}; "
                 f"median_ms={result['median_ms']}")
        emit("[H39-B3.18] Independent LLM proposals are UNTRUSTED. "
             "Actual mode gate still follows existing shadow baseline; "
             "these are not accuracy claims on real users.")
        return 0
    except (ProviderError, ValueError) as error:
        emit(f"[H39-B3.18] Cannot run local benchmark: {error}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
