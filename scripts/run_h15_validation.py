"""S13-D2D3H15 — one command: H14+H15 fast, or full+deep single pass.

The unittest process runs ONCE; the mocked H14 and H15 audit
matrices are independent quick evaluations. No real tools or model.
"""
from __future__ import annotations

import argparse
import json

from scripts.run_h14_validation import validate as validate_h14_family
from scripts.audit_h15_terminal_matrix import evaluate_matrix


def make_parser():
    parser = argparse.ArgumentParser(description="H15 batched runtime approval validation.")
    parser.add_argument("--mode", choices=("fast", "full"), default="fast",
                        help="fast: H14 and H15; full: all regressions exactly once.")
    parser.add_argument("--deep", action="store_true",
                        help="Add historical H7-H13 audit without rerunning tests.")
    parser.add_argument("--json", action="store_true", help="Print a JSON report.")
    parser.add_argument("--timeout", type=int, default=240)
    return parser


def validate_h15(*, mode="fast", deep=False, timeout=240):
    if mode not in ("fast", "full"):
        raise ValueError("Invalid H15 test mode")
    previous = validate_h14_family(
        "h15" if mode == "fast" else "full", deep=deep, timeout=timeout
    )
    try:
        matrix = evaluate_matrix()
        summary = {
            "status": "ok" if matrix["matched"] == matrix["total"] else "mismatch",
            "matched": matrix["matched"], "cases": matrix["total"],
            "mismatches": matrix["mismatches"],
            "policy": matrix["policy"],
        }
    except Exception as exc:
        summary = {"status": "error", "error_type": type(exc).__name__,
                   "message": str(exc)[:250]}
    passed = previous["passed"] and summary["status"] == "ok"
    return {
        "scope": "H15 read-only, mocked runtime integration. No real user consent.",
        "mode": mode, "deep": bool(deep),
        "unit_suite": previous["suite"],
        "h14_matrix": previous["audit"],
        "h15_matrix": summary,
        "historical": previous["history"],
        "passed": passed,
    }


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    report = validate_h15(mode=args.mode, deep=args.deep, timeout=args.timeout)
    if args.json:
        emit(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        suite = report["unit_suite"]
        h14 = report["h14_matrix"]
        h15 = report["h15_matrix"]
        emit(f"[H15] {args.mode.upper()} TESTS: {suite['status']}, "
             f"tests={suite['tests']}, wall={suite['elapsed_seconds']}s.")
        emit(f"[H15] H14 handler audit: {h14['status']} "
             f"{h14.get('matched', '-')}/{h14.get('cases', '-')}.")
        emit(f"[H15] New terminal audit: {h15['status']} "
             f"{h15.get('matched', '-')}/{h15.get('cases', '-')}.")
        if suite["failure_details"]:
            emit("[H15] Last test failure lines:")
            for line in suite["failure_details"]:
                emit(line)
        for section in (h14, h15):
            if section.get("mismatches"):
                for row in section["mismatches"]:
                    emit(f"[H15] AUDIT MISMATCH: {row['id']}")
            if section.get("status") == "error":
                emit(f"[H15] AUDIT ERROR: {section['error_type']}")
        history = report["historical"]
        if history is not None:
            if "error_type" in history:
                emit(f"[H15] Historical audit error: {history['error_type']}")
            else:
                emit(f"[H15] H7-H13 historical no-execution invariants: "
                     f"{history['invariants_passed']}.")
                for row in history["reviews"]:
                    if row["unresolved"]:
                        emit(f"  OPEN HISTORICAL: {row['name']}: "
                             f"{row['unresolved']} provisional mismatches.")
        if h15.get("policy"):
            for note in h15["policy"]["remaining"]:
                emit(f"  OPEN DESIGN: {note}")
        emit(f"[H15] OVERALL: {'PASS' if report['passed'] else 'FAIL'}.")
        emit("[H15] All terminal responses and tool executions were MOCKED.")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
