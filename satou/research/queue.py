"""SATOU v5.11 foundation: local-only, consent-neutral research queue.

No web client, cloud provider, subprocess, scheduler, or LLM in this
module. A queued job is NEVER authorization to initiate a network call.
"""
from __future__ import annotations

import hashlib
import re
import time
from dataclasses import dataclass

from satou.memory.claims import ClaimStore
from satou.memory.knowledge import KnowledgeStore
from satou.memory.review_quality import ReviewQualityStore

QUEUE_POLICY = "research-local-v1"
MAX_JOBS = 20
GAP_CODES = frozenset({
    "insufficient_evidence", "subjective_claim", "inconsistent_reason",
    "stale_evidence", "source_conflict", "unclear_scope",
})
STATUSES = frozenset({
    "queued_local", "needs_web_permission", "needs_human_review",
    "completed", "blocked", "cancelled", "failed",
})
# Only obvious high-risk strings. New web query generation, which is NOT
# implemented, must have additional fail-closed redaction/approval.
_PRIVATE = re.compile(
    r"(?:\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b|"
    r"\b(?:api[_ -]?key|access[_ -]?token|password|passwd|"
    r"secret|bearer)\s*[:=]\s*\S+|"
    r"\b[A-Za-z]:\\(?:Users|Documents|Desktop|AppData)\\|"
    r"\b\d{12,19}\b)", re.I,
)


@dataclass(frozen=True)
class ResearchJob:
    id: int
    claim_id: int
    gap_code: str
    state: str
    priority: int
    policy_version: str


