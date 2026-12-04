"""H39-NE1E.7D: conservative LOCAL-only semantic review gate (SHADOW).

This module is an *evaluation-only* policy overlay, not an auto-memory writer
or a semantic truth oracle. On risky eligible texts, it declines to invoke
Qwen and emits a review-required reason. The caller must NOT persist it or
treat this as an actual review-queue insertion.

No SQLite, Groq, history, file, tool, network or desktop integrations.
The original V2 model, schema and validator remain completely unchanged.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

from satou.memory.semantic_extraction_shadow_h39ne1e7b import (
    ShadowVerdict, _eligible,
)
from satou.memory.semantic_extraction_shadow_h39ne1e7b2 import (
    propose_source_bound_with_local_model,
)


@dataclass(frozen=True)
class ReviewDecision:
    """Only an allowlisted diagnosis code, never user text or model output."""
    reason: str
    category: str = "none"


# Ordered checks: signals mean "requires further user-context verification",
# NOT "the user never did/liked this". This policy intentionally prefers
# false negatives to incorrectly approving a personal fact.
_REVIEW_RULES = (
    ("multiple_topics", re.compile(
        r"\b(?:dan|atau|tapi|tetapi|namun|serta)\b", re.I)),
    ("comparison", re.compile(
        r"\b(?:lebih\s+suka|daripada|ketimbang|dibanding(?:kan)?)\b", re.I)),
    ("future_or_intention", re.compile(
        r"\b(?:mau|ingin|pengin|pengen|berniat|berencana|akan|bakal|"
        r"besok|nanti|minggu depan|bulan depan|tahun depan|"
        r"rencana(?:nya)?)\b", re.I)),
    ("history_or_finished", re.compile(
        r"\b(?:kemarin|tadi|barusan|baru\s+saja|baru\s+aja|"
        r"habis|selesai|sudah\s+selesai|minggu lalu)\b", re.I)),
    ("tentative_or_meta", re.compile(
        r"\b(?:mempertimbangkan|menguji\s+apakah|"
        r"cuma\s+(?:memberi|ngasih)\s+contoh|"
        r"(?:hanya|cuma)\s+contoh|"
        r"sedang\s+menguji)\b", re.I)),
    ("incidental_mention", re.compile(
        r"\b(?:menonton\s+video\s+tentang|"
        r"membaca\s+(?:artikel\s+)?tentang|"
        r"baca\s+tentang|"
        r"melihat\s+(?:iklan|video)\s+(?:tentang|game)|"
        r"baru\s+saja\s+membaca)\b", re.I)),
    ("habit_not_current_activity", re.compile(
        r"\b(?:biasanya|sering|kadang(?:-kadang)?|terkadang)\b", re.I)),
    ("subjective_current_mood", re.compile(
        r"\b(?:sedang|lagi)\s+(?:merasa|ngerasa)\b", re.I)),
    ("sarcasm_or_frustration", re.compile(
        r"\b(?:suka\s+banget|senang\s+sekali)\b.{0,80}"
        r"\b(?:crash|error|gagal|rusak|lemot|macet|hang)\b", re.I)),
)


def review_decision(text: str) -> ReviewDecision:
    """Separate unqualified input, risky text and single-claim candidates.

    A positive answer here means only that *none of these narrow heuristic
    vetoes matched*. It is not authorization to save a fact.
    """
    if not _eligible(text):
        return ReviewDecision("unsafe_or_unqualified_input")
    for code, pattern in _REVIEW_RULES:
        if pattern.search(text):
            return ReviewDecision("semantic_review_required", code)
    return ReviewDecision("eligible")


def propose_review_gated_with_local_model(
    provider, model: str, text: str,
) -> ShadowVerdict:
    """Only simple, preflight-eligible sentences reach the existing V2 path."""
    status = review_decision(text)
    if status.reason != "eligible":
        return ShadowVerdict(status.reason)
    return propose_source_bound_with_local_model(provider, model, text)
