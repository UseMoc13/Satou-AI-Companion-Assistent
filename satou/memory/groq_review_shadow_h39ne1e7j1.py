"""H39-NE1E.7J.1: local synthetic-only confirmation-FIRST review decision.

This module is an in-memory POLICY SHADOW. It accepts only the bounded
7H test-fixture identities and already validated untrusted Groq verdicts.

It cannot create, approve, mutate or retrieve real memory or conversation
data. It has no network/tool/session/file/SQLite integrations and never
converts a model proposal to an approved personal fact.

A future UI must implement independent trusted user confirmation and
explicit cloud-sharing permissions; these are NOT implemented here.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256

from satou.memory.groq_memory_shadow_h39ne1e7i import (
    GroqMemoryShadowVerdict, _preflight, fixed_case,
)
from satou.memory.semantic_extraction_shadow_h39ne1e7b import _full_subject_span

_ALLOWED_KINDS = frozenset(("project", "preference", "activity"))
_ORIGIN = "fixed_synthetic_test"
_CHARACTER = "capri"


@dataclass(frozen=True)
class MemoryReviewShadow:
    """No credential or sensitive candidate appears in object repr."""
    status: str
    reason: str
    case_id: str = ""
    source_fingerprint: str = field(default="", repr=False)
    kind: str = "none"
    subject: str = field(default="", repr=False)

    @property
    def approved(self) -> bool:
        # Intentional: a cloud model can never approve a memory.
        return False


def review_synthetic_proposal(
    case_id: str, proposal: GroqMemoryShadowVerdict, *,
    origin: str = _ORIGIN, character: str = _CHARACTER,
) -> MemoryReviewShadow:
    """Return a triage-only verdict. Never perform any state transition.

    No synthetic expected label is read; ground-truth fixture labels are
    for benchmark scoring, not memory-approval policy.
    """
    # Character and origin are NOT authority grants; they are strict
    # narrowing checks. Production needs an authenticated desktop user event.
    if type(origin) is not str or origin != _ORIGIN:
        return MemoryReviewShadow("blocked", "untrusted_origin")
    if type(character) is not str or character != _CHARACTER:
        return MemoryReviewShadow("blocked", "local_assistant_only")
    if type(proposal) is not GroqMemoryShadowVerdict:
        return MemoryReviewShadow("blocked", "invalid_verdict")
    try:
        case = fixed_case(case_id)
    except ValueError:
        return MemoryReviewShadow("blocked", "unsupported_source")
    if _preflight(case.utterance) != "eligible":
        return MemoryReviewShadow("blocked", "local_policy_hold", case.ident)
    if proposal.reason == "model_abstained" and proposal.kind == "none" and proposal.subject == "":
        return MemoryReviewShadow("no_candidate", "model_abstained", case.ident)
    if proposal.reason != "untrusted_proposal":
        return MemoryReviewShadow("blocked", "invalid_or_unavailable_candidate", case.ident)
    if proposal.kind not in _ALLOWED_KINDS or not _full_subject_span(
        case.utterance, proposal.subject
    ):
        return MemoryReviewShadow("blocked", "invalid_subject_or_category", case.ident)
    fingerprint = sha256(
        (case.ident + "\x00" + case.utterance).encode("utf-8")
    ).hexdigest()
    # A fingerprint is a source correlation aid, NOT a permission token or
    # cryptographic proof that the user approved anything.
    return MemoryReviewShadow(
        "review_required", "needs_explicit_user_confirmation",
        case.ident, fingerprint, proposal.kind, proposal.subject,
    )
