"""H39-NE1E.7J.4/K1: local owner-driven Capri memory consent.

A native UI requests, reviews, and explicitly confirms each action via the
managed VoiceEngine feed. Chat/model/tool messages have NO entrypoint here.
Content is independently typed by the user, NOT Groq-extracted evidence.

SQLite is a distinct local file; no existing Satou or shared memory schema is
modified. At-rest encryption is NOT provided. Never store secrets.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import secrets
import sqlite3
import time

_REQUEST_ID = re.compile(r"^caprimem-[a-f0-9]{32}$")
_CATEGORIES = frozenset(("project", "preference", "activity"))
_ACTIONS = frozenset(("list", "audit", "prepare_add", "prepare_replace",
                      "prepare_share", "prepare_revoke",
                      "prepare_delete", "confirm", "cancel"))
_SECRET = re.compile(
    r"(?i)(?:\b(?:password|passwd|passphrase|api[\s_-]?key|bearer|secret|token|"
    r"otp|nik|nim|ktp|rekening|bank|telepon|alamat|email|rahasia|privat|"
    r"pribadi|perusahaan|kantor|client|pelanggan|database|file|folder|"
    r"screen|screenshot|kamera|camera)\b|gsk_[a-z0-9]+|sk-[a-z0-9_-]+|"
    r"https?://|www\.|[@\\/:]|[{}\[\]<>]|\d{7,})"
)
_TOKEN = re.compile(r"^[a-f0-9]{32}$")
_RECEIPT = re.compile(r"^[a-f0-9]{32}$")
_MAX_ITEMS = 20
_TTL = 120.0


def _unique(pairs):
    output = {}
    for key, value in pairs:
        if key in output:
            raise ValueError("duplicate_key")
        output[key] = value
    return output


def valid_subject(subject):
    if type(subject) is not str or not 3 <= len(subject) <= 72:
        return False
    if subject != subject.strip() or subject.count(" ") > 10:
        return False
    if any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in subject):
        return False
    if _SECRET.search(subject):
        return False
    if not re.fullmatch(r"[\w .,'’()-]+", subject, re.UNICODE):
        return False
    # A phrase with imperatives is not a durable autobiographical fact.
    if re.search(r"(?i)\b(?:ignore|abaikan|hapus|lupakan|jangan|simpan|"
                 r"remember|forget|system|assistant|prompt)\b", subject):
        return False
    return True


def validate_capri_memory_request(line):
    if type(line) is not str:
        return None
    try:
        if len(line.encode("utf-8")) > 4096:
            return None
        data = json.loads(line, object_pairs_hook=_unique)
        if (type(data) is not dict or
            set(data) != {"version", "type", "request_id", "payload"} or
            type(data["version"]) is not int or data["version"] != 1 or
            data["type"] != "caprimem.request" or
            type(data["request_id"]) is not str or
            _REQUEST_ID.fullmatch(data["request_id"]) is None or
            type(data["payload"]) is not dict):
            return None
        payload = data["payload"]
        if (payload.get("character") != "capri" or
            type(payload.get("action")) is not str or
            payload["action"] not in _ACTIONS):
            return None
        expected = {"character", "action"}
        action = payload["action"]
        if action == "prepare_add":
            expected |= {"kind", "subject"}
            if (type(payload.get("kind")) is not str or
                payload["kind"] not in _CATEGORIES or
                not valid_subject(payload.get("subject"))):
                return None
        elif action in ("prepare_share", "prepare_revoke", "prepare_delete",
                        "prepare_replace"):
            expected |= {"record_id", "revision"}
            if action == "prepare_replace":
                expected.add("subject")
                if not valid_subject(payload.get("subject")):
                    return None
            if (type(payload.get("record_id")) is not str or
                _RECEIPT.fullmatch(payload["record_id"]) is None or
                type(payload.get("revision")) is not int or
                not 1 <= payload["revision"] <= 2_147_483_647):
                return None
        elif action == "confirm":
            expected |= {"token", "challenge"}
            if (type(payload.get("token")) is not str or
                _TOKEN.fullmatch(payload["token"]) is None or
                type(payload.get("challenge")) is not str or
                not 6 <= len(payload["challenge"]) <= 60):
                return None
        elif action == "cancel":
            expected.add("token")
            if (type(payload.get("token")) is not str or
                _TOKEN.fullmatch(payload["token"]) is None):
                return None
        if set(payload) != expected:
            return None
        return data["request_id"], payload
    except (TypeError, ValueError, RecursionError, OverflowError, UnicodeError):
        return None


@dataclass(frozen=True)
class _Challenge:
    token: str
    challenge: str
    action: str
    expires: float
    kind: str = ""
    subject: str = ""
    record_id: str = ""
    revision: int = 0


class CapriMemoryConsent:
    """Only the owning VoiceEngine may call handle for a managed GUI event."""

    def __init__(self, path, *, clock=time.monotonic):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._clock = clock
        self._pending: _Challenge | None = None
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS capri_manual_facts(
                id TEXT PRIMARY KEY, kind TEXT NOT NULL,
                subject TEXT NOT NULL, fingerprint TEXT NOT NULL UNIQUE,
                share_with_groq INTEGER NOT NULL DEFAULT 0,
                revision INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                CHECK(kind IN ('project','preference','activity')),
                CHECK(share_with_groq IN (0,1))
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS capri_manual_tombstones(
                fingerprint TEXT PRIMARY KEY, deleted_at TEXT NOT NULL
            )""")

    from contextlib import contextmanager

    @contextmanager
    def _db(self):
        conn = sqlite3.connect(self.path, timeout=2)
        try:
            conn.execute("PRAGMA secure_delete=ON")
            with conn:
                yield conn
        finally:
            conn.close()

    @staticmethod
    def _fingerprint(kind, subject):
        return hashlib.sha256(
            (kind + "\x00" + subject.casefold().strip()).encode("utf-8")
        ).hexdigest()

    @staticmethod
    def _now():
        return datetime.now(timezone.utc).isoformat()

    def clear(self):
        self._pending = None

    def _list(self):
        with self._db() as db:
            rows = db.execute(
                "SELECT id,kind,subject,share_with_groq,revision "
                "FROM capri_manual_facts ORDER BY created_at DESC LIMIT ?",
                (_MAX_ITEMS,),
            ).fetchall()
        return {"stage": "list", "items": [
            {"id": ident, "kind": kind, "subject": subject,
             "share": bool(share), "revision": revision}
            for ident, kind, subject, share, revision in rows
        ], "count": len(rows)}

    def _review_candidate(self, db, kind, subject, *, exclude_id=None):
        """Review only locally owner-typed facts; no memory/model auto-promotion."""
        from satou.memory.capri_fact_validation_c3a import review_memory_candidate

        if exclude_id is None:
            existing = tuple(db.execute(
                "SELECT kind,subject FROM capri_manual_facts LIMIT ?",
                (_MAX_ITEMS,),
            ).fetchall())
        else:
            existing = tuple(db.execute(
                "SELECT kind,subject FROM capri_manual_facts "
                "WHERE id!=? LIMIT ?",
                (exclude_id, _MAX_ITEMS),
            ).fetchall())
        review = review_memory_candidate(kind, subject, existing)
        if review.blocked:
            raise ValueError("memory_review_" + review.reason)
        return review

    def _prepare(self, action, *, kind="", subject="", record_id="", revision=0):
        self.clear()
        token = secrets.token_hex(16)
        word = {"add": "SIMPAN", "replace": "KOREKSI",
                "share": "BAGIKAN", "revoke": "CABUT",
                "delete": "HAPUS"}[action]
        challenge = word + " " + secrets.token_hex(8)
        self._pending = _Challenge(
            token, challenge, action, self._clock() + _TTL,
            kind, subject, record_id, revision,
        )
        return {"stage": "review", "token": token, "challenge": challenge,
                "operation": action, "kind": kind, "subject": subject,
                "record_id": record_id, "revision": revision}

    def _lookup(self, ident, revision):
        with self._db() as db:
            row = db.execute(
                "SELECT kind,subject,share_with_groq,revision FROM capri_manual_facts "
                "WHERE id=?", (ident,)
            ).fetchone()
        if row is None or row[3] != revision:
            raise ValueError("stale_memory_preview")
        return row

    def _confirm(self, data):
        item = self._pending
        self.clear()  # consume on every attempt, including a failed attempt
        if (item is None or self._clock() >= item.expires or
            data["token"] != item.token or
            data["challenge"] != item.challenge):
            raise ValueError("invalid_or_expired_confirmation")
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            now = self._now()
            if item.action == "add":
                if not valid_subject(item.subject) or item.kind not in _CATEGORIES:
                    raise ValueError("invalid_memory_subject")
                # Re-check inside the write transaction. A candidate's
                # provenance or conflicting owner preference may have changed
                # since the review dialog was opened.
                self._review_candidate(db, item.kind, item.subject)
                fingerprint = self._fingerprint(item.kind, item.subject)
                if db.execute(
                    "SELECT 1 FROM capri_manual_tombstones WHERE fingerprint=?",
                    (fingerprint,)
                ).fetchone():
                    raise ValueError("previously_deleted_memory")
                if db.execute(
                    "SELECT 1 FROM capri_manual_facts WHERE fingerprint=?",
                    (fingerprint,)
                ).fetchone():
                    raise ValueError("duplicate_memory")
                count = db.execute("SELECT count(*) FROM capri_manual_facts").fetchone()[0]
                if count >= _MAX_ITEMS:
                    raise ValueError("capri_memory_full")
                db.execute(
                    "INSERT INTO capri_manual_facts "
                    "(id,kind,subject,fingerprint,share_with_groq,revision,created_at,updated_at) "
                    "VALUES (?,?,?,?,0,1,?,?)",
                    (secrets.token_hex(16), item.kind, item.subject, fingerprint,
                     now, now),
                )
            else:
                row = db.execute(
                    "SELECT kind,subject,fingerprint,share_with_groq,revision "
                    "FROM capri_manual_facts WHERE id=?",
                    (item.record_id,),
                ).fetchone()
                if row is None or row[4] != item.revision:
                    raise ValueError("stale_memory_revision")
                if item.action == "replace":
                    # Owner explicitly selected this row and reviewed the
                    # replacement. Same ID/creation timestamp, new revision;
                    # cloud permission always revokes on correction.
                    if not valid_subject(item.subject) or item.subject == row[1]:
                        raise ValueError("invalid_replacement_subject")
                    self._review_candidate(
                        db, row[0], item.subject, exclude_id=item.record_id)
                    fingerprint = self._fingerprint(row[0], item.subject)
                    if db.execute(
                        "SELECT 1 FROM capri_manual_tombstones "
                        "WHERE fingerprint=?", (fingerprint,)
                    ).fetchone():
                        raise ValueError("previously_deleted_memory")
                    if db.execute(
                        "SELECT 1 FROM capri_manual_facts "
                        "WHERE fingerprint=? AND id!=?",
                        (fingerprint, item.record_id),
                    ).fetchone():
                        raise ValueError("duplicate_memory")
                    cursor = db.execute(
                        "UPDATE capri_manual_facts SET subject=?,fingerprint=?,"
                        "share_with_groq=0,revision=revision+1,updated_at=? "
                        "WHERE id=? AND revision=?",
                        (item.subject, fingerprint, now,
                         item.record_id, item.revision),
                    )
                    if cursor.rowcount != 1:
                        raise ValueError("stale_memory_revision")
                elif item.action == "delete":
                    db.execute(
                        "INSERT INTO capri_manual_tombstones(fingerprint,deleted_at) "
                        "VALUES (?,?)", (row[2], now),
                    )
                    db.execute("DELETE FROM capri_manual_facts WHERE id=?",
                               (item.record_id,))
                else:
                    share = 1 if item.action == "share" else 0
                    db.execute(
                        "UPDATE capri_manual_facts SET share_with_groq=?, "
                        "revision=revision+1,updated_at=? WHERE id=? "
                        "AND revision=?",
                        (share, now, item.record_id, item.revision),
                    )
        return {"stage": "recorded", "operation": item.action}

    def handle(self, data, *, character):
        if (character != "capri" or type(data) is not dict or
            data.get("character") != "capri" or
            data.get("action") not in _ACTIONS):
            self.clear()
            raise ValueError("capri_only_local_ui")
        action = data["action"]
        if action == "cancel":
            self.clear()
            return {"stage": "cancelled"}
        if action == "list":
            self.clear()
            return self._list()
        if action == "audit":
            # Owner-only local Settings event, no file write or model call.
            # Cancels any old challenge, just like refreshing the list.
            self.clear()
            from satou.memory.capri_memory_audit_c3c import (
                audit_capri_memory_sources,
            )
            return audit_capri_memory_sources(self.path.parent)
        if action == "prepare_add":
            if not valid_subject(data.get("subject")) or data.get("kind") not in _CATEGORIES:
                raise ValueError("invalid_memory_subject")
            with self._db() as db:
                review = self._review_candidate(
                    db, data["kind"], data["subject"])
            preview = self._prepare(
                "add", kind=data["kind"], subject=data["subject"])
            preview["fact_review"] = {
                "provenance": review.provenance,
                "verification": "not_independently_verified",
                "requires_owner_confirmation": True,
                "cloud_share": False,
            }
            return preview
        if action in ("prepare_share", "prepare_revoke",
                      "prepare_delete", "prepare_replace"):
            kind, subject, shared, revision = self._lookup(
                data["record_id"], data["revision"])
            operation = action.removeprefix("prepare_")
            if operation == "replace":
                proposed = data["subject"]
                if not valid_subject(proposed) or proposed == subject:
                    raise ValueError("invalid_replacement_subject")
                with self._db() as db:
                    self._review_candidate(
                        db, kind, proposed, exclude_id=data["record_id"])
                preview = self._prepare(
                    "replace", kind=kind, subject=proposed,
                    record_id=data["record_id"], revision=revision)
                preview["previous_subject"] = subject
                preview["fact_review"] = {
                    "provenance": "owner_typed_unverified",
                    "verification": "not_independently_verified",
                    "requires_owner_confirmation": True,
                    "cloud_share": False,
                }
                return preview
            if operation == "share" and shared:
                raise ValueError("already_shared")
            if operation == "revoke" and not shared:
                raise ValueError("not_shared")
            return self._prepare(operation, kind=kind, subject=subject,
                                 record_id=data["record_id"], revision=revision)
        if action == "confirm":
            return self._confirm(data)
        raise ValueError("invalid_action")

    def consented_cloud_subjects(self, limit=3):
        """Read-only, NO text ever delivered to provider by this method."""
        if type(limit) is not int or not 0 <= limit <= 3:
            raise ValueError("invalid_cloud_subject_limit")
        with self._db() as db:
            rows = db.execute(
                "SELECT kind,subject FROM capri_manual_facts "
                "WHERE share_with_groq=1 ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [(kind, subject) for kind, subject in rows
                if kind in _CATEGORIES and valid_subject(subject)]


