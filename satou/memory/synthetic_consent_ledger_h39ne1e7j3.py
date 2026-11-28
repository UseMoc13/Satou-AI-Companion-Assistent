"""H39-NE1E.7J.3 — isolated SQLite consent ledger, FIXED SYNTHETIC DATA ONLY.

No production memory DB, arbitrary user text, chat, tools, files or Groq
requests. The sole writable path is a pre-existing directory beneath the
system temp root and a fixed test DB basename. Direct, local confirmation
must already have occurred in the J2 ephemeral controller before persisting.

The confirmation string passed here is NOT authenticated desktop consent.
A future UI/IPC integration requires separate trusted-event provenance.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import tempfile

from satou.memory.groq_memory_shadow_h39ne1e7i import fixed_case
from satou.memory.local_consent_prototype_h39ne1e7j2 import (
    LocalSyntheticConsentController,
)
from satou.memory.semantic_extraction_shadow_h39ne1e7b import _full_subject_span

DB_NAME = "h39_ne1e7j3_synthetic_only.sqlite3"
_ALLOWED_KINDS = frozenset(("project", "preference", "activity"))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _preview_digest(
    record_id: str, case_id: str, kind: str, subject: str,
    fingerprint: str, revision: int, share: bool,
) -> str:
    # A revision-bound preview checksum, NOT a password or user authentication.
    return sha256("\x00".join((
        record_id, case_id, kind, subject, fingerprint,
        str(revision), "1" if share else "0",
    )).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class SyntheticConsentSnapshot:
    record_id: str = field(repr=False)
    case_id: str
    character: str
    kind: str
    subject: str = field(repr=False)
    source_fingerprint: str = field(repr=False)
    share_with_groq: bool = False
    revision: int = 1
    preview_digest: str = field(default="", repr=False)


class SyntheticConsentLedger:
    """Durable SQLite only for a fixed synthetic test DB in a temp directory."""

    def __init__(self, path: Path, *, explicit_synthetic_test: bool = False):
        if explicit_synthetic_test is not True:
            raise PermissionError("synthetic_test_opt_in_required")
        if not isinstance(path, Path) or path.name != DB_NAME:
            raise PermissionError("unsupported_database_path")
        root = Path(tempfile.gettempdir()).resolve()
        if (path.is_symlink() or not path.parent.is_dir()
                or not path.parent.resolve().is_relative_to(root)
                or path.parent.resolve() == root):
            raise PermissionError("temporary_sandbox_required")
        self.path = path.resolve()
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS j3_consent_records(
                record_id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL UNIQUE,
                character TEXT NOT NULL CHECK(character='capri'),
                kind TEXT NOT NULL CHECK(kind IN ('project','preference','activity')),
                subject TEXT NOT NULL,
                source_fingerprint TEXT NOT NULL,
                share_with_groq INTEGER NOT NULL DEFAULT 0
                    CHECK(share_with_groq IN (0,1)),
                revision INTEGER NOT NULL DEFAULT 1 CHECK(revision >= 1),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS j3_tombstones(
                case_id TEXT PRIMARY KEY,
                deleted_at TEXT NOT NULL
            )""")

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.path, timeout=2)
        try:
            conn.execute("PRAGMA secure_delete=ON")
            conn.execute("PRAGMA foreign_keys=ON")
            # Avoid long-lived WAL sidecar files in this isolated test.
            conn.execute("PRAGMA journal_mode=DELETE")
            with conn:
                yield conn
        finally:
            conn.close()

    @staticmethod
    def _snapshot(row):
        record_id, case_id, character, kind, subject, fingerprint, share, rev = row
        return SyntheticConsentSnapshot(
            record_id, case_id, character, kind, subject, fingerprint,
            bool(share), rev,
            _preview_digest(record_id, case_id, kind, subject, fingerprint, rev,
                            bool(share)),
        )

    @staticmethod
    def _read_row(db, record_id):
        if type(record_id) is not str or not 12 <= len(record_id) <= 80:
            raise PermissionError("invalid_record_identifier")
        row = db.execute(
            "SELECT record_id,case_id,character,kind,subject,"
            "source_fingerprint,share_with_groq,revision "
            "FROM j3_consent_records WHERE record_id=?", (record_id,),
        ).fetchone()
        if row is None:
            raise PermissionError("unknown_or_deleted_record")
        return row

    def persist_from_local_review(
        self, controller: LocalSyntheticConsentController, record_id: str, *,
        confirmation: str, expected_source_fingerprint: str,
    ) -> SyntheticConsentSnapshot:
        if (confirmation != "PERSISTIR SIMULASI"
                or type(controller) is not LocalSyntheticConsentController):
            raise PermissionError("trusted_local_confirmation_required")
        record = controller.status(record_id)
        if (record.record_id != record_id or record.status != "locally_confirmed"
                or record.share_with_groq or type(record.kind) is not str
                or record.kind not in _ALLOWED_KINDS
                or type(record.subject) is not str
                or type(expected_source_fingerprint) is not str
                or record.source_fingerprint != expected_source_fingerprint):
            raise PermissionError("invalid_local_record_or_preview")
        # Fixed 7H case is the ONLY allowed source. Never take personal text
        # from an LLM verdict, device tools, or an untrusted external caller.
        try:
            case = fixed_case(record.case_id)
        except ValueError:
            raise PermissionError("unsupported_synthetic_source") from None
        expected = sha256(
            (case.ident + "\x00" + case.utterance).encode("utf-8")
        ).hexdigest()
        if (record.source_fingerprint != expected
                or not _full_subject_span(case.utterance, record.subject)):
            raise PermissionError("source_provenance_mismatch")
        now = _now()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute(
                "SELECT 1 FROM j3_tombstones WHERE case_id=?",
                (case.ident,),
            ).fetchone():
                raise PermissionError("synthetic_case_tombstoned")
            if db.execute(
                "SELECT 1 FROM j3_consent_records WHERE case_id=?",
                (case.ident,),
            ).fetchone():
                raise PermissionError("duplicate_synthetic_memory")
            try:
                db.execute(
                    "INSERT INTO j3_consent_records("
                    "record_id,case_id,character,kind,subject,"
                    "source_fingerprint,share_with_groq,revision,"
                    "created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (record.record_id, case.ident, "capri", record.kind,
                     record.subject, expected, 0, 1, now, now),
                )
            except sqlite3.IntegrityError:
                raise PermissionError("duplicate_or_conflicting_record") from None
            row = self._read_row(db, record.record_id)
        return self._snapshot(row)

    def get(self, record_id: str) -> SyntheticConsentSnapshot:
        with self._connect() as db:
            return self._snapshot(self._read_row(db, record_id))

    def _change(
        self, record_id: str, *, confirmation: str,
        expected_revision: int, expected_preview_digest: str,
        action: str,
    ) -> SyntheticConsentSnapshot | None:
        if (type(expected_revision) is not int or expected_revision < 1
                or type(expected_preview_digest) is not str):
            raise PermissionError("invalid_revision_or_preview")
        expected_action = {
            "share": "BAGIKAN KE GROQ",
            "revoke": "CABUT IZIN",
            "delete": "HAPUS",
        }[action]
        if confirmation != expected_action:
            raise PermissionError("explicit_action_required")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            old = self._snapshot(self._read_row(db, record_id))
            if (old.revision != expected_revision
                    or old.preview_digest != expected_preview_digest):
                raise PermissionError("stale_or_mismatched_preview")
            if action == "delete":
                db.execute(
                    "INSERT INTO j3_tombstones(case_id,deleted_at) VALUES(?,?)",
                    (old.case_id, _now()),
                )
                db.execute(
                    "DELETE FROM j3_consent_records WHERE record_id=?",
                    (record_id,),
                )
                return None
            requested = 1 if action == "share" else 0
            if old.share_with_groq == bool(requested):
                # No silent revision reset or historical permission bypass.
                return old
            db.execute(
                "UPDATE j3_consent_records SET share_with_groq=?,revision=?,"
                "updated_at=? WHERE record_id=? AND revision=?",
                (requested, old.revision + 1, _now(), record_id, old.revision),
            )
            row = self._read_row(db, record_id)
        return self._snapshot(row)

    def grant_cloud(self, record_id: str, *, confirmation: str,
                    expected_revision: int, expected_preview_digest: str):
        return self._change(
            record_id, confirmation=confirmation,
            expected_revision=expected_revision,
            expected_preview_digest=expected_preview_digest, action="share",
        )

    def revoke_cloud(self, record_id: str, *, confirmation: str,
                     expected_revision: int, expected_preview_digest: str):
        return self._change(
            record_id, confirmation=confirmation,
            expected_revision=expected_revision,
            expected_preview_digest=expected_preview_digest, action="revoke",
        )

    def delete_local(self, record_id: str, *, confirmation: str,
                     expected_revision: int, expected_preview_digest: str):
        return self._change(
            record_id, confirmation=confirmation,
            expected_revision=expected_revision,
            expected_preview_digest=expected_preview_digest, action="delete",
        )

    def counts(self) -> dict[str, int]:
        with self._connect() as db:
            active = db.execute(
                "SELECT count(*),coalesce(sum(share_with_groq),0)"
                " FROM j3_consent_records"
            ).fetchone()
            deleted = db.execute(
                "SELECT count(*) FROM j3_tombstones"
            ).fetchone()[0]
        return {"active": active[0], "share_opted_in": active[1],
                "tombstones": deleted, "cloud_requests": 0,
                "production_memory_writes": 0}
