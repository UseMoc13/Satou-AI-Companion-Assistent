"""S13-D2D3H9 — read-only comparison of current, H8 and H9 candidate routes.

No LLM, no user memory, no filesystem actions or network requests.
"""
from __future__ import annotations

import argparse
import json

from satou.evaluation.route_shadow_h9 import evaluate_h9_holdout


def make_parser():
    parser = argparse.ArgumentParser(
        description="Synthetic holdout: current S10.3 vs strict H8 vs indirect-aware H9."
    )
    parser.add_argument("--all", action="store_true",
                        help="Show all 53 fictional utterances.")
    parser.add_argument("--errors", action="store_true",
                        help="Show all H9 mismatches, not just changed routes.")
    parser.add_argument("--json", action="store_true",
                        help="Print structured report to standard output only.")
    return parser


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    report = evaluate_h9_holdout()
    if args.json:
        emit(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    emit(f"[H9] OFFLINE EVALUATION: {report['total']} fictional utterances.")
    emit(f"[H9] Current={report['current_matches']}/{report['total']}; "
         f"H8={report['h8_matches']}/{report['total']}; "
         f"H9={report['h9_matches']}/{report['total']}. "
         "Provisional labels ONLY.")
    emit("[H9] Group | current -> H8 -> H9")
    for group, values in report["groups"].items():
        emit(f"  {group}: {values['current_matches']}/{values['total']} -> "
             f"{values['h8_matches']}/{values['total']} -> "
             f"{values['h9_matches']}/{values['total']}")
    emit(f"[H9] H8-to-H9 changed={len(report['changed'])}; "
         f"unresolved H9 mismatches={len(report['h9_errors'])}.")
    seen = report["cases"] if args.all else (
        report["h9_errors"] if args.errors else report["changed"]
    )
    for row in seen:
        emit(f"  {row['id']} [{row['group']}] "
             f"expected={row['expected']!r}; current={row['current']!r}; "
             f"H8={row['h8']!r}; H9={row['h9']!r}")
        if args.all or args.errors:
            emit(f"    {row['message']}")
    emit("[H9] Do NOT use as a production permission gate: "
         "no model calls, tool execution, files changed or approvals.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
