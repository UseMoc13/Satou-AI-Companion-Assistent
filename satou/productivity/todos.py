"""Local Todo service; explicit single-use approval for every mutation."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import re
import sqlite3
from typing import Literal
from uuid import uuid4

from satou.productivity.changes import ProductivityChange
from satou.productivity.storage import ProductivityDatabase, TODOS_SCHEMA

_Status = Literal["pending", "in_progress", "completed"]
_Priority = Literal["low", "normal", "high"]
_Operation = Literal["create", "update", "delete"]
_ID = re.compile(r"[0-9a-f]{32}\Z")


@dataclass(frozen=True)
class ChecklistItem:
    label: str
    is_done: bool = False
    item_id: str | None = None

    def __post_init__(self):
        if (type(self.label) is not str or not 1 <= len(self.label.strip()) <= 200
                or any(ord(ch) < 32 for ch in self.label)):
            raise ValueError("Label checklist harus berisi 1–200 karakter.")
        if type(self.is_done) is not bool:
            raise ValueError("Status checklist harus boolean.")
        if self.item_id is not None and (
                type(self.item_id) is not str or not _ID.fullmatch(self.item_id)):
            raise ValueError("ID checklist tidak valid.")
        object.__setattr__(self, "label", self.label.strip())


@dataclass(frozen=True)
class TodoDraft:
    title: str
    description: str = ""
    status: _Status = "pending"
    priority: _Priority = "normal"
    due_utc: datetime | None = None
    checklist: tuple[ChecklistItem, ...] = ()

    def __post_init__(self):
        if (type(self.title) is not str or not 1 <= len(self.title.strip()) <= 120
                or any(ord(ch) < 32 for ch in self.title)):
            raise ValueError("Judul tugas harus berisi 1–120 karakter.")
        if (type(self.description) is not str or len(self.description) > 4000
                or "\x00" in self.description):
            raise ValueError("Deskripsi tugas maksimal 4.000 karakter.")
        if self.status not in ("pending", "in_progress", "completed"):
            raise ValueError("Status tugas tidak dikenal.")
        if self.priority not in ("low", "normal", "high"):
            raise ValueError("Prioritas tugas tidak dikenal.")
        if self.due_utc is not None and (
                type(self.due_utc) is not datetime or self.due_utc.tzinfo is not timezone.utc):
            raise ValueError("Deadline harus datetime UTC yang eksplisit.")
        if type(self.checklist) not in (tuple, list) or len(self.checklist) > 40:
            raise ValueError("Checklist maksimal 40 item.")
        if any(not isinstance(item, ChecklistItem) for item in self.checklist):
            raise ValueError("Item checklist tidak valid.")
        existing = [item.item_id for item in self.checklist if item.item_id is not None]
        if len(existing) != len(set(existing)):
            raise ValueError("ID checklist tidak boleh duplikat.")
        object.__setattr__(self, "title", self.title.strip())
        object.__setattr__(self, "checklist", tuple(self.checklist))


@dataclass(frozen=True)
class Todo:
    todo_id: str
    details: TodoDraft
    created_utc: datetime
    updated_utc: datetime
    revision: int


class TodoChangedError(ValueError):
    """Task or checklist changed after an earlier preview."""


@dataclass(frozen=True)
class TodoPreview:
    operation: _Operation
    before: Todo | None
    after: TodoDraft | None


class TodoChange(ProductivityChange[TodoPreview, Todo]):
    """Approval bound to this exact preview, consumed at most once."""


def _read_todos(db: sqlite3.Connection, rows: list[sqlite3.Row]) -> tuple[Todo, ...]:
    if not rows:
        return ()
    item_map: dict[str, list[ChecklistItem]] = {row["todo_id"]: [] for row in rows}
    placeholders = ", ".join("?" for _ in rows)
    query = (
        f"SELECT * FROM todo_items WHERE todo_id IN ({placeholders}) "
        "ORDER BY todo_id, position"
    )
    for row in db.execute(query, tuple(item_map)):
        item_map[row["todo_id"]].append(ChecklistItem(
            row["label"], bool(row["is_done"]), row["item_id"]
        ))
    return tuple(Todo(
        row["todo_id"],
        TodoDraft(row["title"], row["description"], row["status"], row["priority"],
                  datetime.fromisoformat(row["due_utc"]) if row["due_utc"] else None,
                  tuple(item_map[row["todo_id"]])),
        datetime.fromisoformat(row["created_utc"]),
        datetime.fromisoformat(row["updated_utc"]),
        row["revision"],
    ) for row in rows)


class LocalTodos:
    def __init__(self, data_dir: Path, *, available: Callable[[], bool] = lambda: True):
        self._db = ProductivityDatabase(data_dir)
        self.path = self._db.path
        self._available = available

    def _require_available(self):
        if not self._available():
            raise ValueError("Todo lokal tidak tersedia.")

    @staticmethod
    def _get(db: sqlite3.Connection | None, todo_id: str) -> Todo | None:
        if db is None:
            return None
        row = db.execute("SELECT * FROM todos WHERE todo_id=?", (todo_id,)).fetchone()
        return _read_todos(db, [row])[0] if row else None

    def get(self, todo_id: str) -> Todo | None:
        self._require_available()
        if type(todo_id) is not str or not _ID.fullmatch(todo_id):
            raise ValueError("ID tugas tidak valid.")
        with self._db.read(TODOS_SCHEMA) as db:
            return self._get(db, todo_id)

    def list_todos(self, *, status: _Status | None = None,
                   priority: _Priority | None = None, limit: int = 50,
                   offset: int = 0) -> tuple[Todo, ...]:
        self._require_available()
        if status is not None and status not in ("pending", "in_progress", "completed"):
            raise ValueError("Filter status tidak dikenal.")
        if priority is not None and priority not in ("low", "normal", "high"):
            raise ValueError("Filter prioritas tidak dikenal.")
        if (type(limit) is not int or not 1 <= limit <= 100
                or type(offset) is not int or not 0 <= offset < 2**63):
            raise ValueError("Pagination Todo tidak valid.")
        with self._db.read(TODOS_SCHEMA) as db:
            if db is None:
                return ()
            rows = db.execute(
                "SELECT * FROM todos WHERE (? IS NULL OR status=?) "
                "AND (? IS NULL OR priority=?) "
                "ORDER BY (due_utc IS NULL), due_utc, created_utc, todo_id "
                "LIMIT ? OFFSET ?",
                (status, status, priority, priority, limit, offset),
            ).fetchall()
            return _read_todos(db, rows)

    def prepare_create(self, draft: TodoDraft) -> TodoChange:
        return self._prepare("create", draft)

    def prepare_update(self, todo_id: str, draft: TodoDraft) -> TodoChange:
        return self._prepare("update", draft, todo_id)

    def prepare_delete(self, todo_id: str) -> TodoChange:
        return self._prepare("delete", None, todo_id)

    def _prepare(self, operation: _Operation, draft: TodoDraft | None,
                 todo_id: str | None = None) -> TodoChange:
        self._require_available()
        if operation != "delete" and not isinstance(draft, TodoDraft):
            raise ValueError("Draf Todo tidak valid.")
        if operation == "create" and any(item.item_id for item in draft.checklist):
            raise ValueError("Item baru tidak boleh memiliki ID lama.")
        before = None
        if operation != "create":
            before = self.get(todo_id)
            if before is None:
                raise ValueError("Tugas tidak ditemukan.")
        if before and draft:
            allowed_ids = {item.item_id for item in before.details.checklist}
            if any(item.item_id is not None and item.item_id not in allowed_ids
                   for item in draft.checklist):
                raise ValueError("Item checklist bukan milik tugas ini.")
        return TodoChange(TodoPreview(operation, before, draft), self._apply, self._available)

    def _apply(self, preview: TodoPreview) -> Todo:
        creating = preview.operation == "create"
        with self._db.write(TODOS_SCHEMA, creating=creating) as db:
            before = preview.before
            todo_id = before.todo_id if before else uuid4().hex
            if before and self._get(db, todo_id) != before:
                raise TodoChangedError("Tugas berubah. Siapkan pratinjau baru.")
            if preview.operation == "delete":
                assert before is not None
                db.execute("DELETE FROM todos WHERE todo_id=?", (todo_id,))
                return before

            draft = preview.after
            assert draft is not None
            old_ids = {item.item_id for item in before.details.checklist} if before else set()
            if any(item.item_id is not None and item.item_id not in old_ids
                   for item in draft.checklist):
                raise TodoChangedError("Checklist berubah. Siapkan pratinjau baru.")

            now = datetime.now(timezone.utc)
            updated = max(now, before.updated_utc) if before else now
            created = before.created_utc if before else now
            revision = before.revision + 1 if before else 1
            stamp = lambda value: value.isoformat(timespec="microseconds")
            values = (
                draft.title, draft.description, draft.status, draft.priority,
                stamp(draft.due_utc) if draft.due_utc else None,
                stamp(created), stamp(updated), revision, todo_id,
            )
            if before:
                db.execute(
                    "UPDATE todos SET title=?, description=?, status=?, priority=?, "
                    "due_utc=?, created_utc=?, updated_utc=?, revision=? WHERE todo_id=?",
                    values,
                )
                db.execute("DELETE FROM todo_items WHERE todo_id=?", (todo_id,))
            else:
                db.execute(
                    "INSERT INTO todos (title, description, status, priority, "
                    "due_utc, created_utc, updated_utc, revision, todo_id) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    values,
                )
            items = tuple(ChecklistItem(item.label, item.is_done, item.item_id or uuid4().hex)
                          for item in draft.checklist)
            db.executemany(
                "INSERT INTO todo_items (item_id, todo_id, position, label, is_done) "
                "VALUES (?, ?, ?, ?, ?)",
                ((item.item_id, todo_id, index, item.label, int(item.is_done))
                 for index, item in enumerate(items)),
            )
            saved = TodoDraft(draft.title, draft.description, draft.status, draft.priority,
                              draft.due_utc, items)
            return Todo(todo_id, saved, created, updated, revision)
