"""H39-C3b — conservative source-only answer boundary, no AI judge.

A passing review is restricted to the source excerpt itself, optionally
with a fixed neutral attribution frame. This is NOT semantic entailment,
fact-checking, trust in a file, a model-quality score, or proof of truth.
Any paraphrase, new explanation, extra datum or unknown wording fails
closed to a deterministic source-attributed fallback. No model/network/
filesystem/memory calls occur in this pure module.
"""
from __future__ import annotations

from dataclasses import dataclass

# No open-ended natural-language allowlist: every permitted frame is
# attribution-only; the source itself must appear byte-for-byte.
_FRAMES = (
    "",
    "Dalam kutipan tertulis: ",
    "Kutipan berbunyi: ",
    "Teks yang tertulis: ",
    "Kutipan ini memuat: ",
    "Kutipan tersebut berisi: ",
)
_WRAPPERS = (
    ("", ""),
    ('"', '"'),
    ("“", "”"),
)


@dataclass(frozen=True)
class ExtractiveGroundingReview:
    status: str  # exact_extractive | fallback_unsupported | fallback_no_model
    public_answer: str
    candidate_suppressed: bool
    semantic_truth_verified: bool = False


def _bounded_printable(value: str, *, max_chars: int) -> bool:
    return (type(value) is str
            and 1 <= len(value) <= max_chars
            and value == value.strip()
            and len(value.splitlines()) == 1
            and all(char.isprintable() for char in value))


def safe_source_fallback(excerpt: str, *, line_number: int) -> str:
    """Neutral attribution + explicit lack of deeper verification."""
    # Source lines can legitimately have leading/trailing spaces. Keep
    # those spaces inside the verbatim quote instead of crashing the
    # approved-turn CLI when the extractive guard is enabled.
    if (type(excerpt) is not str or not excerpt.strip()
            or len(excerpt) > 250 or len(excerpt.splitlines()) != 1
            or any(not char.isprintable() for char in excerpt)
            or type(line_number) is not int or not 1 <= line_number <= 400):
        raise ValueError("invalid bounded source")
    return (f'Pada kutipan file yang dibaca (baris {line_number}), tertulis: '
            f'“{excerpt}” Makna tambahan dan kebenaran faktanya belum '
            'dapat dipastikan dari kutipan ini saja.')


def review_extractive_answer(
    *, excerpt: str, line_number: int, model_candidate: str | None,
) -> ExtractiveGroundingReview:
    """Fail closed unless the answer is an exact quotation plus safe frame.

    Even a lexically similar paraphrase can invert negation, invent a
    relation or imply external background knowledge. We do not attempt
    semantic reasoning in C3b. A returned model candidate is never
    logged/stored by this reviewer.
    """
    fallback = safe_source_fallback(excerpt, line_number=line_number)
    if model_candidate is None or model_candidate == "":
        return ExtractiveGroundingReview(
            status="fallback_no_model", public_answer=fallback,
            candidate_suppressed=False,
        )
    if not _bounded_printable(model_candidate, max_chars=480):
        return ExtractiveGroundingReview(
            status="fallback_unsupported", public_answer=fallback,
            candidate_suppressed=True,
        )
    allowed = {
        frame + left + excerpt + right
        for frame in _FRAMES
        for left, right in _WRAPPERS
    }
    if model_candidate in allowed:
        return ExtractiveGroundingReview(
            status="exact_extractive", public_answer=model_candidate,
            candidate_suppressed=False,
        )
    return ExtractiveGroundingReview(
        status="fallback_unsupported", public_answer=fallback,
        candidate_suppressed=True,
    )
