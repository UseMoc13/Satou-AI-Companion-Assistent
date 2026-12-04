"""SATOU v5.10.2: conservative review-quality audit, never truth promotion.

No model inference, web calls, source rewriting, or changes to legacy
knowledge_evidence_reviews. Quality rules generate *warnings*, not
alternate entailment decisions or verified facts.
"""
from __future__ import annotations

import re
import sqlite3
import time
from dataclasses import dataclass

from satou.memory.claims import ClaimStore, _model
from satou.memory.evidence_review import EvidenceReviewStore, _evidence_key
from satou.memory.knowledge import KnowledgeStore

POLICY_VERSION = "review-quality-v1"
MAX_SCAN = 20
QUALITY_CODES = frozenset({
    "subjective_as_objective", "objective_labelled_opinion",
    "numeric_needs_corroboration", "stale_original_review",
    "no_obvious_issue",
})
_OPINION = re.compile(
    r"\b(?:masterpieces?|mahakarya|terbaik|best|greatest|terhebat|"
    r"worst|terburuk|amazing|sempurna|perfect|"
    r"challenging|menantang|luar\s+biasa)\b", re.I,
)
_QUANTIFIED = re.compile(
    r"\b(?:million|millions|juta|billion|miliar|copies|"
    r"eksemplar|unit\s+terjual|copies\s+sold)\b", re.I,
)


@dataclass(frozen=True)
class ReviewQuality:
    review_id: int
    claim_id: int
    original_verdict: str
    original_reason: str
    code: str
    policy_version: str


class ReviewQualityStore:
    """New append-only table; no migration or rewrite of existing rows."""

    def __init__(self, knowledge: KnowledgeStore):
        self.knowledge = knowledge
        ClaimStore(knowledge)
        EvidenceReviewStore(knowledge)
        with knowledge._connect() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS knowledge_review_quality ("
                "id INTEGER PRIMARY KEY,"
                "review_id INTEGER NOT NULL "
                "REFERENCES knowledge_evidence_reviews(id) ON DELETE CASCADE,"
                "claim_id INTEGER NOT NULL "
                "REFERENCES knowledge_claims(id) ON DELETE CASCADE,"
                "policy_version TEXT NOT NULL,"
                "evidence_fingerprint TEXT NOT NULL,"
                "original_verdict TEXT NOT NULL,"
                "original_reason TEXT NOT NULL,"
                "code TEXT NOT NULL CHECK(code IN ("
                "'subjective_as_objective','objective_labelled_opinion',"
                "'numeric_needs_corroboration','stale_original_review',"
                "'no_obvious_issue')),"
                "checked_at INTEGER NOT NULL,"
                "UNIQUE(review_id,policy_version))"
            )

    def _review_rows(self, *, limit: int) -> list[tuple]:
        if type(limit) is not int or not 1 <= limit <= MAX_SCAN:
            raise ValueError("Batas audit kualitas harus 1-20")
        with self.knowledge._connect() as db:
            return db.execute(
                "SELECT r.id,r.claim_id,r.verdict,r.reason_code,"
                "r.evidence_fingerprint,c.claim_text,k.title,k.excerpt,e.quote "
                "FROM knowledge_evidence_reviews r "
                "JOIN knowledge_claims c ON c.id=r.claim_id "
                "JOIN knowledge_claim_evidence e ON e.id=r.claim_evidence_id "
                "JOIN knowledge_items k ON k.id=e.knowledge_id "
                "ORDER BY r.id DESC LIMIT ?", (limit,)
            ).fetchall()

    @staticmethod
    def classify(review: tuple) -> str:
        (rid, cid, verdict, reason, fingerprint,
         claim, title, excerpt, quote) = review
        if _evidence_key(claim, title, excerpt, quote) != fingerprint:
            return "stale_original_review"
        # This warns about converting subjective praise into objective
        # truth. It does not claim the original speaker never wrote it.
        if verdict == "entails" and _OPINION.search(claim):
            return "subjective_as_objective"
        # In particular, platform releases and spatial locations are
        # objective propositions, not subjective taste or praise.
        if reason == "subjective_opinion" and not _OPINION.search(claim):
            return "objective_labelled_opinion"
        if verdict == "entails" and _QUANTIFIED.search(claim):
            return "numeric_needs_corroboration"
        return "no_obvious_issue"

    def scan(self, *, limit: int = MAX_SCAN,
             policy_version: str = POLICY_VERSION) -> dict[str, object]:
        if policy_version != POLICY_VERSION:
            raise ValueError("Versi quality policy tidak didukung")
        records = self._review_rows(limit=limit)
        inserted = 0
        with self.knowledge._connect() as db:
            for record in records:
                (review_id, claim_id, verdict, reason,
                 evidence_fingerprint, *_rest) = record
                code = self.classify(record)
                # Frozen snapshot by policy version; never rewrite the
                # old judgement or previous quality assessment.
                row = db.execute(
                    "INSERT OR IGNORE INTO knowledge_review_quality "
                    "(review_id,claim_id,policy_version,evidence_fingerprint,"
                    "original_verdict,original_reason,code,checked_at) "
                    "VALUES(?,?,?,?,?,?,?,?)",
                    (review_id, claim_id, policy_version, evidence_fingerprint,
                     verdict, reason, code, int(time.time()))
                )
                inserted += row.rowcount
        return {"scanned": len(records), "new": inserted,
                "unchanged": len(records) - inserted}

    def list_quality(self, *, limit: int = MAX_SCAN,
                     policy_version: str = POLICY_VERSION
                     ) -> list[ReviewQuality]:
        if type(limit) is not int or not 1 <= limit <= MAX_SCAN:
            raise ValueError("Batas daftar kualitas harus 1-20")
        if policy_version != POLICY_VERSION:
            raise ValueError("Versi quality policy tidak didukung")
        with self.knowledge._connect() as db:
            rows = db.execute(
                "SELECT review_id,claim_id,original_verdict,original_reason,"
                "code,policy_version FROM knowledge_review_quality "
                "WHERE policy_version=? ORDER BY review_id DESC LIMIT ?",
                (policy_version, limit)
            ).fetchall()
        return [ReviewQuality(int(rid), int(cid), str(verdict), str(reason),
                              str(code), str(policy))
                for rid, cid, verdict, reason, code, policy in rows]

    def warnings_by_claim(self) -> dict[int, set[str]]:
        """Only previously persisted quality warnings; no LLM calls."""
        result: dict[int, set[str]] = {}
        for row in self.list_quality():
            if row.code != "no_obvious_issue":
                result.setdefault(row.claim_id, set()).add(row.code)
        return result

    def counts(self) -> dict[str, int]:
        with self.knowledge._connect() as db:
            rows = db.execute(
                "SELECT code,COUNT(*) FROM knowledge_review_quality "
                "WHERE policy_version=? GROUP BY code", (POLICY_VERSION,)
            ).fetchall()
        return {str(code): int(count) for code, count in rows}
