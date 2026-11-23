"""S13-D2D3H18 — ONE test pass + old mocks + optional PRIVATE holdouts.

Without --holdout, this only certifies engineering regression / mock
expectations, NEVER real-utterance effectiveness. Optional datasets
are read ONLY when explicitly requested and MUST be pre-frozen.
No genuine tool, LLM, mic or screen access from audits or tests.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.run_h14_validation import validate as family_validation
from scripts.run_h16_validation import _audit
from scripts.audit_h15_terminal_matrix import evaluate_matrix as h15_matrix
from scripts.audit_h16_file_provenance import evaluate_matrix as h16_matrix
from scripts.audit_terminal_owner_h17 import evaluate_matrix as h17_matrix


def make_parser():
    p = argparse.ArgumentParser(description="H18 one-pass tests and optional private evidence.")
    p.add_argument("--mode", choices=("fast", "full"), default="fast")
    p.add_argument("--deep", action="store_true",
                   help="Include H7–H13 synthetic retrospective without rerunning tests.")
    p.add_argument("--timeout", type=int, default=240)
    p.add_argument("--holdout", type=Path, default=None,
                   help="Explicit path to pre-frozen independent private JSONL.")
    p.add_argument("--companion", type=Path, default=None,
                   help="Explicit path to pre-frozen human-rated companion JSONL.")
    p.add_argument("--require-evidence", action="store_true",
                   help="Fail when private holdout or manual companion ratings are missing/too few.")
    p.add_argument("--json", action="store_true")
    return p


def _private_report(path, evaluator):
    if path is None:
        return {"status": "not_provided",
                "reason": "Private data not supplied; no effectiveness claims"}
    try:
        raw = evaluator(path)
        eligible = (raw["coverage"].get("sufficient_for_first_review")
                    if "sufficient_for_first_review" in raw["coverage"]
                    else raw["coverage"]["sufficient"])
        return {
            "status": "initial_review_ready" if eligible else "needs_more_samples",
            "summary": raw,
        }
    except (OSError, ValueError) as exc:
        return {
            "status": "error",
            "error_type": type(exc).__name__,
            "reason": str(exc)[:200],
        }


def validate_h18(*, mode="fast", deep=False, timeout=240,
                 holdout=None, companion=None, require_evidence=False,
                 focus="h18"):
    if mode not in ("fast", "full") or focus not in ("h18", "h19", "h20", "h21"):
        raise ValueError("Invalid test mode or focus")
    # Exactly ONE unittest subprocess; never run fast before full.
    old = family_validation(
        focus if mode == "fast" else "full", deep=deep, timeout=timeout,
    )
    h15 = _audit(h15_matrix)
    h16 = _audit(h16_matrix)
    h17 = _audit(h17_matrix)
    from satou.evaluation.private_holdout_h18 import evaluate_private_holdout
    from satou.evaluation.companion_review_h18 import evaluate_companion_reviews
    data = _private_report(holdout, evaluate_private_holdout)
    quality = _private_report(companion, evaluate_companion_reviews)
    # Missing private data isn't a software regression; invalid or
    # edited-after-freeze data IS a failed requested evaluation.
    evidence_valid = (
        data["status"] != "error" and quality["status"] != "error"
    )
    required_ready = (
        data["status"] == "initial_review_ready"
        and quality["status"] == "initial_review_ready"
    )
    software_ok = old["passed"] and all(
        x["status"] == "ok" for x in (h15, h16, h17)
    )
    return {
        "scope": (
            "One-pass engineering tests plus optional user-labeled "
            "frozen local evidence; NOT real execution or consent certification."
        ),
        "mode": mode, "deep": bool(deep),
        "suite": old["suite"],
        "h14": old["audit"], "h15": h15, "h16": h16, "h17": h17,
        "historical": old["history"],
        "private_holdout": data,
        "companion_quality": quality,
        "engineering_pass": software_ok,
        "evidence_ready": required_ready,
        "passed": bool(software_ok and evidence_valid and
                       (not require_evidence or required_ready)),
    }


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    result = validate_h18(
        mode=args.mode, deep=args.deep, timeout=args.timeout,
        holdout=args.holdout, companion=args.companion,
        require_evidence=args.require_evidence,
    )
    if args.json:
        emit(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        suite = result["suite"]
        emit(f"[H18] {args.mode.upper()} TESTS: {suite['status']}; "
             f"tests={suite['tests']}; wall={suite['elapsed_seconds']}s.")
        for name in ("h14", "h15", "h16", "h17"):
            audit = result[name]
            emit(f"[H18] {name.upper()} mocked audit: {audit['status']} "
                 f"{audit.get('matched', '-')}/{audit.get('cases', '-')}.")
            if audit["status"] == "error":
                emit(f"  ERROR: {audit['error_type']}: {audit['message']}")
            if audit["status"] == "mismatch":
                emit(f"  MISMATCH: {audit['matched']} of {audit['cases']}")
        for line in suite["failure_details"]:
            emit(line)
        history = result["historical"]
        if history is not None:
            if "error_type" in history:
                emit(f"[H18] Historical replay error: {history['error_type']}")
            else:
                emit(f"[H18] H7–H13 fictional no-execution invariants: "
                     f"{history['invariants_passed']}")
                for row in history["reviews"]:
                    if row["unresolved"]:
                        emit(f"  OPEN HISTORICAL: {row['name']}, "
                             f"{row['unresolved']} provisional mismatches.")
        for label, key in (("Independent private utterances", "private_holdout"),
                           ("Human companion quality", "companion_quality")):
            evidence = result[key]
            emit(f"[H18] {label}: {evidence['status']}")
            if evidence["status"] == "error":
                emit(f"  {evidence['error_type']}: {evidence['reason']}")
            elif "summary" in evidence:
                summary = evidence["summary"]
                emit(f"  Samples={summary['rows']}; fingerprint={summary['fingerprint'] if 'fingerprint' in summary else summary['sha256'][:12]}")
                if key == "private_holdout":
                    for gate in ("production_gate", "h10_shadow"):
                        scores = summary[gate]
                        emit(f"  {gate}: correct={scores['correct_actions']}/"
                             f"{scores['actionable_total']}, unwanted="
                             f"{scores['unwanted_candidates']}/"
                             f"{scores['non_action_total']}.")
        emit(f"[H18] Engineering regression: {'PASS' if result['engineering_pass'] else 'FAIL'}")
        emit(f"[H18] Independent evidence sufficient for initial review: "
             f"{result['evidence_ready']}.")
        emit(f"[H18] OVERALL: {'PASS' if result['passed'] else 'FAIL'}")
        emit("[H18] No private transcript contents or live computer operations printed.")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
