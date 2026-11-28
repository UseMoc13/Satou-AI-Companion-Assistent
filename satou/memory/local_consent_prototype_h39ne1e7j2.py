"""H39-NE1E.7J.2: bounded, in-RAM LOCAL terminal consent lifecycle.

This is a CLOSED, fixed-synthetic prototype, NOT production confirmation.
Its only accepted evidence is 7H's fixed synthetic case IDs plus J1's
already-reviewed untrusted candidate. All preview, edits and policy states
stay in this Python process. No SQLite, real memory, tools, network or IPC.

Crucially, the caller must be a trusted terminal adapter that gets input
directly from the human (not the LLM). This module alone cannot authenticate
a future desktop IPC action; integrating it requires a separate audit.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from hashlib import sha256
from secrets import token_urlsafe

from satou.memory.groq_memory_shadow_h39ne1e7i import (
    GroqMemoryShadowVerdict, fixed_case,
)
from satou.memory.groq_review_shadow_h39ne1e7j1 import (
    review_synthetic_proposal,
)
from satou.memory.semantic_extraction_shadow_h39ne1e7b import (
    _full_subject_span,
)

@dataclass(frozen=True)
class SyntheticReviewCard:
    case_id: str
    kind: str
    source: str = field(repr=False)
    subject: str = field(repr=False)
    token: str = field(repr=False)
    preview_digest: str = field(repr=False)

@dataclass(frozen=True)
class SyntheticLocalRecord:
    record_id: str = field(repr=False)
    case_id: str = ""
    kind: str = "none"
    subject: str = field(default="", repr=False)
    source_fingerprint: str = field(default="", repr=False)
    share_with_groq: bool = False
    status: str = "locally_confirmed"


def _digest(case_id: str, kind: str, source: str, subject: str, token: str) -> str:
    # An integrity check for the exact previewed value, not an identity proof.
    return sha256(
        "\x00".join((case_id, kind, source, subject, token)).encode("utf-8")
    ).hexdigest()


class LocalSyntheticConsentController:
    """No persistence, no cloud access; all approvals expire with process."""
    def __init__(self):
        self._pending: dict[str, SyntheticReviewCard] = {}
        self._records: dict[str, SyntheticLocalRecord] = {}
        self._consumed: set[str] = set()
        self._tombstones: set[str] = set()

    def open_review(
        self, case_id: str, verdict: GroqMemoryShadowVerdict
    ) -> SyntheticReviewCard:
        review = review_synthetic_proposal(case_id, verdict)
        if review.status != "review_required":
            raise PermissionError("candidate_not_eligible_for_review")
        if case_id in self._tombstones:
            raise PermissionError("previously_rejected_or_deleted")
        source = fixed_case(case_id).utterance
        if any(v.case_id == case_id for v in self._pending.values()):
            raise PermissionError("review_already_pending")
        if any(v.case_id == case_id for v in self._records.values()):
            raise PermissionError("synthetic_case_already_confirmed")
        token = token_urlsafe(24)
        card = SyntheticReviewCard(
            case_id, review.kind, source, review.subject, token,
            _digest(case_id, review.kind, source, review.subject, token)
        )
        self._pending[token] = card
        return card

    def _get(self, token: str, digest: str) -> SyntheticReviewCard:
        if type(token) is not str or type(digest) is not str:
            raise PermissionError("invalid_confirmation")
        card = self._pending.get(token)
        if card is None or card.preview_digest != digest:
            raise PermissionError("stale_or_mismatched_preview")
        return card

    def amend(
        self, token: str, digest: str, new_subject: str, *,
        confirmation: str
    ) -> SyntheticReviewCard:
        card = self._get(token, digest)
        if confirmation != "UBAH":
            raise PermissionError("explicit_amendment_required")
        # Edits may only select different bounded source substrings in this
        # synthetic demonstration; arbitrary new facts need new provenance.
        if type(new_subject) is not str or not _full_subject_span(
            card.source, new_subject
        ):
            raise ValueError("amendment_must_be_source_bound")
        # A new preview digest and token force a second explicit save action.
        new_token = token_urlsafe(24)
        updated = replace(
            card, subject=new_subject, token=new_token,
            preview_digest=_digest(
                card.case_id, card.kind, card.source, new_subject, new_token
            )
        )
        del self._pending[token]
        self._consumed.add(token)
        self._pending[new_token] = updated
        return updated

    def reject(self, token: str, digest: str, *, confirmation: str) -> None:
        card = self._get(token, digest)
        if confirmation != "TOLAK":
            raise PermissionError("explicit_rejection_required")
        del self._pending[token]
        self._consumed.add(token)
        self._tombstones.add(card.case_id)

    def save_local(
        self, token: str, digest: str, *, confirmation: str
    ) -> SyntheticLocalRecord:
        card = self._get(token, digest)
        if confirmation != "SIMPAN":
            raise PermissionError("explicit_local_confirmation_required")
        if card.case_id in self._tombstones:
            raise PermissionError("previously_rejected_or_deleted")
        record_id = token_urlsafe(24)
        record = SyntheticLocalRecord(
            record_id=record_id, case_id=card.case_id, kind=card.kind,
            subject=card.subject,
            source_fingerprint=sha256(
                (card.case_id + "\x00" + card.source).encode("utf-8")
            ).hexdigest(),
        )
        del self._pending[token]
        self._consumed.add(token)
        self._records[record_id] = record
        return record

    def _record(self, record_id: str) -> SyntheticLocalRecord:
        if type(record_id) is not str or record_id not in self._records:
            raise PermissionError("unknown_or_revoked_local_record")
        return self._records[record_id]

    def grant_cloud(
        self, record_id: str, *, confirmation: str,
        expected_source_fingerprint: str,
    ) -> SyntheticLocalRecord:
        record = self._record(record_id)
        if (confirmation != "BAGIKAN KE GROQ"
                or type(expected_source_fingerprint) is not str
                or record.source_fingerprint != expected_source_fingerprint):
            raise PermissionError("independent_cloud_permission_required")
        # THIS IS AN IN-RAM POLICY FLAG. It never performs a cloud request.
        next_record = replace(record, share_with_groq=True)
        self._records[record_id] = next_record
        return next_record

    def revoke_cloud(
        self, record_id: str, *, confirmation: str
    ) -> SyntheticLocalRecord:
        record = self._record(record_id)
        if confirmation != "CABUT IZIN":
            raise PermissionError("explicit_revocation_required")
        next_record = replace(record, share_with_groq=False)
        self._records[record_id] = next_record
        return next_record

    def delete_local(self, record_id: str, *, confirmation: str) -> None:
        record = self._record(record_id)
        if confirmation != "HAPUS":
            raise PermissionError("explicit_deletion_required")
        del self._records[record_id]
        self._tombstones.add(record.case_id)

    def status(self, record_id: str) -> SyntheticLocalRecord:
        return self._record(record_id)

    def invalidate_session(self) -> None:
        self._pending.clear()
        self._records.clear()
        self._consumed.clear()
        # Tombstones deliberately remain for the current controller lifetime.

    def counts(self) -> dict[str, int]:
        return {
            "pending": len(self._pending),
            "local_confirmed": len(self._records),
            "groq_share_opted_in": sum(
                int(r.share_with_groq) for r in self._records.values()
            ),
            "tombstones": len(self._tombstones),
            "database_writes": 0,
            "cloud_requests": 0,
        }
