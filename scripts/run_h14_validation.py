"""S13-D2D3H14 — fast, batched validation from ONE command.

Usage (from project root):
  python -m scripts.run_h14_validation                  # ~46 H14 tests + audit
  python -m scripts.run_h14_validation --mode full      # all tests once + audit
  python -m scripts.run_h14_validation --mode full --json

All suites are subprocesses, stdout/stderr captured instead of flooding
the terminal. This orchestrator does NOT modify production. Tests use mocks.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time


_TESTS = {
    "fast": "test_h14_*.py",
    "full": "test_*.py",
}
_TEST_SUMMARY = re.compile(r"Ran\s+(\d+)\s+tests?\s+in\s+([0-9.]+)s")
_LINE_LIMIT = 100


def run_suite(mode: str, *, timeout: int = 240) -> dict:
    """Run one selected unittest discover process, not repeated module runs."""
    if mode not in _TESTS:
        raise ValueError("Unknown test mode")
    if type(timeout) is not int or not 1 <= timeout <= 900:
        raise ValueError("Invalid timeout")
    cmd = [
        sys.executable, "-m", "unittest", "discover", "-s", "tests",
        "-p", _TESTS[mode], "-q",
    ]
    started = time.monotonic()
    try:
        completed = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired as exc:
        return {
            "mode": mode, "status": "timeout", "returncode": None,
            "tests": None, "elapsed_seconds": round(time.monotonic()-started, 3),
            "failure_details": [f"Exceeded configured {timeout}s limit"],
        }
    output = (completed.stdout or "") + "\n" + (completed.stderr or "")
    matches = list(_TEST_SUMMARY.finditer(output))
    count = int(matches[-1].group(1)) if matches else None
    success = (
        completed.returncode == 0
        and matches
        and re.search(r"(?m)^OK(?:\s*\(skipped=\d+\))?\s*$", output)
    )
    # On success, do not echo huge console transcripts (including synthetic
    # filenames, captured mic messages or OCR warnings) into user-visible logs.
    failure_details = [] if success else output.splitlines()[-_LINE_LIMIT:]
    return {
        "mode": mode, "status": "ok" if success else "failed",
        "returncode": completed.returncode,
        "tests": count,
        "elapsed_seconds": round(time.monotonic()-started, 3),
        "failure_details": failure_details,
    }


def validate(mode="fast", *, timeout=240) -> dict:
    """One suite + one independent audit. Never runs real tools here."""
    suite = run_suite(mode, timeout=timeout)
    from scripts.audit_h14_runtime_boundaries import audit_runtime_matrix
    try:
        audit = audit_runtime_matrix()
        audit_summary = {
            "status": "ok" if audit["matched"] == audit["total_cases"] else "mismatch",
            "matched": audit["matched"], "cases": audit["total_cases"],
            "findings": audit["findings"], "mismatches": audit["mismatches"],
        }
    except Exception as exc:
        audit_summary = {
            "status": "error",
            "error_type": type(exc).__name__,
            "message": str(exc)[:250],
        }
    return {
        "scope": "Mocked H14 audit and tests. Not production authorization certification.",
        "suite": suite,
        "audit": audit_summary,
        "passed": suite["status"] == "ok" and audit_summary["status"] == "ok",
    }


def make_parser():
    parser = argparse.ArgumentParser(description="H14 batched tests and audit summary.")
    parser.add_argument("--mode", choices=tuple(_TESTS), default="fast",
                        help="fast: H14 only, full: 1 complete regression.")
    parser.add_argument("--timeout", type=int, default=240,
                        help="Seconds allowed for unittest subprocess.")
    parser.add_argument("--json", action="store_true",
                        help="Print one machine-readable report.")
    return parser


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    report = validate(args.mode, timeout=args.timeout)
    if args.json:
        emit(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        suite = report["suite"]
        audit = report["audit"]
        emit(f"[H14] {suite['mode'].upper()} SUITE: {suite['status']}; "
             f"tests={suite['tests']}; wall={suite['elapsed_seconds']}s.")
        emit(f"[H14] REAL-HANDLER MOCK AUDIT: {audit['status']}; "
             f"matched={audit.get('matched', '-')}/{audit.get('cases', '-')}.")
        for item in audit.get("findings", []):
            emit(f"  REVIEW: {item['id']} — {item['detail']}")
        if suite["failure_details"]:
            emit("[H14] Failure details (last 100 lines):")
            for line in suite["failure_details"]:
                emit(line)
        if audit.get("mismatches"):
            emit("[H14] Matrix mismatches:")
            for row in audit["mismatches"]:
                emit(f"  {row['id']}: expected={row['expected_calls']} "
                     f"actual={row['observed_calls']}")
        if audit.get("status") == "error":
            emit(f"[H14] Audit error: {audit['error_type']}: {audit['message']}")
        emit(f"[H14] Overall validation: {'PASS' if report['passed'] else 'FAIL'}.")
        emit("[H14] Runtime inputs and tool results are MOCKED; "
             "no real desktop operations performed.")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
