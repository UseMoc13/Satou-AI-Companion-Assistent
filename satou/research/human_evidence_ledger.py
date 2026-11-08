"""Satou v5.17-E2: append-only human assessment of ONE claim/evidence link.

This is a *human judgement about the relationship between a stored
candidate and one existing quote*, NOT verified truth. No model,
internet search, cloud, memory, provenance or original claim/status
is changed. All read paths use SQLite mode=ro without schema init.
Table creation and inserts occur only in commit(approved=True), after
an explicit CLI "YA" response and a separate default-OFF setting.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

DECISIONS = frozenset({"supports_quote", "contradicts_quote", "insufficient_quote"})
_MAX_HISTORY = 20
_MAX_LINKS = 40
_TABLE = "knowledge_human_evidence_ledger"
_REQUIRED = frozenset({
    "knowledge_items", "knowledge_sources",
    "knowledge_claims", "knowledge_claim_evidence",
})


@dataclass(frozen=True)
class EvidenceSnapshot:
    claim_id: int
    evidence_id: int
    knowledge_id: int
    claim: str
    quote: str
    excerpt: str
    title: str
    source_hosts: tuple[str, ...]
    source_count: int
    quote_in_excerpt: bool
    fingerprint: str


@dataclass(frozen=True)
class LedgerRecord:
    version: int
    decision: str
    evidence_fingerprint: str
    reviewed_at: int
    current: bool


@dataclass(frozen=True)
class LedgerPreview:
    snapshot: EvidenceSnapshot
    decision: str
    expected_version: int
    changed: bool


def _positive_id(value: int) -> int:
    if type(value) is not int or not 1 <= value <= 2_147_483_647:
        raise ValueError("Claim/Evidence ID harus angka positif.")
    return value


def _limit(value: int) -> int:
    if type(value) is not int or not 1 <= value <= _MAX_HISTORY:
        raise ValueError("Batas riwayat harus 1-20.")
    return value


def _readable_path(settings) -> Path | None:
    if not getattr(settings, "knowledge_enabled", False):
        return None
    folder = getattr(settings, "data_dir", None)
    if not isinstance(folder, (str, Path)):
        return None
    base = Path(folder)
    path = base / "satou_knowledge.db"
    if base.is_symlink() or path.is_symlink() or not path.is_file():
        return None
    try:
        if not 0 < path.stat().st_size <= 128 * 1024 * 1024:
            return None
    except OSError:
        return None
    return path


def _safe_host(url: str) -> str:
    from urllib.parse import urlsplit
    try:
        part = urlsplit(url)
        if part.scheme != "https" or not part.hostname:
            return "untrusted_url"
        # Hostnames alone can be used to orient human reviewers but
        # NEVER count as independently corroborating evidence.
        name = part.hostname.lower()
        if len(name) > 100 or not re.fullmatch(r"[a-z0-9.-]+", name):
            return "untrusted_url"
        return name
    except ValueError:
        return "untrusted_url"


def _fingerprint(fields: tuple, sources: list[tuple]) -> str:
    # Includes claim text + status, exact quote, stored excerpt/version,
    # all linked source metadata (not just one URL).
    packed = json.dumps([fields, sources], ensure_ascii=False,
                        separators=(",", ":"), default=str)
    return hashlib.sha256(packed.encode("utf-8")).hexdigest()


def _table_exists(db: sqlite3.Connection) -> bool:
    return bool(db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (_TABLE,)
    ).fetchone())


def _schema_ready(db: sqlite3.Connection) -> bool:
    tables = {str(row[0]) for row in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    )}
    return _REQUIRED <= tables


def _snapshot(db: sqlite3.Connection, claim_id: int,
              evidence_id: int) -> EvidenceSnapshot | None:
    if not _schema_ready(db):
        return None
    row = db.execute(
        "SELECT c.id,e.id,k.id,c.claim_key,c.claim_text,c.status,"
        "e.quote,k.fingerprint,k.title,k.excerpt,k.fresh_until "
        "FROM knowledge_claim_evidence e "
        "JOIN knowledge_claims c ON c.id=e.claim_id "
        "JOIN knowledge_items k ON k.id=e.knowledge_id "
        "WHERE c.id=? AND e.id=?",
        (claim_id, evidence_id),
    ).fetchone()
    if row is None:
        return None
    sources = db.execute(
        "SELECT s.id,s.url,s.source_title,s.first_seen_at,s.last_seen_at "
        "FROM knowledge_sources s WHERE s.knowledge_id=? "
        "ORDER BY s.id LIMIT ?",
        (row[2], _MAX_LINKS + 1),
    ).fetchall()
    if len(sources) > _MAX_LINKS:
        raise ValueError("Terlalu banyak sumber; tinjau secara terpisah.")
    claim, status, quote, title, excerpt = (
        str(row[4]), str(row[5]), str(row[6]), str(row[8]), str(row[9]),
    )
    fingerprint = _fingerprint(tuple(row), [tuple(x) for x in sources])
    quote_in_excerpt = bool(quote.strip() and
                            " ".join(quote.split()).casefold()
                            in " ".join(excerpt.split()).casefold())
    return EvidenceSnapshot(
        claim_id=int(row[0]), evidence_id=int(row[1]),
        knowledge_id=int(row[2]), claim=claim, quote=quote,
        excerpt=excerpt, title=title,
        source_hosts=tuple(sorted(set(_safe_host(str(x[1])) for x in sources))),
        source_count=len(sources), quote_in_excerpt=quote_in_excerpt,
        fingerprint=fingerprint,
    )


def _latest(db: sqlite3.Connection, claim_id: int,
            evidence_id: int) -> tuple[int, str, str] | None:
    if not _table_exists(db):
        return None
    row = db.execute(
        f"SELECT version,decision,evidence_fingerprint FROM {_TABLE} "
        "WHERE claim_id=? AND claim_evidence_id=? "
        "ORDER BY version DESC LIMIT 1",
        (claim_id, evidence_id),
    ).fetchone()
    return (int(row[0]), str(row[1]), str(row[2])) if row else None


def _ensure_table(db: sqlite3.Connection) -> None:
    # Only invoked after approved=True, inside BEGIN IMMEDIATE.
    db.execute(
        f"CREATE TABLE IF NOT EXISTS {_TABLE} ("
        "id INTEGER PRIMARY KEY,"
        "claim_id INTEGER NOT NULL REFERENCES knowledge_claims(id) ON DELETE CASCADE,"
        "claim_evidence_id INTEGER NOT NULL "
        "REFERENCES knowledge_claim_evidence(id) ON DELETE CASCADE,"
        "version INTEGER NOT NULL CHECK(version >= 1),"
        "decision TEXT NOT NULL CHECK(decision IN "
        "('supports_quote','contradicts_quote','insufficient_quote')),"
        "evidence_fingerprint TEXT NOT NULL,"
        "method TEXT NOT NULL CHECK(method='human_unverified'),"
        "reviewed_at INTEGER NOT NULL,"
        "UNIQUE(claim_id,claim_evidence_id,version))"
    )


class HumanEvidenceLedger:
    def __init__(self, settings):
        self.settings = settings

    def _path(self) -> Path:
        path = _readable_path(self.settings)
        if path is None:
            raise ValueError("Knowledge DB tidak ada atau dinonaktifkan.")
        return path

    def _ro(self):
        db = sqlite3.connect(self._path().absolute().as_uri() + "?mode=ro",
                             uri=True, timeout=2.0)
        db.execute("PRAGMA query_only=ON")
        return db

    def inspect(self, claim_id: int, evidence_id: int) -> EvidenceSnapshot:
        claim_id, evidence_id = _positive_id(claim_id), _positive_id(evidence_id)
        with closing(self._ro()) as db:
            result = _snapshot(db, claim_id, evidence_id)
        if result is None:
            raise ValueError("Pasangan klaim dan bukti tidak ditemukan.")
        return result

    def preview(self, claim_id: int, evidence_id: int,
                decision: str) -> LedgerPreview:
        if type(decision) is not str or decision not in DECISIONS:
            raise ValueError("Pilihan review E2 tidak valid.")
        claim_id, evidence_id = _positive_id(claim_id), _positive_id(evidence_id)
        with closing(self._ro()) as db:
            evidence = _snapshot(db, claim_id, evidence_id)
            if evidence is None:
                raise ValueError("Pasangan klaim-bukti tidak tersedia.")
            previous = _latest(db, claim_id, evidence_id)
        if (decision == "supports_quote"
                and (not evidence.quote_in_excerpt or evidence.source_count == 0)):
            raise ValueError("Kutipan tidak lengkap/tautan tidak ada; "
                             "tidak boleh diberi label mendukung.")
        version = previous[0] if previous else 0
        unchanged = bool(previous and previous[1] == decision
                         and previous[2] == evidence.fingerprint)
        return LedgerPreview(evidence, decision, version, not unchanged)

    def status(self) -> tuple[int, int, int]:
        """Aggregate only: row count, distinct reviewed links, stale latest.
        Does not initialize the ledger or verify any claims.
        """
        with closing(self._ro()) as db:
            if not _table_exists(db):
                return 0, 0, 0
            rows = db.execute(
                f"SELECT claim_id,claim_evidence_id,version,"
                f"evidence_fingerprint FROM {_TABLE} "
                "ORDER BY claim_id,claim_evidence_id,version DESC "
                "LIMIT 2000"
            ).fetchall()
            unique = {}
            for cid, eid, ver, fingerprint in rows:
                unique.setdefault((cid, eid), fingerprint)
            stale = sum(
                (snap is None or snap.fingerprint != fingerprint)
                for (cid, eid), fingerprint in unique.items()
                for snap in (_snapshot(db, int(cid), int(eid)),)
            )
        return len(rows), len(unique), stale

    def history(self, claim_id: int, evidence_id: int,
                limit: int = 10) -> list[LedgerRecord]:
        claim_id, evidence_id = _positive_id(claim_id), _positive_id(evidence_id)
        limit = _limit(limit)
        with closing(self._ro()) as db:
            if not _table_exists(db):
                return []
            current = _snapshot(db, claim_id, evidence_id)
            rows = db.execute(
                f"SELECT version,decision,evidence_fingerprint,reviewed_at "
                f"FROM {_TABLE} WHERE claim_id=? AND claim_evidence_id=? "
                "ORDER BY version DESC LIMIT ?",
                (claim_id, evidence_id, limit),
            ).fetchall()
        return [
            LedgerRecord(int(v), str(d), str(fp), int(stamp),
                         bool(current and current.fingerprint == fp))
            for v, d, fp, stamp in rows
        ]

    def commit(self, preview: LedgerPreview, *, approved: bool) -> bool:
        """Append a manual judgement *only* after exact explicit approval.

        Stale evidence, concurrent edits and stale reviews fail closed.
        No preexisting knowledge/claim/status/provenance tables modified.
        """
        if type(preview) is not LedgerPreview or approved is not True:
            raise ValueError("Persetujuan eksplisit diperlukan.")
        if not getattr(self.settings, "evidence_ledger_write_enabled", False):
            raise ValueError("E2 write belum diaktifkan oleh pengguna.")
        if preview.decision not in DECISIONS:
            raise ValueError("Keputusan tidak valid.")
        s = preview.snapshot
        _positive_id(s.claim_id); _positive_id(s.evidence_id)
        with closing(sqlite3.connect(
            self._path().absolute().as_uri() + "?mode=rw",
            uri=True, timeout=3.0,
        )) as db:
            db.execute("PRAGMA foreign_keys=ON")
            try:
                db.execute("BEGIN IMMEDIATE")
                current = _snapshot(db, s.claim_id, s.evidence_id)
                if current is None or current.fingerprint != s.fingerprint:
                    raise ValueError("Klaim atau sumber telah berubah.")
                latest = _latest(db, s.claim_id, s.evidence_id)
                version = latest[0] if latest else 0
                if version != preview.expected_version:
                    raise ValueError("Versi review berubah selama persetujuan.")
                if (preview.decision == "supports_quote"
                        and (not current.quote_in_excerpt
                             or current.source_count == 0)):
                    raise ValueError("Bukti tidak mendukung pilihan.")
                if (latest and latest[1] == preview.decision
                        and latest[2] == current.fingerprint):
                    db.rollback()
                    return False
                if not preview.changed:
                    db.rollback()
                    return False
                _ensure_table(db)
                db.execute(
                    f"INSERT INTO {_TABLE} "
                    "(claim_id,claim_evidence_id,version,decision,"
                    "evidence_fingerprint,method,reviewed_at) "
                    "VALUES(?,?,?,?,?,'human_unverified',?)",
                    (s.claim_id, s.evidence_id, version + 1,
                     preview.decision, current.fingerprint, int(time.time())),
                )
                db.commit()
            except Exception:
                db.rollback()
                raise
        return True
