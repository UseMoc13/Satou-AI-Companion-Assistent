"""S13-D2D3H6: offline diagnostic of the frozen synthetic H5 intent set.

This command reads only code-defined fictional messages. It does not
call Ollama, inspect computer state, read user memory, or perform actions.
"""
from __future__ import annotations

import argparse
import json

from satou.evaluation.intent_boundary_audit import audit_boundaries


def make_parser():
    parser = argparse.ArgumentParser(
        description="Offline H5 error taxonomy and action-boundary review."
    )
    parser.add_argument("--json", action="store_true",
                        help="Print machine-readable analysis to stdout only.")
    parser.add_argument("--sentinels", action="store_true",
                        help="Include annotated action, quote, and opt-out examples.")
    parser.add_argument("--all-errors", action="store_true",
                        help="Print all disagreement examples, not only issue totals.")
    return parser


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    report = audit_boundaries()
    if args.json:
        emit(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    emit(f"[H6] READ-ONLY: {report['matches']}/{report['total']} "
         f"match; {report['disagreements']} disagreements.")
    emit("[H6] Breakdown (expected vs actual H4 intent; not end-user accuracy):")
    for kind, count in report["error_buckets"].items():
        emit(f"  {kind}={count}")
    emit(f"[H6] False conversation-help labels: "
         f"{report['predicted_help_not_reference_help']} "
         "examples marked explicit_help despite non-help reference.")
    emit(f"[H6] Action boundary: {report['action_boundary_note']}")
    if args.all_errors:
        emit(f"[H6] {len(report['review_items'])} disagreements to adjudicate:")
        for row in report["review_items"]:
            emit(f"  {row['id']}: {row['error_kind']}; "
                 f"{row['expected']} -> {row['predicted']} | {row['message']}")
            if row["review_note"]:
                emit(f"    Review: {row['review_note']}")
    if args.sentinels:
        emit("[H6] Boundary sentinel examples (including correct labels):")
        for row in report["boundary_sentinels"]:
            emit(f"  {row['id']} [{row['boundary_tag']}]: "
                 f"{row['expected']} -> {row['predicted']} | {row['message']}")
            emit(f"    Review: {row['review_note']}")
    emit("[H6] No model, memory, file writes, prompt replacement, "
         "computer actions or authorization.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
