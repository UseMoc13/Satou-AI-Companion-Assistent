"""S13-D2D3H16: one-command H14-H16 fast/full + three safety matrices.

The test suite is spawned exactly ONCE. All audit inputs, model
outputs and execution effects are synthetic/mock-only. A successful
report is not a real-world user intent accuracy or consent proof.
"""
from __future__ import annotations

import argparse
import json

from scripts.run_h14_validation import validate as validate_family
from scripts.audit_h15_terminal_matrix import evaluate_matrix as terminal_matrix
from scripts.audit_h16_file_provenance import evaluate_matrix as provenance_matrix


def make_parser():
    parser = argparse.ArgumentParser(description="H16 fast/full batched safety evaluation.")
    parser.add_argument("--mode", choices=("fast", "full"), default="fast")
    parser.add_argument("--deep", action="store_true",
                        help="Also audit H7-H13 historical synthetic cases.")
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--json", action="store_true", help="One JSON report.")
    return parser


def _audit(fn):
    try:
        result = fn()
        matched = result.get("matches", result.get("matched"))
        total = result.get("total")
        if (type(matched) is not int or type(total) is not int
                or total < 1 or not 0 <= matched <= total):
            raise ValueError("Invalid audit summary")
        return {
            "status": "ok" if matched == total else "mismatch",
            "matched": matched,
            "cases": total,
            "unexpected_allowed": len(result.get("unexpected_allowed", [])),
            "unexpected_blocked": len(result.get("unexpected_blocked", [])),
            "warning": result.get("warning", ""),
        }
    except Exception as exc:
        return {
            "status": "error", "error_type": type(exc).__name__,
            "message": str(exc)[:250],
        }


def validate_h16(*, mode="fast", deep=False, timeout=240):
    if mode not in ("fast", "full"):
        raise ValueError("Invalid H16 test mode")
    earlier = validate_family(
        "h16" if mode == "fast" else "full",
        deep=deep, timeout=timeout,
    )
    h15 = _audit(terminal_matrix)
    h16 = _audit(provenance_matrix)
    # H15 uses 'matched' while H16 uses 'matches': both validated above.
    passed = (earlier["passed"] and h15["status"] == "ok"
              and h16["status"] == "ok")
    return {
        "scope": "Real CLI/VoiceEngine paths under mock, opt-in provenance feature off by default.",
        "mode": mode,
        "deep": bool(deep),
        "suite": earlier["suite"],
        "h14": earlier["audit"],
        "h15": h15,
        "h16": h16,
        "historical": earlier["history"],
        "passed": passed,
    }


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    report = validate_h16(mode=args.mode, deep=args.deep, timeout=args.timeout)
    if args.json:
        emit(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        suite = report["suite"]
        emit(f"[H16] {args.mode.upper()} UNIT TESTS: {suite['status']}; "
             f"tests={suite['tests']}, wall={suite['elapsed_seconds']}s.")
        for name in ("h14", "h15", "h16"):
            data = report[name]
            emit(f"[H16] {name.upper()} matrix: {data['status']} "
                 f"{data.get('matched', '-')}/{data.get('cases', '-')}.")
            if data["status"] == "error":
                emit(f"  {data['error_type']}: {data['message']}")
            if data["status"] == "mismatch":
                emit(f"  Unexpected allowed={data.get('unexpected_allowed', 0)}, "
                     f"blocked={data.get('unexpected_blocked', 0)}")
        if suite["failure_details"]:
            emit("[H16] Last unittest failure lines:")
            for line in suite["failure_details"]:
                emit(line)
        if report["historical"] is not None:
            historical = report["historical"]
            if "error_type" in historical:
                emit(f"[H16] Historical audit error: {historical['error_type']}")
            else:
                emit(f"[H16] Historical H7-H13 no-execution invariants: "
                     f"{historical['invariants_passed']}.")
                for case in historical["reviews"]:
                    if case["unresolved"]:
                        emit(f"  OPEN (provisional): {case['name']}, "
                             f"{case['unresolved']} mismatches")
        emit("[H16] OPEN: real approval origin, one-time production tickets, "
             "and independently annotated natural user intents.")
        emit(f"[H16] OVERALL: {'PASS' if report['passed'] else 'FAIL'}")
        emit("[H16] No genuine device, file, UI, mic, model, or action accessed by audits.")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
