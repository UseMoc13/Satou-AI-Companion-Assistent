"""S13-D2D3H11: print evaluation-only intent -> proposal review stages.

This script deliberately contains NO approval input and no execute path.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter

from satou.evaluation.route_evidence_h10 import REVIEW_CASES
from satou.evaluation.typed_action_contract_h11 import assess_action_request


def make_parser():
    parser = argparse.ArgumentParser(
        description="Read-only review of typed intent/proposal stages (not authorization).")
    parser.add_argument("--all", action="store_true",
                        help="Print all fictional input stage decisions.")
    parser.add_argument("--json", action="store_true",
                        help="Emit exactly one JSON document to stdout.")
    return parser


def compile_audit():
    cases = []
    for case in REVIEW_CASES:
        review = assess_action_request(case.text)
        cases.append({
            "id": case.code,
            "group": case.group,
            "text": case.text,
            "intent": review.intent.status,
            "route": review.intent.route,
            "next_step": review.next_step,
            "proposal_tool": review.proposal.tool if review.proposal else None,
            "approval": review.authorization,
            "execution": review.execution,
        })
    counts = dict(sorted(Counter(x["next_step"] for x in cases).items()))
    assert all(x["approval"] == "not_granted" and
               x["execution"] == "not_performed" for x in cases)
    return {
        "scope": "H10 synthetic reference only. No authorization or action performed.",
        "total": len(cases), "stages": counts, "cases": cases,
    }


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    data = compile_audit()
    if args.json:
        emit(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    emit(f"[H11] OFFLINE contract review: {data['total']} fictional turns.")
    for stage, count in data["stages"].items():
        emit(f"  {stage}: {count}")
    emit("[H11] Every record: authorization=not_granted; execution=not_performed.")
    if args.all:
        for row in data["cases"]:
            emit(f"  {row['id']} [{row['group']}]: intent={row['intent']} "
                 f"route={row['route']!r} -> {row['next_step']}; "
                 f"tool={row['proposal_tool']!r}")
            emit(f"    {row['text']}")
    emit("[H11] NO model, files, consent collection, execution or production routing.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
