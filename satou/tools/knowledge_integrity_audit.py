"""v5.17-E1: read-only local knowledge coverage audit, NOT fact verification.

Uses SQLite read-only URI and never initializes KnowledgeStore: no new DB,
schema, cache, model calls, internet access, consent, or personal data output.
Freshness, number of URLs, and vector index coverage are NOT truth scores.
"""
from __future__ import annotations

import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

from satou.memory.knowledge import KnowledgeStore


class ReadonlyKnowledgeStore(KnowledgeStore):
    """Existing SQLite store through read-only connections, no DDL.

    Needed by E1's optional human-approved local context probe.
    It deliberately bypasses KnowledgeStore.__init__ (which creates
    tables). The production store continues to work unchanged.
    """

    def __init__(self, existing_path: Path):
        path = Path(existing_path)
        if path.is_symlink() or path.parent.is_symlink() or not path.is_file():
            raise ValueError("Database read-only tidak tersedia.")
        self.path = path

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(
            self.path.absolute().as_uri() + "?mode=ro", uri=True, timeout=1.0
        )
        try:
            db.execute("PRAGMA query_only=ON")
            yield db
        finally:
            db.close()


def knowledge_integrity_audit(settings, *, now: int | None = None) -> tuple[str, ...]:
    """Safe aggregate audit of an *existing* local knowledge DB.

    Do not expose file paths, titles, excerpts, original URLs, query text,
    publisher claims or private evidence. Treat any malformed/unavailable DB
    as an unknown state rather than "zero invalid sources".
    """
    if not getattr(settings, "knowledge_enabled", False):
        return ("[Satou] Knowledge Audit: tidak aktif (knowledge OFF).",
                "  Tidak ada database dibaca atau dibuat.")
    directory = getattr(settings, "data_dir", None)
    if not isinstance(directory, (str, Path)):
        return ("[Satou] Knowledge Audit: direktori data tidak tersedia.",)
    base = Path(directory)
    path = base / "satou_knowledge.db"
    # Path access is user-local; do not follow a symlink to a different DB.
    if base.is_symlink() or path.is_symlink():
        return ("[Satou] Knowledge Audit: path symlink ditolak (baca-saja).",)
    if not path.is_file():
        return ("[Satou] Knowledge Audit: database knowledge belum ada.",
                "  Tidak ada file atau tabel dibuat.")
    try:
        size = path.stat().st_size
    except OSError:
        return ("[Satou] Knowledge Audit: database tidak dapat dibaca.",)
    if not 0 < size <= 128 * 1024 * 1024:
        return ("[Satou] Knowledge Audit: ukuran database tidak didukung.",)
    stamp = int(time.time()) if now is None else int(now)
    try:
        # .as_uri handles Windows paths safely and encodes special chars.
        # sqlite3.Connection.__exit__ commits/rolls back but DOES NOT
        # close the handle. Windows requires explicit close so temporary
        # SQLite DB files can be deleted immediately after read-only audit.
        # closing() also closes on early return and failed SQL statements.
        with closing(sqlite3.connect(
            path.absolute().as_uri() + "?mode=ro",
            uri=True, timeout=1.0,
        )) as db:
            db.execute("PRAGMA query_only=ON")
            tables = {row[0] for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )}
            if not {"knowledge_items", "knowledge_sources"} <= tables:
                return ("[Satou] Knowledge Audit: skema knowledge tidak lengkap.",)
            count = db.execute(
                "SELECT COUNT(*), "
                "COALESCE(SUM(CASE WHEN fresh_until>? THEN 1 ELSE 0 END),0) "
                "FROM knowledge_items", (stamp,)
            ).fetchone()
            links = db.execute("SELECT COUNT(*) FROM knowledge_sources").fetchone()[0]
            orphan = db.execute(
                "SELECT COUNT(*) FROM knowledge_items k "
                "WHERE NOT EXISTS "
                "(SELECT 1 FROM knowledge_sources s WHERE s.knowledge_id=k.id)"
            ).fetchone()[0]
            # A URL with https is a transport property, not credibility.
            malformed = db.execute(
                "SELECT COUNT(*) FROM knowledge_sources "
                "WHERE url IS NULL OR lower(url) NOT LIKE 'https://%'"
            ).fetchone()[0]
            indexed = None
            if "knowledge_embeddings" in tables:
                # Index totals are scoped to the configured embedding model.
                indexed = db.execute(
                    "SELECT COUNT(*) FROM knowledge_embeddings WHERE model=?",
                    (getattr(settings, "embed_model", "embeddinggemma"),)
                ).fetchone()[0]
    except (sqlite3.Error, ValueError, OSError, OverflowError):
        return ("[Satou] Knowledge Audit: gagal membaca data lokal; "
                "status kebenaran tidak diketahui.",)
    items, fresh = map(int, count)
    notes = [
        "[Satou] Knowledge Audit E1 — agregat BACA-SAJA, BUKAN verifikasi fakta:",
        f"  Catatan: {items} | tautan sumber: {int(links)}.",
        f"  Fresh: {fresh} | kedaluwarsa: {items - fresh} "
        "(umur data, bukan akurasi).",
        f"  Catatan tanpa tautan sumber: {int(orphan)}.",
        f"  Tautan non-HTTPS/invalid dasar: {int(malformed)}.",
    ]
    if indexed is not None:
        notes.append(
            f"  Vektor embedding model terpilih: {int(indexed)} "
            "(indeks pencarian, bukan bukti kebenaran)."
        )
    else:
        notes.append("  Vektor embedding: tabel belum tersedia.")
    notes.extend([
        "  Kredibilitas penerbit: BELUM DINILAI; "
        "URL berbeda tidak otomatis sumber independen.",
        "  Dukungan terhadap klaim akhir: BELUM DIPERIKSA.",
        "  Tidak ada sumber diberi label BENAR/TERVERIFIKASI otomatis.",
        "  Tidak ada model, web, SQLite write, atau data pribadi dicetak.",
    ])
    return tuple(notes)
