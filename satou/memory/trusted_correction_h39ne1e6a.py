"""H39-NE1E.6A — explicitly terminal-confirmed, LOCAL correction LEDGER.

This records an append-only *decision* between two existing user-owned
memory rows. It does not edit, hide, delete, rank or migrate either row and
it is NOT wired into the assistant, cloud or voice/tool command dispatch.

A direct interactive terminal (checked by main()) is the entry point for
approval. The Python API and temporary test fixtures are NOT an OS security
boundary or authorization for a future assistant/IPC caller.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import secrets
import sqlite3
import sys
import uuid

from satou.memory.evidence_shadow_h39ne1e import _Evidence
from satou.memory.evidence_shadow_v2_h39ne1e import (
    _has_phrase, _possible_conflict, _shared_named_subject,
)

_SUBJECT = re.compile(r"^[\w -]{4,60}$", re.UNICODE)
_RECEIPT = re.compile(r"^[0-9a-f]{32}$")
_MAX_HISTORY = 30


@dataclass(frozen=True)
class CorrectionPreview:
    legacy_id: int
    curated_id: int
    category: str
    subject: str = field(repr=False)
    legacy_value: str = field(repr=False)
    curated_title: str = field(repr=False)
    curated_content: str = field(repr=False)
    legacy_version: str = field(repr=False)
    curated_version: str = field(repr=False)

    def safe_log(self) -> str:
        """No source text, subject, IDs, versions or timestamps."""
        return f"[H39-NE1E.6A] eligible local correction preview category={self.category}; writes=0"


def _version(table: str, row: tuple) -> str:
    """Snapshot of EXACT source fields including updated_at, not precedence."""
    encoded = json.dumps([table, list(row)], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _subject(value: str) -> str:
    if (type(value) is not str or value != value.strip() or not _SUBJECT.fullmatch(value)
            or value[0] in "-_ " or value[-1] in "-_ "):
        raise ValueError("Invalid explicit subject")
    return value


def _id(value: int) -> int:
    if type(value) is not int or not 1 <= value <= 2_147_483_647:
        raise ValueError("Invalid record ID")
    return value


def _stamp() -> str:
    return datetime.now(timezone.utc).isoformat()


class LocalCorrectionLedger:
    """Pure-local workflow, guarded by separate *trusted terminal* UI.

    Public calls to this class DO NOT establish genuine user consent.
    Only the main() terminal flow is intended for human approval, and
    even that is not a cryptographic identity/OS attestation.
    """

    def __init__(self, db_path: Path | str):
        supplied = Path(db_path).expanduser()
        if supplied.is_symlink():
            raise ValueError("Local database symlinks are not allowed")
        path = supplied.resolve(strict=True)
        if not path.is_file():
            raise ValueError("Local database must be an existing regular file")
        self._uri = path.as_uri() + "?mode=rw"

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self._uri, uri=True, timeout=2)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            yield db
        finally:
            db.close()

    @staticmethod
    def _load(db, legacy_id: int, curated_id: int, subject: str) -> CorrectionPreview:
        _id(legacy_id)
        _id(curated_id)
        subject = _subject(subject)
        legacy = db.execute(
            "SELECT id,owner,key,value,updated_at FROM companion_facts "
            "WHERE id=? AND owner='user' AND key IN ('project','likes')",
            (legacy_id,),
        ).fetchone()
        curated = db.execute(
            "SELECT id,scope,character,category,title,content,updated_at "
            "FROM managed_memory WHERE id=? AND scope='shared' AND character='' "
            "AND category IN ('project','preference')",
            (curated_id,),
        ).fetchone()
        if legacy is None or curated is None:
            raise ValueError("Both existing shared USER records are required")
        category = "project" if legacy[2] == "project" else "preference"
        if curated[3] != category:
            raise ValueError("Source categories differ")
        if (not isinstance(legacy[3], str) or not 2 <= len(legacy[3]) <= 150
                or not isinstance(curated[4], str) or not 2 <= len(curated[4]) <= 60
                or not isinstance(curated[5], str) or not 2 <= len(curated[5]) <= 280):
            raise ValueError("Malformed source records")
        a = _Evidence("legacy_fact", category, legacy[3])
        b = _Evidence("curated", category, curated[5], curated[4])
        if (not _has_phrase(a.text, subject.casefold())
                or not _has_phrase(b.title + " " + b.text, subject.casefold())
                or not _shared_named_subject(a, b)
                or not _possible_conflict(a, b)):
            raise ValueError("Not a uniquely matched current contradiction")
        return CorrectionPreview(
            legacy_id, curated_id, category, subject,
            legacy[3], curated[4], curated[5],
            _version("companion_facts", legacy),
            _version("managed_memory", curated),
        )

    def preview(self, legacy_id: int, curated_id: int, subject: str) -> CorrectionPreview:
        """READ ONLY: never adds tables or modifies memory."""
        with self._db() as db:
            return self._load(db, legacy_id, curated_id, subject)

    @staticmethod
    def _schema(db) -> None:
        db.execute("""
            CREATE TABLE IF NOT EXISTS memory_correction_events_h39ne1e6a (
                id INTEGER PRIMARY KEY,
                receipt TEXT NOT NULL UNIQUE,
                kind TEXT NOT NULL CHECK(kind IN ('confirm','revoke')),
                parent_id INTEGER REFERENCES memory_correction_events_h39ne1e6a(id),
                legacy_id INTEGER NOT NULL,
                curated_id INTEGER NOT NULL,
                legacy_version TEXT NOT NULL,
                curated_version TEXT NOT NULL,
                category TEXT NOT NULL CHECK(category IN ('project','preference')),
                effective_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                CHECK ((kind='confirm' AND parent_id IS NULL) OR
                       (kind='revoke' AND parent_id IS NOT NULL))
            )
        """)
        db.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS correction_one_revoke_per_confirmation_h39ne1e6a
            ON memory_correction_events_h39ne1e6a(parent_id)
            WHERE kind='revoke'
        """)
        db.execute("""
            CREATE TRIGGER IF NOT EXISTS correction_block_update_h39ne1e6a
            BEFORE UPDATE ON memory_correction_events_h39ne1e6a
            BEGIN SELECT RAISE(ABORT, 'Correction history is append-only'); END
        """)
        db.execute("""
            CREATE TRIGGER IF NOT EXISTS correction_block_delete_h39ne1e6a
            BEFORE DELETE ON memory_correction_events_h39ne1e6a
            BEGIN SELECT RAISE(ABORT, 'Correction history is append-only'); END
        """)

    def _confirm_after_terminal_review(self, preview: CorrectionPreview) -> str:
        """Internal write used ONLY after external terminal human review.

        Re-read both source rows under one RESERVED SQLite transaction to
        reject edits performed between displaying preview and committing.
        """
        if type(preview) is not CorrectionPreview:
            raise ValueError("Invalid local correction preview")
        with self._db() as db:
            with db:
                self._schema(db)
            with db:
                db.execute("BEGIN IMMEDIATE")
                current = self._load(db, preview.legacy_id, preview.curated_id, preview.subject)
                if current != preview:
                    raise ValueError("Source records changed after preview; refresh")
                active = db.execute("""
                    SELECT 1 FROM memory_correction_events_h39ne1e6a c
                    WHERE c.kind='confirm' AND c.legacy_id=?
                      AND NOT EXISTS (SELECT 1 FROM memory_correction_events_h39ne1e6a r
                                      WHERE r.kind='revoke' AND r.parent_id=c.id)
                    LIMIT 1
                """, (preview.legacy_id,)).fetchone()
                if active:
                    raise ValueError("An active correction already covers this legacy fact")
                receipt = uuid.uuid4().hex
                now = _stamp()
                db.execute("""
                    INSERT INTO memory_correction_events_h39ne1e6a
                    (receipt,kind,parent_id,legacy_id,curated_id,
                     legacy_version,curated_version,category,effective_at,created_at)
                    VALUES (?,'confirm',NULL,?,?,?,?,?,?,?)
                """, (receipt, preview.legacy_id, preview.curated_id,
                      preview.legacy_version, preview.curated_version,
                      preview.category, now, now))
                return receipt

    def _revoke_after_terminal_review(self, receipt: str) -> str:
        if type(receipt) is not str or not _RECEIPT.fullmatch(receipt):
            raise ValueError("Invalid correction receipt")
        with self._db() as db:
            with db:
                self._schema(db)
            with db:
                db.execute("BEGIN IMMEDIATE")
                original = db.execute("""
                    SELECT id,legacy_id,curated_id,legacy_version,curated_version,category
                    FROM memory_correction_events_h39ne1e6a
                    WHERE receipt=? AND kind='confirm'
                """, (receipt,)).fetchone()
                if original is None:
                    raise ValueError("Unknown or invalid confirmation receipt")
                revoked = db.execute("""
                    SELECT 1 FROM memory_correction_events_h39ne1e6a
                    WHERE kind='revoke' AND parent_id=?
                """, (original[0],)).fetchone()
                if revoked:
                    raise ValueError("Already revoked")
                undo_receipt = uuid.uuid4().hex
                now = _stamp()
                db.execute("""
                    INSERT INTO memory_correction_events_h39ne1e6a
                    (receipt,kind,parent_id,legacy_id,curated_id,
                     legacy_version,curated_version,category,effective_at,created_at)
                    VALUES (?,'revoke',?,?,?,?,?,?,?,?)
                """, (undo_receipt, *original, now, now))
                return undo_receipt

    def status(self, receipt: str) -> str:
        if type(receipt) is not str or not _RECEIPT.fullmatch(receipt):
            raise ValueError("Invalid correction receipt")
        with self._db() as db:
            try:
                row = db.execute("""
                    SELECT c.id,EXISTS(SELECT 1 FROM memory_correction_events_h39ne1e6a r
                                       WHERE r.kind='revoke' AND r.parent_id=c.id)
                    FROM memory_correction_events_h39ne1e6a c
                    WHERE c.receipt=? AND c.kind='confirm'
                """, (receipt,)).fetchone()
            except sqlite3.OperationalError as exc:
                if "no such table" in str(exc):
                    return "not_found"
                raise
        return "not_found" if row is None else ("revoked" if row[1] else "active_preview_only")

    def history(self, limit: int = 20) -> list[dict]:
        if type(limit) is not int or not 1 <= limit <= _MAX_HISTORY:
            raise ValueError("Invalid history limit")
        with self._db() as db:
            try:
                rows = db.execute("""
                    SELECT receipt,kind,legacy_id,curated_id,category,created_at
                    FROM memory_correction_events_h39ne1e6a
                    ORDER BY id DESC LIMIT ?
                """, (limit,)).fetchall()
            except sqlite3.OperationalError as exc:
                if "no such table" in str(exc):
                    return []
                raise
        return [dict(zip(("receipt", "kind", "legacy_id", "curated_id",
                          "category", "created_at"), row)) for row in rows]


