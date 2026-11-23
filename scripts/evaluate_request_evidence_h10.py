"""S13-D2D3H10 — offline tri-state request evidence evaluation.

Candidate does not mean consent. 'Abstain' means do not propose a
tool; it is not an automatic instruction to ask the user a question.
"""
from __future__ import annotations

import argparse
import json

from satou.evaluation.route_evidence_h10 import evaluate_evidence_review
from satou.evaluation.route_shadow_h9 import HOLDOUT, evaluate_request_evidence


def make_parser():
    parser = argparse.ArgumentParser(
        description="Offline, evaluation-only tri-state request/mention review."
    )
    parser.add_argument("--all", action="store_true",
                        help="Show all new synthetic utterances.")
    parser.add_argument("--errors", action="store_true",
                        help="Show only mismatches against provisional reference labels.")
    parser.add_argument("--json", action="store_true",
                        help="Print one JSON document to stdout.")
    return parser


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    report = evaluate_evidence_review()
    if args.json:
        emit(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    emit(f"[H10] OFFLINE, EVALUATION ONLY | "
         f"{report['matches']}/{report['total']} provisional dispositions matched.")
    emit("[H10] Candidate is NOT a tool permission. Abstention does NOT execute.")
    for key, item in report["groups"].items():
        emit(f"  {key}: match {item['match']}/{item['total']}, "
             f"candidate={item['candidate']}, abstain={item['abstain']}, "
             f"no_route={item['no_route']}")
    emit(f"[H10] Mismatches: {len(report['mismatches'])}.")
    rows = report["cases"] if args.all else report["mismatches"]
    if not args.errors and not args.all:
        emit("[H10] Showing mismatches only (use --all for complete review).")
    for row in rows:
        emit(f"  {row['id']} [{row['group']}] {row['expected']} -> "
             f"{row['actual']} | route={row['candidate_route']!r} "
             f"reason={row['reason']}")
        if args.all or args.errors:
            emit(f"    {row['message']}")
    emit("[H10] No file changes, model calls, action proposals or consent. "
         "The production router remains untouched.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
