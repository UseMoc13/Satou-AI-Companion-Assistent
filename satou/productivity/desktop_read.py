"""H35-E: bounded, local-only read facade for the desktop Productivity panel.

No write APIs, LLM calls, HTTP, chat injection or implicit migrations.
Reads go through existing service methods and respect SQLite schema versions.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json
import re

from satou.productivity.calendar import LocalCalendar
from satou.productivity.notes import LocalNotes
from satou.productivity.todos import LocalTodos
from satou.productivity.reminders import LocalReminders

REQUEST_ID = re.compile(r"productivity-[0-9a-f]{32}\Z")
CATEGORIES = frozenset(("calendar", "notes", "todo", "reminders"))
PAGE_SIZE = 12


def validate_productivity_request(line: str):
    """Return (request_id, category, offset, month_delta), or None; fail closed."""
    if type(line) is not str or len(line.encode("utf-8")) > 1024:
        return None
    try:
        # JSON duplicate-key rejection also disallows shadowed values.
        def strict_pairs(pairs):
            value = {}
            for k, v in pairs:
                if k in value:
                    raise ValueError("Duplicate JSON key")
                value[k] = v
            return value
        obj = json.loads(line, object_pairs_hook=strict_pairs)
    except (TypeError, ValueError, UnicodeError):
        return None
    if (type(obj) is not dict or set(obj) !=
            {"version", "type", "request_id", "payload"} or
            type(obj["version"]) is not int or obj["version"] != 1 or
            obj["type"] != "productivity.request" or
            type(obj["request_id"]) is not str or
            not REQUEST_ID.fullmatch(obj["request_id"])):
        return None
    p = obj["payload"]
    if (type(p) is not dict or set(p) !=
            {"category", "offset", "month_delta"} or
            type(p["category"]) is not str or p["category"] not in CATEGORIES or
            type(p["offset"]) is not int or not 0 <= p["offset"] <= 10000 or
            type(p["month_delta"]) is not int or
            not -12 <= p["month_delta"] <= 12 or
            (p["category"] != "calendar" and p["month_delta"] != 0)):
        return None
    return obj["request_id"], p["category"], p["offset"], p["month_delta"]


def _brief(value: str, limit: int) -> str:
    """Keep user-created text display-only; prevent multi-line UI spoofing."""
    return " ".join(str(value).split())[:limit]


def _month_at(today: date, delta: int) -> date:
    ix = today.year * 12 + today.month - 1 + delta
    return date(ix // 12, ix % 12 + 1, 1)


def snapshot(data_dir, category: str, *, offset: int = 0,
             month_delta: int = 0, today: date | None = None) -> dict:
    """Bounded read-only JSON-ready overview, no SQLite creation."""
    if (type(category) is not str or category not in CATEGORIES or
            type(offset) is not int or not 0 <= offset <= 10000 or
            type(month_delta) is not int or not -12 <= month_delta <= 12 or
            (category != "calendar" and month_delta != 0)):
        raise ValueError("Permintaan Productivity tidak valid.")
    items = []
    label = ""
    if category == "calendar":
        month = _month_at(today or datetime.now().astimezone().date(), month_delta)
        label = "Jadwal " + month.strftime("%m/%Y") + " (WIB)"
        events = LocalCalendar(data_dir).list_period(month, "month", zone="WIB")
        records = events[offset:offset + PAGE_SIZE + 1]
        for event in records:
            details = event.details
            items.append({
                "id": event.event_id, "revision": event.revision, "title": _brief(details.title, 120),
                "summary": details.local_start.strftime("%d/%m %H:%M") + "–" +
                           details.local_end.strftime("%H:%M") + " " + details.zone,
                "detail": _brief(details.description, 300) or "Tidak ada deskripsi.",
            })
    elif category == "notes":
        label = "Catatan lokal"
        records = LocalNotes(data_dir).search(limit=PAGE_SIZE + 1, offset=offset)
        for note in records:
            items.append({
                "id": note.note_id, "revision": note.revision, "title": _brief(note.details.title, 120),
                "summary": note.updated_utc.astimezone().strftime("%d/%m %H:%M")
                           + (" · " + ", ".join(note.details.tags[:3]) if note.details.tags else ""),
                "detail": _brief(note.details.body, 320) or "Catatan kosong.",
            })
    elif category == "todo":
        label = "Daftar tugas"
        records = LocalTodos(data_dir).list_todos(limit=PAGE_SIZE + 1, offset=offset)
        for todo in records:
            d = todo.details
            status = {"pending": "Belum", "in_progress": "Dikerjakan",
                      "completed": "Selesai"}[d.status]
            due = " · " + d.due_utc.astimezone().strftime("%d/%m %H:%M") if d.due_utc else ""
            items.append({
                "id": todo.todo_id, "revision": todo.revision, "title": _brief(d.title, 120),
                "summary": status + " · " + d.priority + due,
                "detail": _brief(d.description, 320) or
                          f"Checklist: {sum(i.is_done for i in d.checklist)}/{len(d.checklist)}",
            })
    else:
        label = "Pengingat lokal"
        records = LocalReminders(data_dir).list_reminders(limit=PAGE_SIZE + 1, offset=offset)
        for reminder in records:
            d = reminder.details
            items.append({
                "id": reminder.reminder_id, "revision": reminder.revision,
                "title": _brief(d.title, 120),
                "summary": reminder.state + " · " +
                    reminder.effective_trigger_utc.astimezone().strftime("%d/%m %H:%M"),
                "detail": _brief(d.message, 320) or "Tanpa pesan.",
            })
    has_more = len(items) > PAGE_SIZE
    return {
        "category": category, "offset": offset, "month_delta": month_delta,
        "label": label, "has_more": has_more, "items": items[:PAGE_SIZE],
    }
