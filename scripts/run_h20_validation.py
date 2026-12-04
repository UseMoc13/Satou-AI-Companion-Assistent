"""H20: H14–H20 one-process engineering + optional frozen intent triage.

No real PC tools, microphone, LLM, screens or autonomous actions.
An offline error audit never demonstrates authorization security
or real-world accuracy; AI-synthetic labels remain provisional.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.run_h18_validation import validate_h18
from satou.evaluation.intent_failure_audit_h20 import audit_frozen_holdout


def make_parser():
    p = argparse.ArgumentParser(description="H20 one-pass regression and offline intent error triage.")
    p.add_argument("--mode", choices=("fast", "full"), default="fast")
    p.add_argument("--deep", action="store_true",
                   help="Replay H7–H13 history without rerunning the tests.")
    p.add_argument("--timeout", type=int, default=240)
    p.add_argument("--input", type=Path, default=None,
                   help="A previously frozen H18-format holdout (synthetic or real).")
    p.add_argument("--json", action="store_true")
    return p


def validate_h20(*, mode="fast", deep=False, timeout=240, input=None):
    inherited = validate_h18(mode=mode, deep=deep, timeout=timeout, focus="h20")
    if input is None:
        triage = {"status": "not_provided",
                  "reason": "Pass --input to review a frozen labeled dataset."}
    else:
        try:
            triage = {
                "status": "analyzed_without_execution",
                "summary": audit_frozen_holdout(input),
            }
        except (OSError, ValueError, TypeError) as exc:
            triage = {"status": "error", "error_type": type(exc).__name__,
                      "reason": str(exc)[:180]}
    inherited["h20_intent_triage"] = triage
    inherited["scope"] = ("H20 offline engineering and optional frozen candidate "
                          "error analysis; never tool authorization.")
    inherited["passed"] = inherited["passed"] and triage["status"] != "error"
    return inherited


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    report = validate_h20(mode=args.mode, deep=args.deep,
                          timeout=args.timeout, input=args.input)
    if args.json:
        emit(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["passed"] else 1
    suite = report["suite"]
    emit(f"[H20] {args.mode.upper()} ENGINEERING: {suite['status']}; "
         f"tests={suite['tests']}; wall={suite['elapsed_seconds']}s.")
    for name in ("h14", "h15", "h16", "h17"):
        row = report[name]
        emit(f"[H20] {name.upper()} mocked audit: {row['status']} "
             f"{row.get('matched', '-')}/{row.get('cases', '-')}.")
        if row["status"] == "error":
            emit(f"  AUDIT ERROR: {row['error_type']}: {row['message']}")
    for line in suite["failure_details"]:
        emit(line)
    history = report.get("historical")
    if history is not None:
        if "error_type" in history:
            emit(f"[H20] Historical replay error: {history['error_type']}")
        else:
            emit(f"[H20] H7–H13 fictional no-execution: "
                 f"{history['invariants_passed']}")
            for item in history["reviews"]:
                if item["unresolved"]:
                    emit(f"  OPEN HISTORICAL: {item['name']} "
                         f"({item['unresolved']} provisional mismatches)")
    triage = report["h20_intent_triage"]
    emit(f"[H20] Frozen intent failure audit: {triage['status']}")
    if triage["status"] == "error":
        emit(f"  {triage['error_type']}: {triage['reason']}")
    if "summary" in triage:
        summary = triage["summary"]
        emit(f"  Dataset={summary['dataset_origin']}; rows={summary['count']}")
        for name in ("production", "h10_shadow"):
            metric = summary[name]
            emit(f"  {name}: correct={metric['correct_actions']}, "
                 f"missed={metric['missed_actions']}, "
                 f"unwanted={metric['unwanted_candidates']}, "
                 f"wrong={metric['wrong_actions']}")
        emit(f"  S10/H10 differences={len(summary['gate_disagreements'])}")
    emit(f"[H20] OVERALL ENGINEERING: {'PASS' if report['passed'] else 'FAIL'}")
    emit("[H20] Synthetic testing is NOT independent real-world accuracy evidence.")
    emit("[H20] NO real tool, mic, LLM, screen, or user consent collected.")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
