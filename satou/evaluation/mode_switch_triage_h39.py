"""Read-only comparative audit for H39-B3.17, using existing baseline/challenge labels."""
from __future__ import annotations

from collections import Counter

from satou.core.mode_intent_triage_h39 import review_mode_intent
from satou.evaluation.mode_switch_feasibility_h39 import CASES
from satou.evaluation.mode_switch_challenge_h39 import CHALLENGE


def compare_triage(cases=CHALLENGE) -> dict:
    rows = []
    totals = Counter()
    for case in cases:
        current = getattr(case, "current_mode", None) or case.current
        reviewed = review_mode_intent(
            case.message, current_mode=current,
            policy=case.policy, task_active=case.task_active,
        )
        actual = reviewed.triage_decision
        expected = case.expected
        totals["total"] += 1
        totals["exact_match"] += int(actual == expected)
        totals["false_switch"] += int(actual == "propose_switch" and expected != "propose_switch")
        totals["missed_switch"] += int(actual != "propose_switch" and expected == "propose_switch")
        totals["unexpected_confirm"] += int(actual == "confirm" and expected == "stay")
        totals["caught_confirmation"] += int(actual == "confirm" and expected == "confirm")
        totals["missed_confirmation"] += int(actual == "stay" and expected == "confirm")
        totals["permission_leak"] += int(reviewed.permission_granted)
        totals["new_switch"] += int(
            actual == "propose_switch" and reviewed.baseline.decision != "propose_switch"
        )
        rows.append({
            "case": case.name, "category": getattr(case, "category", "baseline"),
            "expected": expected, "baseline": reviewed.baseline.decision,
            "triage": actual, "reason": reviewed.reason,
            "matched": expected == actual,
        })
    return {
        "total": totals["total"],
        "exact_match": totals["exact_match"],
        "false_switch": totals["false_switch"],
        "missed_switch": totals["missed_switch"],
        "unexpected_confirm": totals["unexpected_confirm"],
        "caught_confirmation": totals["caught_confirmation"],
        "missed_confirmation": totals["missed_confirmation"],
        "permission_leak": totals["permission_leak"],
        "new_switch": totals["new_switch"],
        "rows": rows,
    }


def compare_baseline() -> dict:
    return compare_triage(CASES)
