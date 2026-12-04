"""Compact offline benchmark reports, compatible with Windows PowerShell 5.1.

No network, model calls or desktop actions. Use module arguments rather than
inline Python with nested quotes in a native PowerShell command.
"""
from __future__ import annotations
import argparse
import json


def summarize(report, kind):
    """Return a fresh compact report without changing the original."""
    if kind == "development":
        return {**report, "rules": {k: v for k, v in report["rules"].items() if k != "results"},
                "retrieval": [{k: v for k, v in row.items() if k != "results"}
                              for row in report["retrieval"]]}
    if kind == "evaluation":
        return {k: v for k, v in report.items() if k != "results"}
    raise ValueError("unknown_report")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("development", "evaluation"))
    args = parser.parse_args()
    if args.kind == "development":
        from satou.tools.ciae_retrieval_benchmark_h40 import compare
        report = compare()
    else:
        from satou.tools.ciae_eval_runner_h40 import evaluate
        report = evaluate()
    print(json.dumps(summarize(report, args.kind), ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
