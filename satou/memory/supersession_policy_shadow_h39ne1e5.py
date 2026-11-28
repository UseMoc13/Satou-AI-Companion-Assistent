"""H39-NE1E.5: OFFLINE policy simulation for user-confirmed supersession.

This is deliberately NOT a production receipt verifier or a memory
migration. Only explicitly supplied synthetic, user-scoped evidence
and a synthetic UI confirmation fixture may produce a non-binding
supersession PREVIEW. Untrusted model/voice/chat text cannot create a
valid production approval because this module offers no runtime entry
point, DB writes, network calls or answer-selection integration.

A later database updated_at timestamp is NOT proof of correctness.
Use the effective date of an *explicit* correction for a time-scoped
preview; reject any ambiguity, outdated versions or revoked approval.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import re

from satou.memory.evidence_shadow_h39ne1e import _Evidence
from satou.memory.evidence_shadow_v2_h39ne1e import (
    _different_stage, _has_phrase, _possible_conflict, _shared_named_subject,
)

_ID = re.compile(r"^[a-zA-Z0-9_-]{1,48}$")
_VERSION = re.compile(r"^[a-zA-Z0-9._-]{1,48}$")
_MAX_CLAIMS = 8
_MAX_APPROVALS = 4
_SOURCE = frozenset(("legacy_fact", "curated"))
_CATEGORY = frozenset(("project", "preference"))


@dataclass(frozen=True)
class MemoryClaimFixture:
    """Synthetic input, NEVER an API for listing or modifying user memory."""

    ref: str
    version: str
    source: str
    owner: str
    scope: str
    character: str
    category: str
    subject: str
    content: str
    title: str = ""
    updated_at: str = ""


@dataclass(frozen=True)
class SyntheticCorrectionApproval:
    """An exercise-only confirmation, NOT a cryptographic UI receipt.

    A production caller MUST NOT accept objects of this type as user
    permission. A later stage needs an actual trusted UI receipt with
    transaction-local version binding and revocation authority.
    """

    old_ref: str
    old_version: str
    new_ref: str
    new_version: str
    subject: str
    category: str
    actor: str
    origin: str
    confirmed: bool
    confirmed_at: str
    effective_at: str
    revoked_at: str = ""


@dataclass(frozen=True)
class SupersessionPreview:
    """Only anonymous enums/counters, no private record or request values."""

    status: str
    category: str
    candidate_count: int
    approvals_considered: int
    can_change_reply: bool = False
    can_write_memory: bool = False

    def safe_log(self) -> str:
        return (
            "[H39-NE1E.5] synthetic supersession preview ONLY: "
            f"status={self.status} category={self.category} "
            f"candidates={self.candidate_count} "
            f"approvals={self.approvals_considered} "
            "reply_changed=0 writes=0"
        )


def _aware(value: str, *, optional: bool = False) -> datetime | None:
    if optional and value == "":
        return None
    if type(value) is not str or len(value) > 64:
        raise ValueError("Invalid synthetic timestamp")
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError("Timestamp must contain timezone")
        return parsed
    except (ValueError, OverflowError) as exc:
        raise ValueError("Timestamp must be valid timezone-aware ISO 8601") from exc


def _check_claim(claim: MemoryClaimFixture) -> _Evidence:
    if type(claim) is not MemoryClaimFixture:
        raise ValueError("Invalid synthetic memory claim")
    if (type(claim.ref) is not str or type(claim.version) is not str
            or type(claim.source) is not str or type(claim.owner) is not str
            or type(claim.scope) is not str or type(claim.character) is not str
            or type(claim.category) is not str
            or not _ID.fullmatch(claim.ref) or not _VERSION.fullmatch(claim.version)
            or claim.source not in _SOURCE or claim.owner != "user"
            or claim.scope != "shared" or claim.character != ""
            or claim.category not in _CATEGORY):
        raise ValueError("Invalid memory owner/source/record scope")
    if (type(claim.subject) is not str
            or not 4 <= len(claim.subject) <= 60
            or claim.subject != claim.subject.strip()
            or any(not (ch.isalnum() or ch in " -_") for ch in claim.subject)
            or type(claim.content) is not str
            or not 2 <= len(claim.content) <= 280
            or type(claim.title) is not str or len(claim.title) > 60
            or type(claim.updated_at) is not str):
        raise ValueError("Invalid synthetic subject/content")
    _aware(claim.updated_at, optional=True)
    evidence = _Evidence(claim.source, claim.category, claim.content, claim.title)
    if not _has_phrase(claim.title + " " + claim.content, claim.subject.casefold()):
        raise ValueError("Explicit subject missing from evidence")
    return evidence


def _check_approval(approval: SyntheticCorrectionApproval) -> tuple[datetime, datetime, datetime | None]:
    if type(approval) is not SyntheticCorrectionApproval:
        raise ValueError("Invalid synthetic approval")
    if (any(type(item) is not str for item in (
            approval.old_ref, approval.old_version,
            approval.new_ref, approval.new_version))
            or not _ID.fullmatch(approval.old_ref)
            or not _VERSION.fullmatch(approval.old_version)
            or not _ID.fullmatch(approval.new_ref)
            or not _VERSION.fullmatch(approval.new_version)
            or approval.old_ref == approval.new_ref
            or type(approval.subject) is not str
            or not 4 <= len(approval.subject) <= 60
            or approval.subject != approval.subject.strip()
            or type(approval.category) is not str
            or approval.category not in _CATEGORY
            or approval.actor != "user"
            or approval.origin != "synthetic_trusted_ui_fixture"
            or approval.confirmed is not True):
        raise ValueError("Invalid or untrusted synthetic confirmation")
    confirmed = _aware(approval.confirmed_at)
    effective = _aware(approval.effective_at)
    revoked = _aware(approval.revoked_at, optional=True)
    if revoked is not None and revoked < confirmed:
        raise ValueError("A revocation cannot precede its confirmation")
    return confirmed, effective, revoked


def preview_supersession(
    claims: list[MemoryClaimFixture],
    approvals: list[SyntheticCorrectionApproval] | None = None,
    *,
    as_of: str,
) -> SupersessionPreview:
    """Pure deterministic preview; ALWAYS unchanged production reply.

    The exact named subject, shared owner, opposite current state, record
    ID/version and approval time must all agree. Metadata edit-time is
    deliberately ignored. Multiple candidate facts or approvals abstain.
    Reversing an approval is a synthetic revoke event; source records
    remain untouched and historical as_of queries remain reproducible.
    """
    if (type(claims) is not list or len(claims) > _MAX_CLAIMS
            or approvals is not None and
            (type(approvals) is not list or len(approvals) > _MAX_APPROVALS)):
        raise ValueError("Unbounded or invalid synthetic policy inputs")
    choices = [] if approvals is None else approvals
    now = _aware(as_of)
    evidences = [_check_claim(entry) for entry in claims]
    checked = [_check_approval(entry) for entry in choices]
    if len({item.ref for item in claims}) != len(claims):
        raise ValueError("Duplicate synthetic record identity")
    category = claims[0].category if claims else "none"

    def output(status: str) -> SupersessionPreview:
        return SupersessionPreview(status, category, len(claims), len(choices))

    # Two complete opposing records only. No hidden tie-breaking or
    # partial-match behavior for a larger or incomplete memory inventory.
    if len(claims) != 2:
        return output("insufficient_or_ambiguous_evidence")
    old, new = claims
    a, b = evidences
    if (old.source == new.source or old.category != new.category
            or old.subject.casefold() != new.subject.casefold()):
        return output("unrelated_or_uncertain_scope")
    if (not _shared_named_subject(a, b)
            or old.category == "project" and
            _different_stage(old.content, new.content)):
        return output("unrelated_or_uncertain_scope")
    if not _possible_conflict(a, b):
        return output("no_current_conflict")
    if len(choices) == 0:
        return output("needs_explicit_confirmation")
    if len(choices) > 1:
        return output("ambiguous_confirmations")
    approval = choices[0]
    confirmed_at, effective_at, revoked_at = checked[0]
    if (approval.old_ref != old.ref or approval.old_version != old.version
            or approval.new_ref != new.ref or approval.new_version != new.version
            or approval.category != old.category
            or approval.subject.casefold() != old.subject.casefold()):
        return output("stale_or_wrong_confirmation")
    if confirmed_at > now or effective_at > now:
        return output("confirmation_not_yet_effective")
    if revoked_at is not None and revoked_at <= now:
        return output("confirmation_revoked")
    return output("confirmed_supersession_preview")
