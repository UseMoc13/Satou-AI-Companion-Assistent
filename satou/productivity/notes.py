"""Local notes, isolated from companion memory and model prompts."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from typing import Literal
from uuid import uuid4

from satou.productivity.changes import ProductivityChange
from satou.productivity.storage import NOTES_SCHEMA, ProductivityDatabase


def _tag(value: str) -> str:
    normalized = value.strip().casefold() if type(value) is str else ""
    if not 1 <= len(normalized) <= 48 or any(ord(c) < 32 for c in value):
        raise ValueError("Tag harus berisi 1–48 karakter tanpa karakter kontrol.")
    return normalized


@dataclass(frozen=True)
class NoteDraft:
    title: str
    body: str = ""
    tags: tuple[str, ...] = ()

    def __post_init__(self):
        if type(self.title) is not str or not 1 <= len(self.title.strip()) <= 120 or any(ord(c) < 32 for c in self.title):
            raise ValueError("Judul catatan harus berisi 1–120 karakter.")
        if type(self.body) is not str or len(self.body) > 20_000 or "\x00" in self.body:
            raise ValueError("Isi catatan maksimal 20.000 karakter.")
        if type(self.tags) not in (tuple, list) or len(self.tags) > 20:
            raise ValueError("Gunakan maksimal 20 tag.")
        object.__setattr__(self, "title", self.title.strip())
        object.__setattr__(self, "tags", tuple(sorted({_tag(value) for value in self.tags})))


@dataclass(frozen=True)
class Note:
    note_id: str
    details: NoteDraft
    created_utc: datetime
    updated_utc: datetime
    revision: int


class NoteChangedError(ValueError):
    """The note changed after preview."""


_Operation = Literal["create", "update", "delete"]


@dataclass(frozen=True)
class NotePreview:
    operation: _Operation
    before: Note | None
    after: NoteDraft | None


class NoteChange(ProductivityChange[NotePreview, Note]):
    """A single-use confirmation for a notes preview."""


def _read_notes(db: sqlite3.Connection, rows: list[sqlite3.Row]) -> tuple[Note, ...]:
    if not rows:
        return ()
    tags: dict[str, list[str]] = {row["note_id"]: [] for row in rows}
    placeholders = ", ".join("?" for _ in tags)
    for row in db.execute(f"SELECT note_id, tag FROM note_tags WHERE note_id IN ({placeholders}) "
                          "ORDER BY tag", tuple(tags)):
        tags[row["note_id"]].append(row["tag"])
    return tuple(Note(
        row["note_id"], NoteDraft(row["title"], row["body"], tuple(tags[row["note_id"]])),
        datetime.fromisoformat(row["created_utc"]), datetime.fromisoformat(row["updated_utc"]),
        row["revision"],
    ) for row in rows)


class LocalNotes:
    def __init__(self, data_dir: Path, *, available: Callable[[], bool] = lambda: True):
        self._db = ProductivityDatabase(data_dir)
        self.path = self._db.path
        self._available = available

    def _require_available(self) -> None:
        if not self._available():
            raise ValueError("Catatan lokal tidak tersedia.")

    @staticmethod
    def _get(db: sqlite3.Connection | None, note_id: str) -> Note | None:
        if db is None:
            return None
        row = db.execute("SELECT * FROM notes WHERE note_id=?", (note_id,)).fetchone()
        return _read_notes(db, [row])[0] if row else None

    def get(self, note_id: str) -> Note | None:
        self._require_available()
        if type(note_id) is not str or not note_id:
            raise ValueError("ID catatan tidak valid.")
        with self._db.read(NOTES_SCHEMA) as db:
            return self._get(db, note_id)

    def search(self, text: str = "", *, tag: str | None = None,
               limit: int = 50, offset: int = 0) -> tuple[Note, ...]:
        self._require_available()
        if type(text) is not str or len(text) > 200 or "\x00" in text:
            raise ValueError("Kata pencarian maksimal 200 karakter.")
        if (type(limit) is not int or not 1 <= limit <= 100
                or type(offset) is not int or not 0 <= offset < 2**63):
            raise ValueError("Batas atau offset catatan tidak valid.")
        needle = text.strip().casefold()
        tag = _tag(tag) if tag is not None else None
        with self._db.read(NOTES_SCHEMA) as db:
            if db is None:
                return ()
            db.create_function("satou_fold", 1, str.casefold, deterministic=True)
            rows = db.execute(
                "SELECT * FROM notes WHERE (? = '' OR instr(satou_fold(title), ?) > 0 "
                "OR instr(satou_fold(body), ?) > 0) "
                "AND (? IS NULL OR EXISTS (SELECT 1 FROM note_tags "
                "WHERE note_id=notes.note_id AND tag=?)) "
                "ORDER BY updated_utc DESC, note_id LIMIT ? OFFSET ?",
                (needle, needle, needle, tag, tag, limit, offset),
            ).fetchall()
            return _read_notes(db, rows)

    def prepare_create(self, draft: NoteDraft) -> NoteChange:
        return self._prepare("create", draft)

    def prepare_update(self, note_id: str, draft: NoteDraft) -> NoteChange:
        return self._prepare("update", draft, note_id)

    def prepare_delete(self, note_id: str) -> NoteChange:
        return self._prepare("delete", None, note_id)

    def _prepare(self, operation: _Operation, draft: NoteDraft | None, note_id: str | None = None) -> NoteChange:
        self._require_available()
        if operation != "delete" and not isinstance(draft, NoteDraft):
            raise ValueError("Draf catatan tidak valid.")
        before = None
        if operation != "create":
            before = self.get(note_id)
            if before is None:
                raise ValueError("Catatan tidak ditemukan.")
        return NoteChange(NotePreview(operation, before, draft), self._apply, self._available)

    def _apply(self, preview: NotePreview) -> Note:
        with self._db.write(NOTES_SCHEMA, creating=preview.operation == "create") as db:
            before = preview.before
            note_id = before.note_id if before else uuid4().hex
            if before and self._get(db, note_id) != before:
                raise NoteChangedError("Catatan berubah. Siapkan pratinjau baru.")
            if preview.operation == "delete":
                assert before is not None
                db.execute("DELETE FROM notes WHERE note_id=?", (note_id,))
                return before
            draft = preview.after
            assert draft is not None
            now = datetime.now(timezone.utc)
            updated = max(now, before.updated_utc) if before else now
            revision = before.revision + 1 if before else 1
            if before:
                db.execute("UPDATE notes SET title=?, body=?, updated_utc=?, revision=? WHERE note_id=?",
                           (draft.title, draft.body, updated.isoformat(timespec="microseconds"), revision, note_id))
                db.execute("DELETE FROM note_tags WHERE note_id=?", (note_id,))
            else:
                stamp = updated.isoformat(timespec="microseconds")
                db.execute("INSERT INTO notes (note_id, title, body, created_utc, updated_utc, revision) "
                           "VALUES (?, ?, ?, ?, ?, ?)", (note_id, draft.title, draft.body, stamp, stamp, revision))
            db.executemany("INSERT INTO note_tags (note_id, tag) VALUES (?, ?)",
                           ((note_id, tag) for tag in draft.tags))
            return Note(note_id, draft, before.created_utc if before else now, updated, revision)
