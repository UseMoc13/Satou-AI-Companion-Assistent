"""Satou v5.13 phase 4: consent-only, append-only manual dependency reviews.

A manual review is a human hypothesis about *two saved source URLs*,
not a determination of truth, copying, or independent corroboration.
Candidate pairs come exclusively from the local bounded source graph.
Neither reading nor previewing creates the review table.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from dataclasses import dataclass

from satou.memory.knowledge import KnowledgeStore
from satou.research.source_clusters import (
    MAX_CLUSTER_SOURCES, _EDGE_REASONS, _source_fingerprint, _url_key,
    audit_source_clusters,
)
from satou.research.source_quality import _shared_window, _tokens

DECISIONS = frozenset({
    "possible_dependency", "insufficient_evidence", "rejected_hypothesis",
})
MAX_HISTORY = 20


@dataclass(frozen=True)
class PairSnapshot:
    source_a: int
    source_b: int
    reasons: tuple[str, ...]
    fingerprint: str


@dataclass(frozen=True)
class ReviewRecord:
    source_a: int
    source_b: int
    version: int
    decision: str
    reasons: tuple[str, ...]
    pair_fingerprint: str
    reviewed_at: int


@dataclass(frozen=True)
class ReviewPreview:
    snapshot: PairSnapshot
    decision: str
    expected_version: int
    changed: bool


@dataclass(frozen=True)
class ReviewListItem:
    snapshot: PairSnapshot
    version: int
    decision: str
    stale: bool


def _ids(a: int, b: int) -> tuple[int, int]:
    if (type(a) is not int or type(b) is not int
            or a <= 0 or b <= 0 or a == b):
        raise ValueError("Dua Source ID harus bilangan positif yang berbeda")
    return min(a, b), max(a, b)


def _exists(db: sqlite3.Connection) -> bool:
    return bool(db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' "
        "AND name='knowledge_source_dependency_reviews'"
    ).fetchone())


def _current(db: sqlite3.Connection, a: int, b: int) -> ReviewRecord | None:
    if not _exists(db):
        return None
    row = db.execute(
        "SELECT source_a,source_b,version,decision,reasons_json,"
        "pair_fingerprint,reviewed_at "
        "FROM knowledge_source_dependency_reviews "
        "WHERE source_a=? AND source_b=? "
        "ORDER BY version DESC LIMIT 1", (a, b)
    ).fetchone()
    if row is None:
        return None
    reasons = json.loads(row[4])
    return ReviewRecord(
        source_a=int(row[0]), source_b=int(row[1]), version=int(row[2]),
        decision=str(row[3]), reasons=tuple(reasons),
        pair_fingerprint=str(row[5]), reviewed_at=int(row[6])
    )


def _candidate(db: sqlite3.Connection, a: int, b: int) -> PairSnapshot | None:
    """Rebuild a two-URL signal from a consistent, <=20-URL DB snapshot.

    Called again *inside a write transaction* after the user's approval.
    No raw source content or private URL is persisted into review history.
    """
    rows = db.execute(
        "SELECT s.id,s.knowledge_id,s.url,s.source_title,k.excerpt "
        "FROM knowledge_sources s "
        "JOIN knowledge_items k ON k.id=s.knowledge_id "
        "ORDER BY s.id DESC LIMIT ?", (MAX_CLUSTER_SOURCES,)
    ).fetchall()
    by_id = {int(r[0]): r for r in rows}
    if a not in by_id or b not in by_id:
        return None
    left, right = by_id[a], by_id[b]
    reasons: set[str] = set()
    if int(left[1]) == int(right[1]):
        reasons.add("same_knowledge_item")
    elif _shared_window(_tokens(str(left[4])), _tokens(str(right[4]))):
        reasons.add("shared_12_word_run")

    # Manual signals are only used if their version is still tied to the
    # current saved URL/title, and their target is uniquely in this sample.
    annotations: dict[int, tuple[int, str | None, str, str]] = {}
    if db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' "
        "AND name='knowledge_source_provenance'"
    ).fetchone():
        for sid in (a, b):
            record = db.execute(
                "SELECT version,original_url,relationship,source_fingerprint "
                "FROM knowledge_source_provenance "
                "WHERE source_id=? ORDER BY version DESC LIMIT 1",
                (sid,)
            ).fetchone()
            if record:
                annotations[sid] = (
                    int(record[0]), record[1], str(record[2]), str(record[3])
                )
    keys: dict[str, list[int]] = {}
    for sid, _, url, _, _ in rows:
        key = _url_key(str(url))
        if key is not None:
            keys.setdefault(key, []).append(int(sid))

    for src, dest in ((a, b), (b, a)):
        annotation = annotations.get(src)
        if not annotation:
            continue
        _, original_url, relation, fingerprint = annotation
        saved = by_id[src]
        if fingerprint != _source_fingerprint(
                src, int(saved[1]), str(saved[2]), str(saved[3])):
            continue
        if relation not in ("possible_reprint", "possible_citation"):
            continue
        target = _url_key(str(original_url)) if original_url else None
        if target is not None and keys.get(target) == [dest]:
            reasons.add("manual_" + relation)
    if not reasons:
        return None
    ordered = tuple(r for r in _EDGE_REASONS if r in reasons)
    payload = [
        [int(row[0]), int(row[1]), str(row[2]), str(row[3]),
         hashlib.sha256(str(row[4]).encode("utf-8")).hexdigest()]
        for row in (left, right)
    ]
    # Include the current versions of both manual annotations so a
    # provenance edit during consent invalidates the earlier preview.
    state = [payload, list(ordered), [
        [sid, annotations[sid][0]] if sid in annotations else [sid, 0]
        for sid in (a, b)
    ]]
    digest = hashlib.sha256(json.dumps(
        state, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")).hexdigest()
    return PairSnapshot(a, b, ordered, digest)


class DependencyReviewStore:
    """Scoped to saved public source URL IDs; no network/model operations."""

    def __init__(self, knowledge: KnowledgeStore):
        self.knowledge = knowledge

    def stats(self) -> dict[str, int]:
        candidates = audit_source_clusters(self.knowledge)
        with self.knowledge._connect() as db:
            if _exists(db):
                total = int(db.execute(
                    "SELECT COUNT(*) FROM knowledge_source_dependency_reviews"
                ).fetchone()[0])
                pairs = int(db.execute(
                    "SELECT COUNT(*) FROM (SELECT source_a,source_b "
                    "FROM knowledge_source_dependency_reviews "
                    "GROUP BY source_a,source_b)"
                ).fetchone()[0])
            else:
                total = pairs = 0
        return {
            "candidates": len(candidates.edges),
            "pairs_reviewed": pairs, "revisions": total,
        }

    def list_candidates(self, limit: int = 20) -> tuple[int, list[ReviewListItem]]:
        if type(limit) is not int or not 1 <= limit <= MAX_HISTORY:
            raise ValueError("Batas daftar harus 1-20")
        candidates = audit_source_clusters(self.knowledge)
        items: list[ReviewListItem] = []
        with self.knowledge._connect() as db:
            for edge in candidates.edges[:limit]:
                snapshot = _candidate(db, edge.source_a, edge.source_b)
                if snapshot is None:
                    continue
                previous = _current(db, edge.source_a, edge.source_b)
                items.append(ReviewListItem(
                    snapshot=snapshot,
                    version=previous.version if previous else 0,
                    decision=previous.decision if previous else "belum_direview",
                    stale=bool(previous and
                               previous.pair_fingerprint != snapshot.fingerprint)
                ))
        return len(candidates.edges), items

    def show(self, source_a: int, source_b: int,
             limit: int = 10) -> tuple[PairSnapshot | None, list[ReviewRecord]]:
        a, b = _ids(source_a, source_b)
        if type(limit) is not int or not 1 <= limit <= MAX_HISTORY:
            raise ValueError("Batas riwayat harus 1-20")
        with self.knowledge._connect() as db:
            snapshot = _candidate(db, a, b)
            if not _exists(db):
                return snapshot, []
            rows = db.execute(
                "SELECT source_a,source_b,version,decision,reasons_json,"
                "pair_fingerprint,reviewed_at "
                "FROM knowledge_source_dependency_reviews "
                "WHERE source_a=? AND source_b=? "
                "ORDER BY version DESC LIMIT ?", (a, b, limit)
            ).fetchall()
        history = [
            ReviewRecord(
                int(row[0]), int(row[1]), int(row[2]), str(row[3]),
                tuple(json.loads(row[4])), str(row[5]), int(row[6])
            ) for row in rows
        ]
        return snapshot, history

    def preview(self, source_a: int, source_b: int,
                decision: str) -> ReviewPreview:
        a, b = _ids(source_a, source_b)
        if type(decision) is not str or decision not in DECISIONS:
            raise ValueError("Pilihan peninjauan tidak valid")
        with self.knowledge._connect() as db:
            snapshot = _candidate(db, a, b)
            if snapshot is None:
                raise ValueError("Pasangan bukan kandidat pada 20 URL terbaru")
            previous = _current(db, a, b)
        same = bool(previous and previous.decision == decision
                    and previous.pair_fingerprint == snapshot.fingerprint)
        return ReviewPreview(
            snapshot=snapshot,
            decision=decision,
            expected_version=previous.version if previous else 0,
            changed=not same,
        )

    def commit(self, preview: ReviewPreview, *, approved: bool) -> bool:
        """Append one version *only after* exact manual permission.

        Stale source text/URL, annotation revisions or concurrent review edits
        invalidate the preview and require a new explicit approval.
        """
        if type(preview) is not ReviewPreview or approved is not True:
            raise ValueError("Persetujuan YA eksplisit diperlukan")
        if preview.decision not in DECISIONS:
            raise ValueError("Keputusan tidak valid")
        a, b = _ids(preview.snapshot.source_a, preview.snapshot.source_b)
        with self.knowledge._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            current = _candidate(db, a, b)
            if (current is None or
                    current.fingerprint != preview.snapshot.fingerprint or
                    current.reasons != preview.snapshot.reasons):
                raise ValueError("Indikasi sumber berubah selama persetujuan")
            previous = _current(db, a, b)
            version = previous.version if previous else 0
            if version != preview.expected_version:
                raise ValueError("Riwayat pasangan berubah selama persetujuan")
            if (previous and previous.decision == preview.decision
                    and previous.pair_fingerprint == current.fingerprint):
                return False
            if not preview.changed:
                return False
            # Schema is additive and created ONLY after consent.
            db.execute(
                "CREATE TABLE IF NOT EXISTS knowledge_source_dependency_reviews ("
                "id INTEGER PRIMARY KEY,"
                "source_a INTEGER NOT NULL "
                "REFERENCES knowledge_sources(id) ON DELETE CASCADE,"
                "source_b INTEGER NOT NULL "
                "REFERENCES knowledge_sources(id) ON DELETE CASCADE,"
                "version INTEGER NOT NULL CHECK(version>=1),"
                "decision TEXT NOT NULL CHECK(decision IN "
                "('possible_dependency','insufficient_evidence',"
                "'rejected_hypothesis')),"
                "reasons_json TEXT NOT NULL,"
                "pair_fingerprint TEXT NOT NULL,"
                "method TEXT NOT NULL CHECK(method='manual_unverified'),"
                "reviewed_at INTEGER NOT NULL,"
                "CHECK(source_a<source_b),"
                "UNIQUE(source_a,source_b,version))"
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS knowledge_dependency_review_latest "
                "ON knowledge_source_dependency_reviews "
                "(source_a,source_b,version DESC)"
            )
            db.execute(
                "INSERT INTO knowledge_source_dependency_reviews "
                "(source_a,source_b,version,decision,reasons_json,"
                "pair_fingerprint,method,reviewed_at) "
                "VALUES(?,?,?,?,?,?,'manual_unverified',?)",
                (a, b, version + 1, preview.decision,
                 json.dumps(list(current.reasons)), current.fingerprint,
                 int(time.time()))
            )
        return True
