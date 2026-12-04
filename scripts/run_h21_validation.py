"""One fast/full test pass and offline H21 candidate comparisons."""
from __future__ import annotations

import argparse
import json

from satou.evaluation.intent_audit_h21 import compare_challenge, compare_h20_synthetic, compare_historical
from scripts.run_h18_validation import validate_h18


def validate_h21(*, mode="fast", deep=False, timeout=240, h20_synthetic=False) -> dict:
    report = validate_h18(mode=mode, deep=deep, timeout=timeout, focus="h21")
    report["scope"] = "Offline intent comparisons and mocked regression validation"
    report["historical_intent_comparison"] = compare_historical()
    report["h21_synthetic_challenge"] = compare_challenge()
    synthetic = {"status": "not_requested"}
    if h20_synthetic:
        try:
            synthetic = {"status": "compared", "summary": compare_h20_synthetic()}
        except FileNotFoundError:
            synthetic = {"status": "error", "reason": "H20 synthetic fixture is missing"}
        except (OSError, ValueError):
            synthetic = {"status": "error", "reason": "H20 synthetic fixture or freeze manifest is invalid"}
    report["h20_synthetic"] = synthetic
    report["passed"] = report["passed"] and synthetic["status"] != "error"
    return report


def main(argv=None, *, emit=print) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("fast", "full"), default="fast")
    parser.add_argument("--deep", action="store_true", help="Replay historical H7–H13 invariants.")
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--h20-synthetic", action="store_true",
                        help="Compare the original frozen synthetic fixture at its documented path.")
    parser.add_argument("--json", action="store_true", help="Include diagnostics by case ID.")
    args = parser.parse_args(argv)
    report = validate_h21(mode=args.mode, deep=args.deep, timeout=args.timeout,
                          h20_synthetic=args.h20_synthetic)
    if args.json:
        # ASCII JSON works with redirected Windows consoles and preserves IDs.
        emit(json.dumps(report, indent=2))
        return 0 if report["passed"] else 1

    suite = report["suite"]
    emit(f"[H21] {args.mode.upper()} {suite['status']}; tests={suite['tests']}; "
         f"skipped={suite['skipped']}; wall={suite['elapsed_seconds']}s")
    for line in suite["failure_details"]:
        emit(line)
    for name in ("h14", "h15", "h16", "h17"):
        audit = report[name]
        emit(f"[H21] {name.upper()} mock audit: {audit['status']} "
             f"{audit.get('matched', '-')}/{audit.get('cases', '-')}")
    if args.deep:
        emit(f"[H21] H7-H13 no-execution invariants: {report['historical']['invariants_passed']}")

    synthetic = report["h20_synthetic"]
    emit(f"[H21] H20 synthetic: {synthetic['status']}")
    if synthetic["status"] == "error":
        emit(synthetic["reason"])
    comparisons = dict(report["historical_intent_comparison"])
    comparisons["h21 challenge"] = report["h21_synthetic_challenge"]
    if synthetic["status"] == "compared":
        comparisons["h20"] = synthetic["summary"]
    for name, comparison in comparisons.items():
        emit(f"[H21] {name.upper()} synthetic comparison, rows={comparison['count']}")
        for gate in ("s10", "h21"):
            numbers = ", ".join(f"{k}={v}" for k, v in comparison[gate].items())
            emit(f"  {gate}: {numbers}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
