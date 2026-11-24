"""H35-D2: offline, one-shot local reminder store; NO notification worker.

Every user mutation is previewed and explicitly approved once. Listing
due reminders is read-only. A future trusted Windows UI may call
acknowledge_shown() *after* displaying a notification, never before.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import re
import sqlite3
from typing import Literal
from uuid import uuid4

from satou.productivity.calendar_models import local_to_utc, resolve_zone
from satou.productivity.changes import ProductivityChange
from satou.productivity.storage import ProductivityDatabase, REMINDERS_SCHEMA

_State = Literal["pending", "delivered", "dismissed"]
_Operation = Literal["create", "update", "delete", "dismiss", "snooze"]
_ID = re.compile(r"[0-9a-f]{32}\Z")


def _utc(value: datetime, label: str) -> datetime:
    if type(value) is not datetime or value.tzinfo is not timezone.utc:
        raise ValueError(f"{label} harus datetime UTC eksplisit.")
    return value


def _stamp(value: datetime) -> str:
    return value.isoformat(timespec="microseconds")


@dataclass(frozen=True)
class ReminderDraft:
    title: str
    trigger_utc: datetime
    zone: str = "WIB"
    message: str = ""
    todo_id: str | None = None

    def __post_init__(self):
        if (type(self.title) is not str or not 1 <= len(self.title.strip()) <= 120
                or any(ord(ch) < 32 for ch in self.title)):
            raise ValueError("Judul pengingat harus berisi 1–120 karakter.")
        if (type(self.message) is not str or len(self.message) > 2000
                or "\x00" in self.message):
            raise ValueError("Pesan pengingat maksimal 2.000 karakter.")
        _utc(self.trigger_utc, "Waktu pengingat")
        resolve_zone(self.zone)
        if self.todo_id is not None and (
                type(self.todo_id) is not str or not _ID.fullmatch(self.todo_id)):
            raise ValueError("ID Todo pengingat tidak valid.")
        object.__setattr__(self, "title", self.title.strip())

    @classmethod
    def from_local(cls, title: str, when: datetime, *, zone: str = "WIB",
                   message: str = "", todo_id: str | None = None) -> ReminderDraft:
        return cls(title, local_to_utc(when, resolve_zone(zone)),
                   zone, message, todo_id)

    @property
    def local_trigger(self) -> datetime:
        return self.trigger_utc.astimezone(resolve_zone(self.zone))


@dataclass(frozen=True)
class Reminder:
    reminder_id: str
    details: ReminderDraft
    state: _State
    snoozed_until_utc: datetime | None
    delivered_utc: datetime | None
    created_utc: datetime
    updated_utc: datetime
    revision: int

    @property
    def effective_trigger_utc(self) -> datetime:
        return self.snoozed_until_utc or self.details.trigger_utc


class ReminderChangedError(ValueError):
    """The reminder changed since the approval preview."""


@dataclass(frozen=True)
class ReminderPreview:
    operation: _Operation
    before: Reminder | None
    after: ReminderDraft | None = None
    snooze_until_utc: datetime | None = None


class ReminderChange(ProductivityChange[ReminderPreview, Reminder]):
    """Single-use, preview-bound approval for a reminder mutation."""


class LocalReminders:
    def __init__(self, data_dir: Path,
                 *, available: Callable[[], bool] = lambda: True):
        self._db = ProductivityDatabase(data_dir)
        self.path = self._db.path
        self._available = available

    def _require_available(self):
        if not self._available():
            raise ValueError("Pengingat lokal tidak tersedia.")

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Reminder:
        return Reminder(
            row["reminder_id"],
            ReminderDraft(
                row["title"], datetime.fromisoformat(row["trigger_utc"]),
                row["zone"], row["message"], row["todo_id"]),
            row["state"],
            datetime.fromisoformat(row["snoozed_until_utc"])
            if row["snoozed_until_utc"] else None,
            datetime.fromisoformat(row["delivered_utc"])
            if row["delivered_utc"] else None,
            datetime.fromisoformat(row["created_utc"]),
            datetime.fromisoformat(row["updated_utc"]),
            row["revision"],
        )

    @classmethod
    def _get(cls, db: sqlite3.Connection | None,
             reminder_id: str) -> Reminder | None:
        if db is None:
            return None
        row = db.execute(
            "SELECT * FROM reminders WHERE reminder_id=?", (reminder_id,)
        ).fetchone()
        return cls._from_row(row) if row is not None else None

    def get(self, reminder_id: str) -> Reminder | None:
        self._require_available()
        if type(reminder_id) is not str or not _ID.fullmatch(reminder_id):
            raise ValueError("ID pengingat tidak valid.")
        with self._db.read(REMINDERS_SCHEMA) as db:
            return self._get(db, reminder_id)

    def list_reminders(self, *, state: _State | None = None,
                       limit: int = 50, offset: int = 0) -> tuple[Reminder, ...]:
        self._require_available()
        if state is not None and state not in ("pending", "delivered", "dismissed"):
            raise ValueError("Filter status pengingat tidak dikenal.")
        if (type(limit) is not int or not 1 <= limit <= 100 or
                type(offset) is not int or not 0 <= offset < 2**63):
            raise ValueError("Pagination pengingat tidak valid.")
        with self._db.read(REMINDERS_SCHEMA) as db:
            if db is None:
                return ()
            rows = db.execute(
                "SELECT * FROM reminders WHERE (? IS NULL OR state=?) "
                "ORDER BY COALESCE(snoozed_until_utc, trigger_utc), reminder_id "
                "LIMIT ? OFFSET ?",
                (state, state, limit, offset),
            ).fetchall()
            return tuple(map(self._from_row, rows))

    def list_due(self, as_of_utc: datetime, *, limit: int = 50) -> tuple[Reminder, ...]:
        """Read-only: never writes, schedules, or delivers any notification."""
        self._require_available()
        _utc(as_of_utc, "Waktu pemeriksaan")
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Batas pemeriksaan pengingat tidak valid.")
        with self._db.read(REMINDERS_SCHEMA) as db:
            if db is None:
                return ()
            rows = db.execute(
                "SELECT * FROM reminders WHERE state='pending' "
                "AND COALESCE(snoozed_until_utc, trigger_utc) <= ? "
                "ORDER BY COALESCE(snoozed_until_utc, trigger_utc), reminder_id "
                "LIMIT ?",
                (_stamp(as_of_utc), limit),
            ).fetchall()
            return tuple(map(self._from_row, rows))

    def prepare_create(self, draft: ReminderDraft) -> ReminderChange:
        return self._prepare("create", draft)

    def prepare_update(self, reminder_id: str,
                       draft: ReminderDraft) -> ReminderChange:
        return self._prepare("update", draft, reminder_id)

    def prepare_delete(self, reminder_id: str) -> ReminderChange:
        return self._prepare("delete", None, reminder_id)

    def prepare_dismiss(self, reminder_id: str) -> ReminderChange:
        return self._prepare("dismiss", None, reminder_id)

    def prepare_snooze(self, reminder_id: str,
                       until_utc: datetime) -> ReminderChange:
        _utc(until_utc, "Waktu tunda")
        return self._prepare("snooze", None, reminder_id, until_utc)

    def _prepare(self, operation: _Operation, draft: ReminderDraft | None,
                 reminder_id: str | None = None,
                 until_utc: datetime | None = None) -> ReminderChange:
        self._require_available()
        if operation in ("create", "update") and not isinstance(draft, ReminderDraft):
            raise ValueError("Draf pengingat tidak valid.")
        before = None
        if operation != "create":
            before = self.get(reminder_id)
            if before is None:
                raise ValueError("Pengingat tidak ditemukan.")
        if operation == "update" and before.state != "pending":
            raise ValueError("Pengingat sudah selesai atau dibatalkan.")
        if operation in ("dismiss", "snooze") and before.state == "dismissed":
            raise ValueError("Pengingat sudah dibatalkan.")
        if operation == "snooze" and until_utc <= max(
                datetime.now(timezone.utc), before.details.trigger_utc):
            raise ValueError("Waktu tunda harus setelah waktu pengingat dan saat ini.")
        return ReminderChange(
            ReminderPreview(operation, before, draft, until_utc),
            self._apply, self._available,
        )

    def _apply(self, preview: ReminderPreview) -> Reminder:
        creating = preview.operation == "create"
        with self._db.write(REMINDERS_SCHEMA, creating=creating) as db:
            before = preview.before
            reminder_id = before.reminder_id if before else uuid4().hex
            if before and self._get(db, reminder_id) != before:
                raise ReminderChangedError(
                    "Pengingat berubah. Siapkan pratinjau baru.")
            if preview.operation == "delete":
                db.execute("DELETE FROM reminders WHERE reminder_id=?",
                           (reminder_id,))
                return before
            now = datetime.now(timezone.utc)
            created = before.created_utc if before else now
            updated = max(now, before.updated_utc) if before else now
            revision = before.revision + 1 if before else 1
            if preview.operation in ("create", "update"):
                details = preview.after
                assert details is not None
                if details.todo_id and not db.execute(
                        "SELECT 1 FROM todos WHERE todo_id=?",
                        (details.todo_id,)).fetchone():
                    raise ValueError("Todo terkait tidak ditemukan.")
                state = "pending"
                snoozed = None
                delivered = None
            elif preview.operation == "dismiss":
                details = before.details
                state = "dismissed"
                snoozed = before.snoozed_until_utc
                delivered = before.delivered_utc
            else:
                assert preview.operation == "snooze"
                details = before.details
                state = "pending"
                snoozed = preview.snooze_until_utc
                if snoozed <= max(now, details.trigger_utc):
                    raise ReminderChangedError("Waktu tunda sudah kedaluwarsa.")
                delivered = None
            values = (
                details.title, details.message, _stamp(details.trigger_utc),
                details.zone, details.todo_id, state,
                _stamp(snoozed) if snoozed else None,
                _stamp(delivered) if delivered else None,
                _stamp(created), _stamp(updated), revision, reminder_id,
            )
            if before:
                db.execute(
                    "UPDATE reminders SET title=?, message=?, trigger_utc=?, zone=?, "
                    "todo_id=?, state=?, snoozed_until_utc=?, delivered_utc=?, "
                    "created_utc=?, updated_utc=?, revision=? WHERE reminder_id=?",
                    values,
                )
            else:
                db.execute(
                    "INSERT INTO reminders (title, message, trigger_utc, zone, "
                    "todo_id, state, snoozed_until_utc, delivered_utc, "
                    "created_utc, updated_utc, revision, reminder_id) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    values,
                )
            return Reminder(reminder_id, details, state, snoozed, delivered,
                            created, updated, revision)

    def acknowledge_shown(self, reminder_id: str, *,
                          expected_revision: int,
                          shown_utc: datetime | None = None) -> Reminder:
        """Trusted-UI-only acknowledgement, AFTER a visible notification.

        This service deliberately does not invoke WinForms, sound, OS APIs,
        AI, network, or any scheduler. A UI integration must ensure the user
        actually saw the reminder before using this operation.
        """
        self._require_available()
        if type(reminder_id) is not str or not _ID.fullmatch(reminder_id):
            raise ValueError("ID pengingat tidak valid.")
        if type(expected_revision) is not int or expected_revision < 1:
            raise ValueError("Revisi pengingat tidak valid.")
        now = _utc(shown_utc or datetime.now(timezone.utc), "Waktu ditampilkan")
        # The read/decision/write must use one immediate SQLite transaction.
        with self._db.write(REMINDERS_SCHEMA, creating=False) as db:
            old = self._get(db, reminder_id)
            if (old is None or old.revision != expected_revision or
                    old.state != "pending" or
                    old.effective_trigger_utc > now):
                raise ReminderChangedError(
                    "Pengingat tidak jatuh tempo atau sudah berubah.")
            updated = max(now, old.updated_utc)
            db.execute(
                "UPDATE reminders SET state='delivered', delivered_utc=?, "
                "updated_utc=?, revision=? WHERE reminder_id=?",
                (_stamp(now), _stamp(updated), old.revision + 1, reminder_id),
            )
            return Reminder(reminder_id, old.details, "delivered",
                            old.snoozed_until_utc, now, old.created_utc,
                            updated, old.revision + 1)
