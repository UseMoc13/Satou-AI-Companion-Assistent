"""Offline S10/H21 comparison with route categories and case IDs only."""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from satou.evaluation.intent_shadow_h21 import evaluate_intent_h21
from satou.evaluation.private_holdout_h18 import LABELS, load_private_turns, verify_private_holdout
from satou.evaluation.route_shadow_h8 import CASES as H8_CASES
from satou.evaluation.route_shadow_h9 import HOLDOUT as H9_CASES
from satou.tools.structured_router_s10 import route_candidate


H20_FIXTURE = Path("data/h20_synthetic_fixture/holdout.jsonl")
H20_FINGERPRINT = "55f981712c67"
_CHALLENGE_FIXTURE = Path(__file__).resolve().parents[2] / "tests/data/intent_challenge_h21.jsonl"
_LABEL_ROUTES = {"read_request": "local_read", "screen_request": "screen"}
_RESULTS = ("correct_actions", "missed_actions", "wrong_actions",
            "correct_non_actions", "unwanted_candidates")


def _outcome(expected: str | None, predicted: str | None) -> str:
    if predicted == expected:
        return "correct_actions" if expected is not None else "correct_non_actions"
    if expected is None:
        return "unwanted_candidates"
    return "missed_actions" if predicted is None else "wrong_actions"


def _compare(cases) -> dict:
    results = {"s10": Counter(), "h21": Counter()}
    by_label = {}
    differences = []
    for case_id, text, label, expected in cases:
        s10 = route_candidate(text)
        h21 = evaluate_intent_h21(text)
        group = by_label.setdefault(label, {"s10": Counter(), "h21": Counter()})
        for name, prediction in (("s10", s10), ("h21", h21.route)):
            outcome = _outcome(expected, prediction)
            results[name][outcome] += 1
            group[name][outcome] += 1
        if expected != s10 or expected != h21.route:
            differences.append({
                "id": case_id, "label": label, "expected": expected,
                "s10": s10, "h21": h21.route, "h21_reason": h21.reason,
            })

    def totals(counters):
        return {
            name: {result: counts[result] for result in _RESULTS}
            for name, counts in counters.items()
        }

    return {
        "count": sum(results["s10"].values()),
        **totals(results),
        "by_label": {label: totals(group) for label, group in by_label.items()},
        "diagnostics": differences,
    }


def compare_historical() -> dict:
    """Re-score the existing provisional H8/H9 labels as separate sets."""
    return {
        "h8": _compare((case.code, case.text, case.kind, case.expected) for case in H8_CASES),
        "h9": _compare((case.code, case.message, case.group, case.expected) for case in H9_CASES),
    }


def compare_challenge() -> dict:
    """Score the checked-in fictional cases, separate from H20 and private data."""
    turns, _ = load_private_turns(_CHALLENGE_FIXTURE)
    return _compare(
        (case.id, case.text, case.label, _LABEL_ROUTES.get(case.label)) for case in turns
    )


def compare_h20_synthetic() -> dict:
    """Compare the exact recorded H20 synthetic fixture using its freeze manifest."""
    turns, digest = verify_private_holdout(H20_FIXTURE)
    if (digest[:12] != H20_FINGERPRINT
            or Counter(case.label for case in turns) != dict.fromkeys(LABELS, 20)
            or any(case.source != "typed" or not case.id.startswith("synthetic_") for case in turns)):
        raise ValueError("Expected the original frozen H20 synthetic fixture")
    report = _compare(
        (case.id, case.text, case.label, _LABEL_ROUTES.get(case.label)) for case in turns
    )
    return {**report, "fingerprint": H20_FINGERPRINT}
