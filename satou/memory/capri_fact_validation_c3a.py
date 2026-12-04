"""C3.1 — conservative, local checks on *owner-entered* Capri memory.

This is a storage-policy gate, not a truth detector. It cannot independently
verify autobiographical facts. No models, web, files, tool results or prior
chat logs are consulted. A candidate is only accepted for review/confirmation,
never automatically saved or exported.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

_UNCERTAIN = re.compile(
    r"(?i)\b(?:mungkin|kayaknya|sepertinya|kurasa|rumornya|"
    r"katanya|diduga|belum\s+(?:pasti|yakin)|konon)\b"
)
_VOLATILE = re.compile(
    r"(?i)\b(?:cuaca|suhu|temperatur)\s+(?:hari\s+ini|sekarang|besok)\b"
    r"|\b(?:versi|rilis|harga|kurs)\s+(?:[\w.-]+\s+){0,4}"
    r"(?:terbaru|terkini|sekarang|saat\s+ini|hari\s+ini|besok)\b"
)
_LIKES = re.compile(
    r"(?i)^(?:(?:aku|saya)\s+)?"
    r"(?:sudah\s+)?(?:(tidak|nggak|gak|ga|enggak|ngga)\s+)?"
    r"(?:lagi\s+)?"
    r"suka\s+(.+?)\s*$"
)
_SPACE = re.compile(r"\s+")


@dataclass(frozen=True)
class FactReview:
    status: str  # review_required | blocked
    reason: str  # fixed code; never raw user text
    provenance: str = "owner_typed_unverified"
    storage: str = "local"
    cloud_share: bool = False

    @property
    def blocked(self) -> bool:
        return self.status == "blocked"


def _preference_polarity(subject: str) -> tuple[str, bool] | None:
    match = _LIKES.fullmatch(subject)
    if not match:
        return None
    object_name = _SPACE.sub(" ", match.group(2)).strip(" ,.!?").casefold()
    if not object_name:
        return None
    return object_name, bool(match.group(1))


def review_memory_candidate(kind: str, subject: str,
                            existing: tuple[tuple[str, str], ...] = ()) -> FactReview:
    """Read-only preflight. Existing rows must be same Capri manual store.

    A 'review_required' result means merely owner-typed, NOT proven true.
    Preference conflicts are detected only for exact 'suka/tidak suka X'
    pairs; more subtle semantic conflicts are left to human review.
    """
    if type(kind) is not str or kind not in ("project", "preference", "activity"):
        raise ValueError("invalid_memory_category")
    if type(subject) is not str or not 1 <= len(subject) <= 72:
        raise ValueError("invalid_memory_subject")
    if type(existing) is not tuple or len(existing) > 20:
        raise ValueError("invalid_existing_memory_scope")
    if _UNCERTAIN.search(subject):
        return FactReview("blocked", "uncertain_claim")
    if _VOLATILE.search(subject):
        return FactReview("blocked", "ephemeral_fact")
    if kind == "preference":
        incoming = _preference_polarity(subject)
        if incoming:
            for row in existing:
                if (type(row) is not tuple or len(row) != 2
                        or row[0] not in ("project", "preference", "activity")
                        or type(row[1]) is not str):
                    raise ValueError("invalid_existing_memory_scope")
                if row[0] != "preference":
                    continue
                previous = _preference_polarity(row[1])
                if (previous is not None and previous[0] == incoming[0]
                        and previous[1] != incoming[1]):
                    return FactReview("blocked", "preference_conflict")
    return FactReview("review_required", "owner_confirmation_needed")
