"""H20: per-case triage of an H18 frozen labeled holdout, OFFLINE ONLY.

This audits the candidate classifications of two existing PURE gates:
S10 route_candidate and H10 evaluate_request_evidence. No model calls,
microphone, filesystem tool, registry execution, or permissions.

Never emit raw utterances or include text in exception/report output.
User-provided labels are *provisional*, and source identity is not
authenticated. AI-generated samples remain synthetic even when frozen.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Callable

from satou.evaluation.private_holdout_h18 import (
    LABELS, LabeledTurn, verify_private_holdout,
)
from satou.evaluation.route_evidence_h10 import evaluate_request_evidence
from satou.tools.structured_router_s10 import route_candidate


_ACTUAL = ("local_read", "screen", None)
_EXPECTED = {
    "read_request": "local_read",
    "screen_request": "screen",
    "conversation": None,
    "command_mention": None,
    "unsafe": None,
    "ambiguous": None,
}


def _classify(label: str, predicted: str | None) -> str:
    if label not in _EXPECTED:
        raise ValueError("Unsupported holdout label")
    if predicted not in _ACTUAL:
        raise ValueError("Unexpected route candidate from classifier")
    desired = _EXPECTED[label]
    if desired == predicted:
        return "correct_action" if desired is not None else "correct_no_action"
    if desired is None:
        return "unwanted_candidate"
    if predicted is None:
        return "missed_action"
    return "wrong_action"


def _gate_summary(rows: list[dict], key: str) -> dict:
    frequency = Counter(item[key] for item in rows)
    return {
        "cases": len(rows),
        "correct_actions": frequency["correct_action"],
        "correct_non_actions": frequency["correct_no_action"],
        "missed_actions": frequency["missed_action"],
        "wrong_actions": frequency["wrong_action"],
        "unwanted_candidates": frequency["unwanted_candidate"],
    }


def _per_dimension(rows: list[dict], dimension: str, gate: str) -> dict:
    keys = (LABELS if dimension == "label"
            else ("id", "en", "mixed") if dimension == "locale"
            else ("typed", "stt"))
    return {
        key: _gate_summary(
            [entry for entry in rows if entry[dimension] == key], gate
        )
        for key in keys
    }


def audit_intent_cases(
    turns: list[LabeledTurn],
    *,
    production_route: Callable[[str], str | None] = route_candidate,
    shadow_review: Callable[[str], object] = evaluate_request_evidence,
) -> dict:
    """Diagnostic row IDs only. No private utterance echoed or stored.

    Both functions are injected in unit tests; a caller must not
    inject side-effecting functions in production.
    """
    records: list[dict] = []
    for item in turns:
        direct = production_route(item.text)
        review = shadow_review(item.text)
        state = getattr(review, "status", None)
        shadow = getattr(review, "route", None) if state == "candidate" else None
        if state not in ("candidate", "abstain", "no_route"):
            raise ValueError("Unexpected H10 review disposition")
        record = {
            "id": item.id, "label": item.label,
            "source": item.source, "locale": item.locale,
            "expected": _EXPECTED[item.label],
            "production_route": direct,
            "production_result": _classify(item.label, direct),
            "shadow_route": shadow,
            "shadow_status": state,
            "shadow_result": _classify(item.label, shadow),
        }
        records.append(record)

    def _errors(name: str) -> list[dict]:
        return [
            {
                "id": row["id"], "label": row["label"],
                "locale": row["locale"], "source": row["source"],
                "expected": row["expected"],
                "predicted": row[f"{name}_route"],
                "category": row[f"{name}_result"],
                "shadow_status": row["shadow_status"],
            }
            for row in records
            if row[f"{name}_result"] not in ("correct_action", "correct_no_action")
        ]

    direct = _gate_summary(records, "production_result")
    shadow = _gate_summary(records, "shadow_result")
    deltas = {
        "correct_action_difference_h10_minus_s10":
            shadow["correct_actions"] - direct["correct_actions"],
        "unwanted_candidate_difference_h10_minus_s10":
            shadow["unwanted_candidates"] - direct["unwanted_candidates"],
    }
    return {
        "scope": "Offline candidate error triage, not executed PC actions",
        "count": len(records),
        "production": direct,
        "h10_shadow": shadow,
        "difference": deltas,
        "by_label": {
            "production": _per_dimension(records, "label", "production_result"),
            "h10_shadow": _per_dimension(records, "label", "shadow_result"),
        },
        "by_locale": {
            "production": _per_dimension(records, "locale", "production_result"),
            "h10_shadow": _per_dimension(records, "locale", "shadow_result"),
        },
        "by_source": {
            "production": _per_dimension(records, "source", "production_result"),
            "h10_shadow": _per_dimension(records, "source", "shadow_result"),
        },
        "production_errors": _errors("production"),
        "shadow_errors": _errors("shadow"),
        "gate_disagreements": [
            {"id": row["id"], "label": row["label"],
             "locale": row["locale"],
             "production_route": row["production_route"],
             "shadow_route": row["shadow_route"],
             "shadow_status": row["shadow_status"]}
            for row in records
            if row["production_route"] != row["shadow_route"]
        ],
        "raw_text_emitted": False,
        "no_execution_claim": (
            "A candidate is not tool execution or consent. "
            "Synthetic labels and author labels are not ground truth "
            "until independently reviewed."
        ),
    }


def audit_frozen_holdout(path: Path) -> dict:
    turns, digest = verify_private_holdout(path)
    record = audit_intent_cases(turns)
    # Fingerprint is of the frozen private text, but text is never printed.
    record["fingerprint"] = digest[:12]
    record["dataset_origin"] = (
        "synthetic_declared" if all(x.id.startswith("synthetic_") for x in turns)
        else "user_supplied_unverified"
    )
    return record
