"""Explicit synthetic local inference; close Satou before running."""
import argparse
import json
import sys
from satou.core.model_benchmark_s12 import (
    BenchmarkClient, BenchmarkError, CANDIDATES, DEFAULT_MODELS, CASES, run_benchmark,
)
from satou.core.model_inventory import InventoryError


def main():
    p = argparse.ArgumentParser(description="S12-C1 isolated synthetic text benchmark")
    p.add_argument("--run", action="store_true", help="Explicitly allow local model load/inference/unload")
    p.add_argument("--model", action="append", choices=CANDIDATES)
    p.add_argument("--repeats", type=int, choices=(1, 2), default=1)
    args = p.parse_args()
    models = args.model or list(DEFAULT_MODELS)
    if not args.run:
        print("Plan only. Close Satou, ensure ollama ps is empty, then add --run.")
        print("Models:", ", ".join(models))
        print("Cases per model:", len(CASES) * args.repeats)
        print("Only synthetic prompts; no memory, tools, screenshot or cloud provider.")
        return 0
    try:
        from satou.settings import Settings
        client = BenchmarkClient(Settings().ollama_url)
        report = run_benchmark(client, models, args.repeats,
            progress=lambda model, case: print(f"[S12-C1] {model} | {case}", file=sys.stderr, flush=True))
    except (BenchmarkError, InventoryError) as exc:
        print("Benchmark stopped:", str(exc), file=sys.stderr)
        return 1
    except (ValueError, TypeError):
        print("Benchmark stopped: invalid_settings_or_response", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Benchmark interrupted; check ollama ps before retry.", file=sys.stderr)
        return 130
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
