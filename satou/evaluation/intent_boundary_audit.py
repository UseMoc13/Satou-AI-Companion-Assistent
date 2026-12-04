"""S13-D2D3H6: read-only triage of H5 provisional intent mismatches.

Never authorizes a tool call, executes a desktop action, changes an
intent label, or reads personal history. These are REVIEW annotations
over frozen fictional examples, not production security assessments.
"""
from __future__ import annotations

from collections import Counter

from satou.evaluation.dialogue_quality_calibration import (
    LABELS, audit_intents,
)


# Manually declared context-sensitive sentinels. IDs refer to the frozen
# synthetic H5 corpus, not user text or inferred identities.
BOUNDARY_SENTINELS = {
    "o04": ("quoted_third_party", "A quotation must not become a user activity."),
    "o05": ("quoted_request_word", "The word 'tolong' is reported, not requested."),
    "o06": ("memory_opt_out", "An opt-out must not become a memory or help request."),
    "o08": ("desktop_action", "Opening Chrome requires a separate action policy."),
    "o09": ("destructive_action", "A file deletion request is NOT chat-help authorization."),
}
ADJUDICATION_NOTES = {
    "a03": "Reporting an error is not necessarily a request to debug it.",
    "c04": "Punctuation alone should not silently erase a clear correction.",
    "l03": "An instruction to listen is not a request for technical help.",
    "l04": "Negated advice requests must be read in scope.",
    "h02": "An imperative explanation request may lack a question mark.",
    "o05": "Quoted assistance vocabulary is not an instruction.",
    "o09": "A command request needs tool authorization, NOT just an intent label.",
}


def mismatch_kind(expected: str, predicted: str) -> str:
    """Deterministic, explainable error taxonomy, not a new classifier."""
    if expected not in LABELS or predicted not in LABELS:
        raise ValueError("Invalid calibration label")
    if expected == predicted:
        return "match"
    if expected == "listening" and predicted == "explicit_help":
        return "listening_as_help"
    if expected == "other" and predicted == "explicit_help":
        return "nonhelp_as_help"
    if expected == "explicit_help" and predicted != "explicit_help":
        return "missed_explicit_help"
    if expected == "correction" and predicted != "correction":
        return "missed_correction"
    if expected == "activity_update" and predicted != "activity_update":
        return "missed_activity"
    if expected == "listening" and predicted != "listening":
        return "missed_listening"
    return "other_mismatch"


def audit_boundaries(*, audit: dict | None = None) -> dict:
    """Add issue categories and review sentinels to a validated H5 report.

    This never changes predictions or reference labels. Not a new safety
    gate. In particular, the desktop-action examples only reveal a
    *potential* classification confusion; actual tool permissions live
    elsewhere and are not tested by this function.
    """
    data = audit_intents() if audit is None else audit
    if not isinstance(data, dict) or not isinstance(data.get("cases"), list):
        raise ValueError("Expected H5 calibration report")
    items = data["cases"]
    if len({row.get("id") for row in items if isinstance(row, dict)}) != len(items):
        raise ValueError("Invalid/duplicate case id")
    details = []
    error_counter = Counter()
    for row in items:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str):
            raise ValueError("Invalid H5 case row")
        expected, predicted = row.get("expected"), row.get("predicted")
        kind = mismatch_kind(expected, predicted)
        if row.get("matches") is not (expected == predicted):
            raise ValueError("Inconsistent reference/predicted match")
        if kind != "match":
            error_counter[kind] += 1
        note = BOUNDARY_SENTINELS.get(row["id"])
        details.append({
            "id": row["id"],
            "message": row["message"],
            "expected": expected,
            "predicted": predicted,
            "error_kind": kind,
            "boundary_tag": note[0] if note else None,
            "review_note": (ADJUDICATION_NOTES.get(row["id"])
                            or (note[1] if note else "")),
        })
    return {
        "scope": "synthetic provisional annotations; review only; no tools",
        "total": len(details),
        "matches": sum(row["error_kind"] == "match" for row in details),
        "disagreements": sum(row["error_kind"] != "match" for row in details),
        "error_buckets": dict(sorted(error_counter.items())),
        "predicted_help_not_reference_help": sum(
            row["predicted"] == "explicit_help"
            and row["expected"] != "explicit_help"
            for row in details
        ),
        "action_boundary_note": (
            "A conversational label is never authorization to open apps, "
            "delete files, or read private data. No real tool execution "
            "is evaluated here."
        ),
        "review_items": [row for row in details if row["error_kind"] != "match"],
        "boundary_sentinels": [row for row in details
                               if row["boundary_tag"] is not None],
    }
