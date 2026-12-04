"""Local SQLite calendar. Mutations require an approved immutable preview."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
import sqlite3
from typing import Literal
from uuid import uuid4

from satou.productivity.calendar_models import CalendarEvent, EventDraft, local_to_utc, resolve_zone
from satou.productivity.changes import ProductivityChange
from satou.productivity.storage import CALENDAR_SCHEMA, ProductivityDatabase

_Operation = Literal["create", "update", "delete"]


class CalendarChangedError(ValueError):
    """The event or its conflicts changed after preview."""


@dataclass(frozen=True)
class CalendarPreview:
    operation: _Operation
    before: CalendarEvent | None
    after: EventDraft | None
    conflicts: tuple[CalendarEvent, ...]


class CalendarChange(ProductivityChange[CalendarPreview, CalendarEvent]):
    """A single-use confirmation for a calendar preview."""


def _stamp(value: datetime) -> str:
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("Batas waktu memerlukan zona waktu.")
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")


def _event(row: sqlite3.Row) -> CalendarEvent:
    details = EventDraft(row["title"], datetime.fromisoformat(row["start_utc"]),
                         datetime.fromisoformat(row["end_utc"]), row["zone"], row["description"])
    return CalendarEvent(row["event_id"], details, row["revision"])


class LocalCalendar:
    def __init__(self, data_dir: Path, *, available: Callable[[], bool] = lambda: True):
        self._db = ProductivityDatabase(data_dir)
        self.path = self._db.path
        self._available = available

    @staticmethod
    def _find(db, start: str, end: str, *, excluding: str = "") -> tuple[CalendarEvent, ...]:
        if db is None:
            return ()
        rows = db.execute(
            "SELECT * FROM calendar_events WHERE start_utc < ? AND end_utc > ? "
            "AND event_id != ? ORDER BY start_utc, event_id",
            (end, start, excluding),
        )
        return tuple(_event(row) for row in rows)

    @staticmethod
    def _get(db, event_id: str) -> CalendarEvent | None:
        if db is None:
            return None
        row = db.execute("SELECT * FROM calendar_events WHERE event_id = ?", (event_id,)).fetchone()
        return _event(row) if row else None

    def get(self, event_id: str) -> CalendarEvent | None:
        if not self._available():
            raise ValueError("Kalender lokal tidak tersedia.")
        with self._db.read(CALENDAR_SCHEMA) as db:
            return self._get(db, event_id)

    def list_events(self, start: datetime, end: datetime) -> tuple[CalendarEvent, ...]:
        if not self._available():
            raise ValueError("Kalender lokal tidak tersedia.")
        start_stamp, end_stamp = _stamp(start), _stamp(end)
        if start_stamp >= end_stamp:
            raise ValueError("Batas akhir harus melewati batas awal.")
        with self._db.read(CALENDAR_SCHEMA) as db:
            return self._find(db, start_stamp, end_stamp)

    def list_period(self, day: date, period: Literal["day", "week", "month"], *,
                    zone: str) -> tuple[CalendarEvent, ...]:
        if period == "day":
            start, end = day, day + timedelta(days=1)
        elif period == "week":
            start = day - timedelta(days=day.weekday())
            end = start + timedelta(days=7)
        elif period == "month":
            start = day.replace(day=1)
            end = (start + timedelta(days=32)).replace(day=1)
        else:
            raise ValueError("Gunakan periode day, week, atau month.")
        tz = resolve_zone(zone)
        return self.list_events(local_to_utc(datetime.combine(start, time.min), tz),
                                local_to_utc(datetime.combine(end, time.min), tz))

    def prepare_create(self, draft: EventDraft) -> CalendarChange:
        return self._prepare("create", draft, None)

    def prepare_update(self, event_id: str, draft: EventDraft) -> CalendarChange:
        return self._prepare("update", draft, event_id)

    def prepare_delete(self, event_id: str) -> CalendarChange:
        return self._prepare("delete", None, event_id)

    def _prepare(self, operation: _Operation, draft: EventDraft | None,
                 event_id: str | None) -> CalendarChange:
        if not self._available():
            raise ValueError("Kalender lokal tidak tersedia.")
        if operation != "delete" and not isinstance(draft, EventDraft):
            raise ValueError("Draf acara tidak valid.")
        if operation != "create" and (type(event_id) is not str or not event_id):
            raise ValueError("ID acara tidak valid.")
        with self._db.read(CALENDAR_SCHEMA) as db:
            before = self._get(db, event_id) if event_id else None
            if event_id and before is None:
                raise ValueError("Acara tidak ditemukan.")
            conflicts = self._conflicts(db, draft, event_id)
        return CalendarChange(CalendarPreview(operation, before, draft, conflicts), self._apply, self._available)

    def _conflicts(self, db, draft: EventDraft | None, event_id: str | None) -> tuple[CalendarEvent, ...]:
        if draft is None:
            return ()
        return self._find(db, _stamp(draft.start_utc), _stamp(draft.end_utc), excluding=event_id or "")

    def _apply(self, preview: CalendarPreview) -> CalendarEvent:
        creating = preview.operation == "create"
        with self._db.write(CALENDAR_SCHEMA, creating=creating) as db:
            before = preview.before
            event_id = before.event_id if before else uuid4().hex
            current = self._get(db, event_id) if before else None
            if current != before or self._conflicts(db, preview.after, event_id) != preview.conflicts:
                raise CalendarChangedError("Acara atau bentrok jadwal berubah. Siapkan pratinjau baru.")
            if preview.operation == "delete":
                assert before is not None
                db.execute("DELETE FROM calendar_events WHERE event_id = ?", (event_id,))
                return before
            draft = preview.after
            assert draft is not None
            revision = before.revision + 1 if before else 1
            values = (draft.title, draft.description, _stamp(draft.start_utc), _stamp(draft.end_utc),
                      draft.zone, revision, event_id)
            if before:
                db.execute("UPDATE calendar_events SET title=?, description=?, start_utc=?, "
                           "end_utc=?, zone=?, revision=? WHERE event_id=?", values)
            else:
                db.execute("INSERT INTO calendar_events (title, description, start_utc, end_utc, "
                           "zone, revision, event_id) VALUES (?, ?, ?, ?, ?, ?, ?)", values)
            return CalendarEvent(event_id, draft, revision)
