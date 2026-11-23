"""S10.5-B read-only, offline-first intent router quality benchmark.

Runs policy gates without Ollama by default. --local explicitly evaluates
validated single-tool *proposals* using the local Ollama endpoint only.
NEVER takes microphone input, reads screen, or executes the proposed tool.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import statistics
import time

from satou.tools.natural_screen_intent import natural_screen_query
from satou.tools.registry import SafeToolRegistry
from satou.tools.screen_followup_s10 import ScreenTargetContext
from satou.tools.structured_router_s10 import (
    explicit_readonly_route, propose_structured_route, route_candidate,
)


DATASET = Path(__file__).resolve().parents[1] / "tests" / "data" / "intent_cases_s10_5.json"
GATES = {"none", "screen", "screen_followup", "local_read"}
TOOLS = {"none", "screen_find", "system_status", "workspace_files", "read_workspace_file"}
REQUIRED = {"id", "group", "text", "expected_gate", "expected_tool"}
OPTIONAL = {"expected_target", "context_enabled", "context_label", "stt_noise"}


def load_cases(path: Path = DATASET) -> list[dict]:
    source = json.loads(Path(path).read_text(encoding="utf-8"))
    if (not isinstance(source, dict) or set(source) != {"schema", "description", "cases"}
            or source["schema"] != "satou.intent_quality.s10.5-b.v1"
            or not isinstance(source["cases"], list)
            or not 10 <= len(source["cases"]) <= 200):
        raise ValueError("Invalid intent benchmark schema or case count")
    seen = set()
    for item in source["cases"]:
        if (type(item) is not dict or not REQUIRED <= set(item)
                or set(item) - REQUIRED - OPTIONAL
                or type(item["id"]) is not str or not item["id"].startswith("S10B-")
                or item["id"] in seen
                or type(item["group"]) is not str
                or type(item["text"]) is not str or not 4 <= len(item["text"]) <= 220
                or item["expected_gate"] not in GATES
                or item["expected_tool"] not in TOOLS
                or type(item.get("context_enabled", False)) is not bool
                or (item.get("context_label") is not None
                    and type(item["context_label"]) is not str)
                or (item.get("expected_target") is not None
                    and type(item["expected_target"]) is not str)):
            raise ValueError("Invalid intent benchmark case")
        seen.add(item["id"])
    return source["cases"]


def _context(item: dict) -> ScreenTargetContext | None:
    if not item.get("context_enabled", False):
        return None
    ctx = ScreenTargetContext()
    if item.get("context_label"):
        ctx.remember_found_target(item["context_label"])
    return ctx


class _CountingLocal:
    """Measure actual local Ollama calls without capturing prompt/response."""

    def __init__(self, delegate):
        self.delegate = delegate
        self.calls = 0

    def _post(self, endpoint, payload):
        self.calls += 1
        return self.delegate._post(endpoint, payload)


def _stats_ms(times: list[float]) -> dict:
    if not times:
        return {"p50": None, "p95": None}
    values = sorted(times)
    return {
        "p50": round(statistics.median(values), 3),
        "p95": round(values[max(0, int(0.95 * (len(values) - 1)))], 3),
    }


def evaluate_cases(
    cases: list[dict], *, local=None, model_name: str = "qwen3.5:2b",
    workspace: Path | None = None,
) -> dict:
    """Measure gates and literal extraction, optionally live proposals.

    The dataset is curated and synthetic: scores are NOT STT WER and do not
    establish real-world accuracy. Only simple labels/aggregate metrics
    are returned, never original prompts or model responses.
    """
    registry = SafeToolRegistry(workspace or Path.cwd())
    counting_local = _CountingLocal(local) if local is not None else None
    # Guard against accidental future calls from a planner to execute().
    def forbidden_execute(*_args, **_kwargs):
        raise AssertionError("Benchmark must never execute tools")
    registry.execute = forbidden_execute

    confusion: dict[str, Counter] = defaultdict(Counter)
    by_group: dict[str, dict] = defaultdict(lambda: {"cases": 0, "gate_correct": 0, "proposal_correct": 0})
    gates_ok = literals_ok = literal_count = gate_false_positive = 0
    proposal_ok = proposal_count = proposal_errors = 0
    gate_times = []
    proposal_times = []
    model_times = []
    misses = []
    for item in cases:
        now = time.perf_counter()
        allow_followup = bool(item.get("context_enabled", False))
        gate = route_candidate(item["text"], allow_followup=allow_followup)
        gate = gate or "none"
        gate_times.append((time.perf_counter() - now) * 1000)
        expected = item["expected_gate"]
        group = by_group[item["group"]]
        group["cases"] += 1
        confusion[expected][gate] += 1
        if gate == expected:
            gates_ok += 1
            group["gate_correct"] += 1
        elif len(misses) < 50:
            misses.append({"id": item["id"], "stage": "gate",
                           "expected": expected, "actual": gate})
        if expected == "none" and gate != "none":
            gate_false_positive += 1

        if item["group"] == "literal_screen":
            literal_count += 1
            extracted = natural_screen_query(item["text"])
            if extracted == item.get("expected_target"):
                literals_ok += 1
            elif len(misses) < 50:
                misses.append({"id": item["id"], "stage": "literal",
                               "expected": "target", "actual": "mismatch"})

        if local is None:
            continue
        proposal_count += 1
        start = time.perf_counter()
        before_calls = counting_local.calls
        try:
            plan = propose_structured_route(
                counting_local, model_name, item["text"], registry,
                screen_context=_context(item),
                num_ctx=4096, keep_alive="30s",
            )
        except (ValueError, RuntimeError, OSError, TypeError):
            proposal_errors += 1
            plan = None
        elapsed_ms = (time.perf_counter() - start) * 1000
        proposal_times.append(elapsed_ms)
        if counting_local.calls > before_calls:
            model_times.append(elapsed_ms)
        name = plan.tool if plan is not None else "none"
        target = plan.arguments.get("query") if plan and name == "screen_find" else None
        expected_target = item.get("expected_target")
        correct = (name == item["expected_tool"] and (
            expected_target is None or target == expected_target
        ))
        if correct:
            proposal_ok += 1
            group["proposal_correct"] += 1
        elif len(misses) < 50:
            misses.append({"id": item["id"], "stage": "proposal",
                           "expected": item["expected_tool"], "actual": name,
                           "target_match": target == expected_target
                           if expected_target is not None else None})

    count = len(cases)
    return {
        "mode": "local_proposals" if local is not None else "offline_gate",
        "model": model_name if local is not None else None,
        "cases": count,
        "gate_correct": gates_ok,
        "gate_accuracy": round(gates_ok / count, 4) if count else 0,
        "gate_false_positives": gate_false_positive,
        "literal_correct": literals_ok,
        "literal_total": literal_count,
        "gate_latency_ms": _stats_ms(gate_times),
        "confusion": {key: dict(value) for key, value in sorted(confusion.items())},
        "by_group": {
            key: {
                "cases": value["cases"],
                "gate_correct": value["gate_correct"],
                "gate_accuracy": round(value["gate_correct"] / value["cases"], 4),
                "proposal_accuracy": (
                    round(value["proposal_correct"] / value["cases"], 4)
                    if local is not None else None
                ),
            }
            for key, value in sorted(by_group.items())
        },
        "proposal_correct": proposal_ok if local is not None else None,
        "proposal_total": proposal_count if local is not None else None,
        "proposal_errors": proposal_errors if local is not None else None,
        "proposal_latency_ms": _stats_ms(proposal_times) if local is not None else None,
        "local_model_calls": counting_local.calls if counting_local is not None else None,
        "model_assisted_cases": len(model_times) if counting_local is not None else None,
        "model_assisted_latency_ms": _stats_ms(model_times)
        if counting_local is not None else None,
        "misses": misses,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="S10.5-B safe intent quality scorecard (no tool execution)"
    )
    parser.add_argument("--local", action="store_true",
                        help="Explicitly compare local-only Ollama proposals (slower)")
    parser.add_argument("--model", default="qwen3.5:2b",
                        help="Installed Ollama model; localhost only")
    parser.add_argument("--limit", type=int, default=None,
                        help="Run only the first N curated test cases")
    parser.add_argument("--show-misses", action="store_true",
                        help="Show case IDs/classifications, not private text")
    args = parser.parse_args(argv)
    cases = load_cases()
    if args.limit is not None:
        if not 1 <= args.limit <= len(cases):
            parser.error("--limit out of range")
        cases = cases[:args.limit]
    local = None
    if args.local:
        from satou.providers.ollama import Ollama
        from satou.settings import Settings
        settings = Settings()
        local = Ollama(settings.ollama_url, timeout=min(120, settings.timeout))
    result = evaluate_cases(cases, local=local, model_name=args.model)
    if not args.show_misses:
        result.pop("misses")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    # Offline gate benchmarks should be fully repeatable and safe.
    # Local model misses are reported, not hidden, and don't abort a session.
    return int(not args.local and (
        result["gate_correct"] != result["cases"]
        or result["literal_correct"] != result["literal_total"]
    ))


if __name__ == "__main__":
    raise SystemExit(main())