class ResearchQueueStore:
    """Additive SQLite queue within existing satou_knowledge.db."""

    def __init__(self, knowledge: KnowledgeStore):
        self.knowledge = knowledge
        ClaimStore(knowledge)
        with knowledge._connect() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS knowledge_research_jobs ("
                "id INTEGER PRIMARY KEY,"
                "claim_id INTEGER NOT NULL "
                "REFERENCES knowledge_claims(id) ON DELETE CASCADE,"
                "claim_fingerprint TEXT NOT NULL,"
                "policy_version TEXT NOT NULL,"
                "gap_code TEXT NOT NULL CHECK(gap_code IN ("
                "'insufficient_evidence','subjective_claim',"
                "'inconsistent_reason','stale_evidence',"
                "'source_conflict','unclear_scope')),"
                "state TEXT NOT NULL CHECK(state IN ("
                "'queued_local','needs_web_permission','needs_human_review',"
                "'completed',"
                "'blocked','cancelled','failed')),"
                "priority INTEGER NOT NULL CHECK(priority BETWEEN 1 AND 5),"
                "created_at INTEGER NOT NULL,updated_at INTEGER NOT NULL,"
                "UNIQUE(claim_id,claim_fingerprint,policy_version,gap_code))"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS knowledge_research_events ("
                "id INTEGER PRIMARY KEY,"
                "job_id INTEGER NOT NULL "
                "REFERENCES knowledge_research_jobs(id) ON DELETE CASCADE,"
                "code TEXT NOT NULL CHECK(code IN ("
                "'queued','local_checked','cancelled')),"
                "created_at INTEGER NOT NULL)"
            )

    def _claim(self, claim_id: int) -> tuple[str, str]:
        if type(claim_id) is not int or claim_id < 1:
            raise ValueError("ID klaim harus angka positif")
        with self.knowledge._connect() as db:
            row = db.execute(
                "SELECT claim_text,status FROM knowledge_claims WHERE id=?",
                (claim_id,)
            ).fetchone()
        if row is None:
            raise ValueError("ID klaim tidak ditemukan")
        if row[1] != "candidate":
            raise ValueError("Hanya klaim candidate boleh masuk antrean")
        return str(row[0]), str(row[1])

    def gap(self, claim_id: int) -> str:
        claim, _ = self._claim(claim_id)
        if _PRIVATE.search(claim):
            raise ValueError("Klaim mungkin mengandung informasi pribadi")
        with self.knowledge._connect() as db:
            rows = db.execute(
                "SELECT r.id,r.claim_id,r.verdict,r.reason_code,"
                "r.evidence_fingerprint,c.claim_text,k.title,k.excerpt,e.quote "
                "FROM knowledge_evidence_reviews r "
                "JOIN knowledge_claims c ON c.id=r.claim_id "
                "JOIN knowledge_claim_evidence e ON e.id=r.claim_evidence_id "
                "JOIN knowledge_items k ON k.id=e.knowledge_id "
                "WHERE c.id=? ORDER BY r.id DESC LIMIT 20", (claim_id,)
            ).fetchall() if self._table_exists(db, "knowledge_evidence_reviews") else []
            stale = db.execute(
                "SELECT COUNT(*) FROM knowledge_claim_evidence e "
                "JOIN knowledge_items k ON k.id=e.knowledge_id "
                "WHERE e.claim_id=? AND k.fresh_until<=?",
                (claim_id, int(time.time()))
            ).fetchone()[0]
        for row in rows:
            quality = ReviewQualityStore.classify(row)
            if quality == "subjective_as_objective":
                return "subjective_claim"
            if quality == "objective_labelled_opinion":
                return "inconsistent_reason"
            if quality == "stale_original_review":
                return "unclear_scope"
        if stale:
            return "stale_evidence"
        return "insufficient_evidence"

    @staticmethod
    def _table_exists(db, name: str) -> bool:
        return db.execute(
            "SELECT EXISTS(SELECT 1 FROM sqlite_master "
            "WHERE type='table' AND name=?)", (name,)
        ).fetchone()[0] == 1

    def plan(self, claim_id: int) -> dict[str, object]:
        claim, _ = self._claim(claim_id)
        gap_code = self.gap(claim_id)
        # Search runs entirely against existing SQLite FTS5.
        # Return titles only; no extra source claim or web access.
        hits = self.knowledge.search(claim[:220], limit=3)
        return {
            "claim_id": claim_id, "gap_code": gap_code,
            "local_sources": len(hits),
            "titles": tuple(hit.title for hit in hits),
            "web_required": gap_code not in {
                "subjective_claim", "inconsistent_reason",
            },
            "human_review_required": gap_code in {
                "subjective_claim", "inconsistent_reason",
            },
        }

    def enqueue(self, claim_id: int, *, priority: int = 3) -> tuple[int, bool]:
        if type(priority) is not int or not 1 <= priority <= 5:
            raise ValueError("Prioritas harus 1-5")
        claim, _ = self._claim(claim_id)
        gap_code = self.gap(claim_id)
        fp = hashlib.sha256(claim.encode("utf-8")).hexdigest()
        stamp = int(time.time())
        with self.knowledge._connect() as db:
            row = db.execute(
                "INSERT OR IGNORE INTO knowledge_research_jobs "
                "(claim_id,claim_fingerprint,policy_version,gap_code,"
                "state,priority,created_at,updated_at) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (claim_id, fp, QUEUE_POLICY, gap_code,
                 "queued_local", priority, stamp, stamp)
            )
            item_id = db.execute(
                "SELECT id FROM knowledge_research_jobs WHERE "
                "claim_id=? AND claim_fingerprint=? AND "
                "policy_version=? AND gap_code=?",
                (claim_id, fp, QUEUE_POLICY, gap_code)
            ).fetchone()[0]
            if row.rowcount:
                db.execute(
                    "INSERT INTO knowledge_research_events "
                    "(job_id,code,created_at) VALUES(?,'queued',?)",
                    (item_id, stamp)
                )
        return int(item_id), bool(row.rowcount)

    def get(self, job_id: int) -> ResearchJob:
        if type(job_id) is not int or job_id < 1:
            raise ValueError("ID job harus angka positif")
        with self.knowledge._connect() as db:
            row = db.execute(
                "SELECT id,claim_id,gap_code,state,priority,policy_version "
                "FROM knowledge_research_jobs WHERE id=?", (job_id,)
            ).fetchone()
        if row is None:
            raise ValueError("Research job tidak ditemukan")
        return ResearchJob(int(row[0]), int(row[1]), str(row[2]),
                           str(row[3]), int(row[4]), str(row[5]))

    def local_check(self, job_id: int) -> dict[str, object]:
        """Explicit foreground CLI step; NEVER sends a web request."""
        item = self.get(job_id)
        if item.state in {"cancelled", "blocked", "completed", "failed"}:
            raise ValueError("Research job sudah tidak bisa diproses")
        # Recheck privacy, exact claim version and policy before processing.
        # A revised claim must be assigned a NEW job rather than silently
        # inheriting an old job's prior state.
        claim, _ = self._claim(item.claim_id)
        with self.knowledge._connect() as db:
            original_fp = db.execute(
                "SELECT claim_fingerprint FROM knowledge_research_jobs "
                "WHERE id=?", (job_id,)
            ).fetchone()[0]
        if (hashlib.sha256(claim.encode("utf-8")).hexdigest() != original_fp
                or item.policy_version != QUEUE_POLICY):
            raise ValueError("Klaim atau versi kebijakan berubah; buat job baru")
        # No saved query, source text or personal memory is sent anywhere.
        plan = self.plan(item.claim_id)
        if item.state == "queued_local":
            next_state = (
                "needs_human_review" if plan["human_review_required"]
                else "needs_web_permission"
            )
            stamp = int(time.time())
            with self.knowledge._connect() as db:
                cur = db.execute(
                    "UPDATE knowledge_research_jobs "
                    "SET state=?,updated_at=? "
                    "WHERE id=? AND state='queued_local'",
                    (next_state, stamp, job_id)
                )
                if cur.rowcount:
                    db.execute(
                        "INSERT INTO knowledge_research_events "
                        "(job_id,code,created_at) "
                        "VALUES(?,'local_checked',?)",
                        (job_id, stamp)
                    )
        return plan

    def cancel(self, job_id: int) -> bool:
        item = self.get(job_id)
        if item.state == "cancelled":
            return False
        if item.state in {"completed", "blocked", "failed"}:
            raise ValueError("Research job sudah final")
        stamp = int(time.time())
        with self.knowledge._connect() as db:
            result = db.execute(
                "UPDATE knowledge_research_jobs "
                "SET state='cancelled',updated_at=? "
                "WHERE id=? AND state IN "
                "('queued_local','needs_web_permission','needs_human_review')",
                (stamp, job_id)
            )
            if result.rowcount:
                db.execute(
                    "INSERT INTO knowledge_research_events "
                    "(job_id,code,created_at) "
                    "VALUES(?,'cancelled',?)",
                    (job_id, stamp)
                )
        return bool(result.rowcount)

    def list_jobs(self, limit: int = MAX_JOBS) -> list[ResearchJob]:
        if type(limit) is not int or not 1 <= limit <= MAX_JOBS:
            raise ValueError("Batas daftar job harus 1-20")
        with self.knowledge._connect() as db:
            rows = db.execute(
                "SELECT id,claim_id,gap_code,state,priority,policy_version "
                "FROM knowledge_research_jobs "
                "ORDER BY priority,id LIMIT ?", (limit,)
            ).fetchall()
        return [ResearchJob(int(rid),int(cid),str(gap),str(state),
                            int(priority),str(policy))
                for rid,cid,gap,state,priority,policy in rows]

    def stats(self) -> dict[str, int]:
        with self.knowledge._connect() as db:
            rows = db.execute(
                "SELECT state,COUNT(*) FROM knowledge_research_jobs "
                "GROUP BY state"
            ).fetchall()
        result = {status: 0 for status in sorted(STATUSES)}
        result.update({str(state): int(count) for state, count in rows})
        return result
