"""Session-bound local Workspace proposals using the existing SQLite services."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
import re
from time import monotonic
from uuid import uuid4

from satou.productivity.calendar import LocalCalendar
from satou.productivity.calendar_models import EventDraft, local_to_utc, resolve_zone
from satou.productivity.desktop_read import REQUEST_ID
from satou.productivity.notes import LocalNotes, NoteDraft
from satou.productivity.reminders import LocalReminders, ReminderDraft
from satou.productivity.todos import LocalTodos, TodoDraft

HEX = re.compile(r"[0-9a-f]{32}\Z")
SERVICES = {
    "calendar": (LocalCalendar, EventDraft, "description"),
    "notes": (LocalNotes, NoteDraft, "body"),
    "todo": (LocalTodos, TodoDraft, "description"),
    "reminders": (LocalReminders, ReminderDraft, "message"),
}
TIMES = {"calendar": {"start_utc", "end_utc"}, "reminders": {"trigger_utc"}}


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate key")
        result[key] = value
    return result


def validate_workspace_request(line):
    if not isinstance(line, str):
        return None
    try:
        if len(line.encode("utf-8")) > 4095:
            return None
        packet = json.loads(line, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        return None
    if (type(packet) is not dict or set(packet) != {"version", "type", "request_id", "payload"}
            or type(packet["version"]) is not int or packet["version"] != 1
            or packet["type"] != "workspace.change"
            or type(packet["request_id"]) is not str
            or not REQUEST_ID.fullmatch(packet["request_id"])):
        return None
    data = packet["payload"]
    if type(data) is not dict or type(data.get("action")) is not str:
        return None
    if data["action"] == "notification.poll":
        return (packet["request_id"], data) if set(data) == {"action"} else None
    if data["action"] == "notification.shown":
        if (set(data) == {"action", "ticket"} and type(data["ticket"]) is str
                and HEX.fullmatch(data["ticket"])):
            return packet["request_id"], data
        return None
    if data["action"] == "confirm":
        if (set(data) == {"action", "token", "accepted"} and type(data["token"]) is str
                and HEX.fullmatch(data["token"]) and type(data["accepted"]) is bool):
            return packet["request_id"], data
        return None
    if set(data) != {"action", "category", "id", "revision", "fields"}:
        return None
    action, category, ident, revision, fields = (
        data[key] for key in ("action", "category", "id", "revision", "fields"))
    if (type(category) is not str or category not in SERVICES
            or type(ident) is not str or type(revision) is not int
            or type(fields) is not dict):
        return None
    allowed = {"title", SERVICES[category][2]} | TIMES.get(category, set())
    if action in {"create", "update"}:
        if (not fields or not fields.keys() <= allowed or
                any(type(value) is not str or len(value) > 3000 or
                    any(0xD800 <= ord(char) <= 0xDFFF for char in value)
                    for value in fields.values())):
            return None
    elif fields or action not in (
        {"delete"} | ({"complete"} if category == "todo" else set()) |
        ({"snooze", "dismiss"} if category == "reminders" else set())
    ):
        return None
    if action == "create":
        if ident or revision != 0 or not {"title", *TIMES.get(category, set())} <= fields.keys():
            return None
    elif not HEX.fullmatch(ident) or revision < 1:
        return None
    return packet["request_id"], data


def _display(draft, keys):
    result = {}
    for key in sorted(keys):
        value = getattr(draft, key)
        if isinstance(value, datetime):
            value = value.astimezone(resolve_zone(draft.zone)).isoformat(timespec="minutes")
        result[key] = value
    return result


class WorkspaceChanges:
    """One preview per session. Tokens expire and are consumed before database access."""

    def __init__(self, data_dir, *, available=lambda: True, clock=monotonic):
        self.data_dir = data_dir
        self.available = available
        self.clock = clock
        self.pending = None

    def clear(self):
        self.pending = None

    def handle(self, data):
        if data["action"] == "confirm":
            pending = self.pending
            if pending is None or pending[0] != data["token"]:
                raise ValueError("Pratinjau tidak tersedia.")
            self.clear()
            _, deadline, change = pending
            if self.clock() >= deadline:
                raise ValueError("Pratinjau kedaluwarsa.")
            return {"saved": change.confirm(change.preview, accepted=data["accepted"]) is not None}

        self.clear()
        category, action, ident, fields = (
            data[key] for key in ("category", "action", "id", "fields"))
        service_type, draft_type, _ = SERVICES[category]
        service = service_type(self.data_dir, available=self.available)
        before = None if action == "create" else service.get(ident)
        if action != "create" and (before is None or before.revision != data["revision"]):
            raise ValueError("Item sudah berubah. Muat ulang daftar.")
        if action in {"create", "update", "complete"}:
            changes = dict(fields)
            zone = before.details.zone if before and category in TIMES else "WIB"
            for key in TIMES.get(category, set()) & changes.keys():
                wall = datetime.strptime(changes[key], "%Y-%m-%d %H:%M")
                changes[key] = local_to_utc(wall, resolve_zone(zone))
            if action == "complete":
                changes["status"] = "completed"
            if before:
                change = service.prepare_update(ident, replace(before.details, **changes))
            else:
                if category in TIMES:
                    changes["zone"] = zone
                change = service.prepare_create(draft_type(**changes))
        elif action == "delete":
            change = service.prepare_delete(ident)
        elif action == "dismiss":
            change = service.prepare_dismiss(ident)
        else:
            change = service.prepare_snooze(ident, datetime.now(timezone.utc) + timedelta(minutes=10))
        preview = change.preview
        if preview.before != before:
            raise ValueError("Item sudah berubah. Muat ulang daftar.")
        token = uuid4().hex
        self.pending = token, self.clock() + 120, change
        return {
            "token": token, "category": category, "action": action,
            "title": before.details.title if before else preview.after.title,
            "after": (_display(preview.after, fields.keys() if action != "complete" else {"status"})
                      if preview.after else None),
            "conflicts": len(getattr(preview, "conflicts", ())),
            "snooze_until": (preview.snooze_until_utc
                             .astimezone(resolve_zone(before.details.zone))
                             .isoformat(timespec="seconds") if action == "snooze" else None),
        }