def _interactive(ledger: LocalCorrectionLedger, command: str, *, old_id: int = 0,
                 new_id: int = 0, subject: str = "", receipt: str = "",
                 prompt=input, emit=print) -> str | None:
    """Terminal-only input/output wrapper; NEVER dispatch from AI/IPC."""
    if command == "confirm":
        preview = ledger.preview(old_id, new_id, subject)
        emit(f"LEGACY #{preview.legacy_id}: {preview.legacy_value}")
        emit(f"CURATED #{preview.curated_id} / {preview.curated_title}: {preview.curated_content}")
        emit("Ini menyimpan keputusan koreksi lokal saja. Memori & jawaban tetap tidak berubah.")
        nonce = secrets.token_hex(8)
        approval = f"CONFIRM {nonce}"
        emit(f"Ketik PERSIS '{approval}' untuk mencatat keputusan; lainnya membatalkan.")
        if prompt("Konfirmasi: ") != approval:
            emit("Dibatalkan; tidak ada keputusan baru.")
            return None
        return ledger._confirm_after_terminal_review(preview)
    if command == "undo":
        if ledger.status(receipt) != "active_preview_only":
            raise ValueError("Only an active confirmation may be revoked")
        nonce = secrets.token_hex(8)
        approval = f"REVOKE {nonce}"
        emit(f"Mencabut keputusan {receipt}. Catatan asli tidak akan berubah.")
        emit(f"Ketik PERSIS '{approval}' untuk mencatat pencabutan.")
        if prompt("Konfirmasi: ") != approval:
            emit("Dibatalkan; tidak ada keputusan baru.")
            return None
        return ledger._revoke_after_terminal_review(receipt)
    raise ValueError("Unknown interactive operation")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline, local memory correction LEDGER only")
    parser.add_argument("--db", required=True, help="existing local SQLite memory database")
    actions = parser.add_subparsers(dest="action", required=True)
    for action in ("preview", "confirm"):
        sp = actions.add_parser(action)
        sp.add_argument("--old-id", type=int, required=True)
        sp.add_argument("--new-id", type=int, required=True)
        sp.add_argument("--subject", required=True)
    undo = actions.add_parser("undo")
    undo.add_argument("--receipt", required=True)
    history = actions.add_parser("history")
    history.add_argument("--limit", type=int, default=20)
    try:
        args = parser.parse_args(argv)
        if args.action in {"confirm", "undo"} and not (sys.stdin.isatty() and sys.stdout.isatty()):
            print("Denied: a real interactive local terminal is required; no pipe/IPC/model approval.", file=sys.stderr)
            return 2
        ledger = LocalCorrectionLedger(args.db)
        if args.action == "preview":
            item = ledger.preview(args.old_id, args.new_id, args.subject)
            print(f"LEGACY #{item.legacy_id}: {item.legacy_value}")
            print(f"CURATED #{item.curated_id} / {item.curated_title}: {item.curated_content}")
            print("Read-only. No decision recorded and no memory changed.")
        elif args.action == "confirm":
            receipt = _interactive(ledger, "confirm", old_id=args.old_id,
                                   new_id=args.new_id, subject=args.subject)
            if receipt:
                print(f"Recorded local decision (NOT used by replies): {receipt}")
        elif args.action == "undo":
            receipt = _interactive(ledger, "undo", receipt=args.receipt)
            if receipt:
                print(f"Recorded local revocation: {receipt}")
        else:
            for entry in ledger.history(args.limit):
                print(f"{entry['kind']} {entry['receipt']} "
                      f"legacy#{entry['legacy_id']} curated#{entry['curated_id']} "
                      f"{entry['category']} {entry['created_at']}")
        return 0
    except (ValueError, OSError, sqlite3.Error, EOFError, KeyboardInterrupt):
        print("Correction action denied; inspect local records and retry. No source memory changed.",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())