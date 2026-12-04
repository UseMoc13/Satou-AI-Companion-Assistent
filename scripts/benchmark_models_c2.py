"""Explicit C2 model experiments. stdout JSON; stderr progress."""
import argparse
import json
import sys
from satou.core.model_benchmark_s12 import BenchmarkError, CANDIDATES
from satou.core.model_inventory import InventoryError
from satou.core.model_benchmark_s12_c2 import (
    ExtendedClient, DEFAULT_MODELS, PROFILES, cases_for, run_extended,
)


def main():
    p = argparse.ArgumentParser(description="S12-C2 paired local text experiments")
    p.add_argument("--run", action="store_true")
    p.add_argument("--model", action="append", choices=CANDIDATES)
    p.add_argument("--profile", action="append", choices=PROFILES)
    args = p.parse_args()
    models = args.model or list(DEFAULT_MODELS)
    profiles = args.profile or ["direct"]
    if not args.run:
        print("Plan only. Close Satou and other Ollama clients; ollama ps must be empty.")
        print("Models:", ", ".join(models))
        for profile in profiles:
            print(profile, "cases per supported model:", len(cases_for(profile)))
        return 0
    try:
        from satou.settings import Settings
        report = run_extended(ExtendedClient(Settings().ollama_url), models, profiles,
            progress=lambda m, p, c: print(f"[S12-C2] {m} | {p} | {c}", file=sys.stderr, flush=True))
    except (BenchmarkError, InventoryError) as exc:
        print("Benchmark stopped:", str(exc), file=sys.stderr)
        return 1
    except (ValueError, TypeError):
        print("Benchmark stopped: invalid_settings_or_response", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Benchmark interrupted; check ollama ps.", file=sys.stderr)
        return 130
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
