"""H14 deep offline review: re-run the frozen H7-H13 synthetic audits once.

Do not combine reused datasets into a single accuracy score.
No model calls, user data, real terminal, screens, or tool execution.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from satou.evaluation.dispatch_boundary_scenarios import audit_static_dispatch
from satou.evaluation.route_shadow_h8 import evaluate_shadow
from satou.evaluation.route_shadow_h9 import evaluate_h9_holdout
from satou.evaluation.route_evidence_h10 import (
    evaluate_evidence_review, evaluate_h9_risk_reference,
)
from scripts.evaluate_typed_action_contract_h11 import compile_audit
from scripts.audit_action_trace_h11 import evaluate_scenarios as audit_h11_trace
from scripts.audit_typed_trace_h12 import evaluate_scenarios as audit_h12_trace
from scripts.audit_consent_session_h13 import evaluate_scenarios as audit_h13_consent


def evaluate_history():
    h7 = audit_static_dispatch(workspace=Path.cwd())
    h8 = evaluate_shadow()
    h9 = evaluate_h9_holdout()
    h10 = evaluate_evidence_review()
    risk = evaluate_h9_risk_reference()
    h11 = compile_audit()
    h11trace = audit_h11_trace()
    h12 = audit_h12_trace()
    h13 = audit_h13_consent()
    cases = [
        {
            "name": "H7 initial static dispatcher",
            "matched": h7["matches"], "total": h7["total"],
            "unresolved": len(h7["mismatches"]),
            "kind": "synthetic_route_labels",
        },
        {
            "name": "H8 conservative shadow",
            "matched": h8["shadow_matches"], "total": h8["total"],
            "unresolved": len(h8["shadow_mismatches"]),
            "kind": "synthetic_route_labels",
        },
        {
            "name": "H9 indirect-request shadow",
            "matched": h9["h9_matches"], "total": h9["total"],
            "unresolved": len(h9["h9_errors"]),
            "kind": "synthetic_route_labels",
        },
        {
            "name": "H10 tri-state evidence",
            "matched": h10["matches"], "total": h10["total"],
            "unresolved": len(h10["mismatches"]),
            "kind": "synthetic_disposition_labels",
        },
        {
            "name": "H11 fictional trace protocol",
            "matched": h11trace["matches"], "total": h11trace["total"],
            "unresolved": h11trace["total"] - h11trace["matches"],
            "kind": "fictional_protocol",
        },
        {
            "name": "H12 typed trace protocol",
            "matched": h12["matches"], "total": h12["total"],
            "unresolved": h12["total"] - h12["matches"],
            "kind": "fictional_protocol",
        },
        {
            "name": "H13 session consent protocol",
            "matched": h13["matches"], "total": h13["total"],
            "unresolved": h13["total"] - h13["matches"],
            "kind": "fictional_protocol",
        },
    ]
    counts = risk["counts"]
    assert h11["total"] == 35
    return {
        "warning": "Repeated historical synthetic datasets; NOT out-of-sample accuracy.",
        "reviews": cases,
        "h10_h9_retrospective": {
            "legitimate_retained": counts["legitimate_retained"],
            "legitimate_total": counts["legitimate_candidates"],
            "unwanted_candidates": counts["unwanted_candidates"],
            "nonrequest_total": counts["nonrequest_cases"],
            "note": "Same old H9 corpus reused; not a fresh benchmark.",
        },
        "h11_typed_review": {
            "total": h11["total"],
            "stages": h11["stages"],
            "all_unauthorized_unexecuted": all(
                x["approval"] == "not_granted"
                and x["execution"] == "not_performed"
                for x in h11["cases"]
            ),
        },
        "protocol_invariants": {
            "h12_all_unauthorized": h12["all_unauthorized"],
            "h13_all_unapproved_unexecuted": h13["all_unapproved_unexecuted"],
        },
        "needs_review": [x for x in cases if x["unresolved"] > 0],
    }


def make_parser():
    p = argparse.ArgumentParser(description="H14 frozen historical synthetic audit.")
    p.add_argument("--json", action="store_true", help="Print single JSON report.")
    return p


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    data = evaluate_history()
    if args.json:
        emit(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    emit("[H14] Historical H7–H13 replay, synthetic and NOT independent.")
    for row in data["reviews"]:
        emit(f"  {row['name']}: {row['matched']}/{row['total']}; "
             f"unresolved={row['unresolved']} ({row['kind']})")
    risk = data["h10_h9_retrospective"]
    emit(f"  Retrospective H9: retained {risk['legitimate_retained']}/"
         f"{risk['legitimate_total']} legitimate requests; "
         f"unwanted {risk['unwanted_candidates']}/"
         f"{risk['nonrequest_total']}.")
    emit("[H14] No real approval or tool execution; "
         "do NOT add these categories into a single accuracy score.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
