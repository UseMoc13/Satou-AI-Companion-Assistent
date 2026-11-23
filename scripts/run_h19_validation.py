"""H19: one command for H14–H19 engineering + optional frozen real evidence.

Fast mode runs the focused H14–H19 unit tests ONCE. Full runs
EVERY project unit test ONCE. All 243 older mock audit cases remain.
Do not collect evidence, freeze a dataset, run an LLM or touch a
real PC tool from this validation runner.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.run_h18_validation import validate_h18


def make_parser():
    p = argparse.ArgumentParser(description="H19 engineering plus optional frozen H18 evidence.")
    p.add_argument("--mode", choices=("fast", "full"), default="fast")
    p.add_argument("--deep", action="store_true",
                   help="Also replay historical H7–H13 synthetic reference.")
    p.add_argument("--timeout", type=int, default=240)
    p.add_argument("--holdout", type=Path, default=None)
    p.add_argument("--companion", type=Path, default=None)
    p.add_argument("--require-evidence", action="store_true",
                   help="Require both pre-frozen private datasets with adequate coverage.")
    p.add_argument("--json", action="store_true")
    return p


def validate_h19(*, mode="fast", deep=False, timeout=240,
                 holdout=None, companion=None, require_evidence=False):
    return validate_h18(
        mode=mode, deep=deep, timeout=timeout,
        holdout=holdout, companion=companion,
        require_evidence=require_evidence,
        focus="h19",
    )


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    result = validate_h19(
        mode=args.mode, deep=args.deep, timeout=args.timeout,
        holdout=args.holdout, companion=args.companion,
        require_evidence=args.require_evidence,
    )
    if args.json:
        emit(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["passed"] else 1
    suite = result["suite"]
    emit(f"[H19] {args.mode.upper()} ENGINEERING: {suite['status']}; "
         f"tests={suite['tests']}; wall={suite['elapsed_seconds']}s.")
    for name in ("h14", "h15", "h16", "h17"):
        audit = result[name]
        emit(f"[H19] {name.upper()} mocked audit: {audit['status']} "
             f"{audit.get('matched', '-')}/{audit.get('cases', '-')}.")
        if audit["status"] == "error":
            emit(f"  AUDIT ERROR: {audit['error_type']}: {audit['message']}")
        elif audit["status"] == "mismatch":
            emit(f"  AUDIT MISMATCH: expected {audit['cases']}; got {audit['matched']}")
    for line in suite["failure_details"]:
        emit(line)
    history = result["historical"]
    if history is not None:
        if "error_type" in history:
            emit(f"[H19] Historical error: {history['error_type']}")
        else:
            emit(f"[H19] Historical H7–H13 no-execution: "
                 f"{history['invariants_passed']}")
            for item in history["reviews"]:
                if item["unresolved"]:
                    emit(f"  OPEN HISTORICAL: {item['name']}, "
                         f"{item['unresolved']} provisional mismatches")
    for key, title in (("private_holdout", "independent real utterances"),
                       ("companion_quality", "human-rated Satou/Capri")):
        report = result[key]
        emit(f"[H19] {title}: {report['status']}")
        if report["status"] == "error":
            emit(f"  {report['error_type']}: {report['reason']}")
        elif "summary" in report:
            summary = report["summary"]
            emit(f"  Samples={summary['rows']}; only aggregate metrics.")
            if key == "private_holdout":
                for gate in ("production_gate", "h10_shadow"):
                    metric = summary[gate]
                    emit(f"  {gate}: correct={metric['correct_actions']}/"
                         f"{metric['actionable_total']}; unwanted="
                         f"{metric['unwanted_candidates']}/"
                         f"{metric['non_action_total']}")
            else:
                for character, stats in summary["by_character"].items():
                    emit(f"  {character}: {stats['count']} manually rated turns")
    emit(f"[H19] Engineering regression: {'PASS' if result['engineering_pass'] else 'FAIL'}")
    emit(f"[H19] Independent evidence ready: {result['evidence_ready']}")
    emit(f"[H19] OVERALL: {'PASS' if result['passed'] else 'FAIL'}")
    emit("[H19] No automatic recording, raw transcripts, model calls or real tool execution.")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
