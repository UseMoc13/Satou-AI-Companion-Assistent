"""S13-D2D3H17: single-pass fast/full test suite + four mocked audits.

'fast' runs H14–H17 test modules ONCE; 'full' runs all project tests
ONCE. 'deep' replays historical synthetic review without rerunning
any unittest suite. All four audit matrices are mock-only. This is
NOT approval authentication or real PC action security certification.
"""
from __future__ import annotations

import argparse
import json

from scripts.run_h14_validation import validate as validate_family
from scripts.run_h16_validation import _audit
from scripts.audit_h15_terminal_matrix import evaluate_matrix as h15_matrix
from scripts.audit_h16_file_provenance import evaluate_matrix as h16_matrix
from scripts.audit_terminal_owner_h17 import evaluate_matrix as h17_matrix


def make_parser():
    p = argparse.ArgumentParser(description="H17 one-pass mocked runtime evaluation.")
    p.add_argument("--mode", choices=("fast", "full"), default="fast")
    p.add_argument("--deep", action="store_true",
                   help="Also show historical H7-H13 synthetic errors and invariants.")
    p.add_argument("--timeout", type=int, default=240)
    p.add_argument("--json", action="store_true")
    return p


def validate_h17(*, mode="fast", deep=False, timeout=240):
    if mode not in ("fast", "full"):
        raise ValueError("Invalid H17 mode")
    family = validate_family(
        "h17" if mode == "fast" else "full", deep=deep, timeout=timeout,
    )
    h15 = _audit(h15_matrix)
    h16 = _audit(h16_matrix)
    h17 = _audit(h17_matrix)
    # Only a valid, entirely matched audit can pass. Reused historical
    # provisional mismatches are kept visible, not relabelled as successes.
    passed = family["passed"] and all(
        x["status"] == "ok" for x in (h15, h16, h17)
    )
    return {
        "scope": "MOCKS ONLY; owner thread is not authenticated user identity.",
        "mode": mode, "deep": bool(deep), "suite": family["suite"],
        "h14": family["audit"], "h15": h15, "h16": h16, "h17": h17,
        "historical": family["history"], "passed": passed,
    }


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    report = validate_h17(
        mode=args.mode, deep=args.deep, timeout=args.timeout,
    )
    if args.json:
        emit(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        suite = report["suite"]
        emit(f"[H17] {args.mode.upper()} TESTS: {suite['status']}, "
             f"tests={suite['tests']}, wall={suite['elapsed_seconds']}s.")
        for name in ("h14", "h15", "h16", "h17"):
            item = report[name]
            emit(f"[H17] {name.upper()} mocked audit: {item['status']} "
                 f"{item.get('matched', '-')}/{item.get('cases', '-')}.")
            if item["status"] == "error":
                emit(f"  ERROR: {item['error_type']}: {item['message']}")
            if item["status"] == "mismatch":
                emit(f"  MISMATCH: expected {item['cases']} "
                     f"matches, got {item['matched']}")
        for line in suite["failure_details"]:
            emit(line)
        history = report["historical"]
        if history is not None:
            if "error_type" in history:
                emit(f"[H17] Historical replay error: {history['error_type']}")
            else:
                emit(f"[H17] H7–H13 no-execution invariants: "
                     f"{history['invariants_passed']}.")
                for row in history["reviews"]:
                    if row["unresolved"] > 0:
                        emit(f"  OPEN HISTORICAL: {row['name']} "
                             f"({row['unresolved']} provisional mismatches).")
        emit(f"[H17] OVERALL: {'PASS' if report['passed'] else 'FAIL'}")
        emit("[H17] Open: genuine user identity, real single-use runtime "
             "integration and independent natural-utterance holdout.")
        emit("[H17] No real computer action, LLM call, microphone or user approval.")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