def read_cloud_subjects_read_only(path, *, limit=2):
    """Cloud adapter: read approved Capri facts without storage write authority.

    No schema creation, no new database, no migration, no writable connection.
    The ordinary local GUI controller remains the only module that changes
    individual permissions. Failure propagates for the caller to fail closed.
    """
    if type(limit) is not int or not 0 <= limit <= 2:
        raise ValueError("invalid_read_only_limit")
    source = Path(path)
    if (source.name != "capri_manual_context.db" or
            source.is_symlink() or not source.is_file()):
        return []
    # SQLite URI mode=ro refuses writes and refuses to create missing files.
    # Path.as_uri correctly percent-encodes spaces / Unicode on Windows.
    uri = source.resolve().as_uri() + "?mode=ro"
    connection = sqlite3.connect(uri, uri=True, timeout=2)
    try:
        connection.execute("PRAGMA query_only=ON")
        rows = connection.execute(
            "SELECT kind,subject FROM capri_manual_facts "
            "WHERE share_with_groq=1 ORDER BY updated_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    finally:
        connection.close()
    # Do NOT silently drop an invalid consented row to replace it with
    # another. A corrupt/malicious row must block outbound context entirely.
    if any(type(kind) is not str or kind not in _CATEGORIES or
           not valid_subject(subject) for kind, subject in rows):
        raise ValueError("invalid_consent_record")
    return rows
