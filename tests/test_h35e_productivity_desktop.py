"""H35-E isolated tests: desktop read facade and typed IPC, no user DB/UI."""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from types import SimpleNamespace
import io
import json
import unittest

from satou.desktop_bridge.voice_feed import VisualVoiceFeed, _VisualQueue
from satou.productivity.desktop_read import (
    PAGE_SIZE, snapshot, validate_productivity_request,
)
from satou.productivity.calendar import LocalCalendar
from satou.productivity.calendar_models import EventDraft
from satou.productivity.notes import LocalNotes, NoteDraft
from satou.productivity.todos import LocalTodos, TodoDraft
from satou.productivity.reminders import LocalReminders, ReminderDraft

REQUEST_ID = "productivity-" + "a" * 32


def packet(category="calendar", offset=0, month_delta=0):
    return json.dumps({
        "version": 1, "type": "productivity.request",
        "request_id": REQUEST_ID,
        "payload": {"category": category, "offset": offset,
                    "month_delta": month_delta},
    })


class DesktopProductivityTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "local"

    def approve(self, change):
        return change.confirm(change.preview, accepted=True)

    def test_empty_categories_never_create_storage(self):
        for category in ("calendar", "notes", "todo", "reminders"):
            with self.subTest(category=category):
                result = snapshot(self.root, category, today=date(2026, 11, 24))
                self.assertEqual(result["items"], [])
                self.assertEqual(result["offset"], 0)
                self.assertFalse(result["has_more"])
        self.assertFalse(self.root.exists())

    def test_calendar_reads_only_current_selected_month(self):
        calendar = LocalCalendar(self.root)
        event = self.approve(calendar.prepare_create(EventDraft.from_local(
            "Kelas kuliah", datetime(2026, 11, 24, 9), zone="WIB",
            duration=timedelta(hours=1), description="SI kelas pagi")))
        november = snapshot(self.root, "calendar", today=date(2026, 11, 24))
        self.assertEqual(november["items"][0]["id"], event.event_id)
        self.assertEqual(november["items"][0]["title"], "Kelas kuliah")
        self.assertIn("09:00", november["items"][0]["summary"])
        self.assertEqual(snapshot(self.root, "calendar", month_delta=1,
                                  today=date(2026, 11, 24))["items"], [])

    def test_notes_read_only_with_bounded_preview(self):
        notes = LocalNotes(self.root)
        note = self.approve(notes.prepare_create(NoteDraft(
            "  Catatan kelas ", "B" * 1200, tags=("Kuliah",))))
        result = snapshot(self.root, "notes")
        self.assertEqual(result["items"][0]["id"], note.note_id)
        self.assertEqual(len(result["items"][0]["detail"]), 320)
        self.assertIn("kuliah", result["items"][0]["summary"])

    def test_todo_and_reminder_rows_do_not_write(self):
        todo = self.approve(LocalTodos(self.root).prepare_create(TodoDraft(
            "Tugas integrasi", status="in_progress", priority="high")))
        reminder = self.approve(LocalReminders(self.root).prepare_create(ReminderDraft(
            "Ingat laporan", datetime(2026, 11, 24, 6, tzinfo=timezone.utc),
            message="Laporkan progres", todo_id=todo.todo_id)))
        self.assertIn("Dikerjakan", snapshot(self.root, "todo")["items"][0]["summary"])
        r = snapshot(self.root, "reminders")
        self.assertEqual(r["items"][0]["id"], reminder.reminder_id)
        self.assertIn("pending", r["items"][0]["summary"])
        self.assertEqual(LocalReminders(self.root).get(reminder.reminder_id).state,
                         "pending")

    def test_has_more_and_page_shift(self):
        notes = LocalNotes(self.root)
        for i in range(PAGE_SIZE + 2):
            self.approve(notes.prepare_create(NoteDraft(f"Memo {i}")))
        first = snapshot(self.root, "notes")
        second = snapshot(self.root, "notes", offset=PAGE_SIZE)
        self.assertEqual(len(first["items"]), PAGE_SIZE)
        self.assertTrue(first["has_more"])
        self.assertEqual(len(second["items"]), 2)
        self.assertFalse(second["has_more"])
        self.assertFalse(set(x["id"] for x in first["items"]) &
                         set(x["id"] for x in second["items"]))

    def test_user_text_is_display_only_and_single_line(self):
        note = LocalNotes(self.root)
        self.approve(note.prepare_create(NoteDraft("Title", "Baris\nBaris\r  akhir")))
        row = snapshot(self.root, "notes")["items"][0]
        self.assertEqual(row["detail"], "Baris Baris akhir")
        self.assertNotIn("\n", row["detail"])

    def test_validator_accepts_all_categories(self):
        for category in ("calendar", "notes", "todo", "reminders"):
            self.assertEqual(validate_productivity_request(packet(category)),
                             (REQUEST_ID, category, 0, 0))
        self.assertEqual(validate_productivity_request(
            packet("calendar", 12, -2)), (REQUEST_ID, "calendar", 12, -2))

    def test_validator_rejects_extra_keys_duplicates_and_wrong_shapes(self):
        invalid = [
            packet("unexpected"), packet("notes", month_delta=1),
            packet("todo", offset=True), packet("reminders", offset=-1),
            packet("calendar", offset=10001),
            packet("calendar", month_delta=13),
            packet("calendar").replace('"version": 1', '"version": true'),
            packet("calendar").replace(REQUEST_ID, "chat-123"),
            packet("calendar").replace('"type": "productivity.request"',
                                       '"type": "tools.prepare"'),
            packet("calendar").replace('"category": "calendar"',
                                       '"category": "calendar", "category": "todo"'),
            packet("calendar").replace('"offset": 0',
                                       '"offset": 0, "write": true'),
            packet("calendar").replace('"request_id": ',
                                       '"request_id": "bad", "request_id": '),
            packet("calendar").replace('"version": 1',
                                       '"version": 1, "action": "delete"'),
            packet("calendar") + "garbage",
            "x" * 1025,
        ]
        for bad in invalid:
            with self.subTest(bad=bad[:90]):
                self.assertIsNone(validate_productivity_request(bad))

    def test_snapshot_bad_parameters_fail_closed(self):
        for cat, offset, delta in [
            ("notes", 0, 1), ("nope", 0, 0), ("calendar", True, 0),
            ("todo", -2, 0), ("calendar", 0, 25)
        ]:
            with self.assertRaises(ValueError):
                snapshot(self.root, cat, offset=offset, month_delta=delta)
        self.assertFalse(self.root.exists())

    def test_gui_dispatch_accepts_valid_read_only_requests(self):
        valid = packet()
        invalid = packet("todo", month_delta=1)
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(stdout=io.BytesIO(
            (invalid + "\n" + valid + "\n").encode("utf-8")))
        feed._on_productivity = Mock()
        feed._on_chat = Mock()
        feed._read_gui_loop()
        feed._on_productivity.assert_called_once_with(REQUEST_ID, "calendar", 0, 0)
        feed._on_chat.assert_not_called()

    def test_published_snapshot_is_bounded_and_survives_pressure(self):
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(poll=lambda: None)
        feed._messages = _VisualQueue(maxsize=16)
        feed._sequence = 0
        data = snapshot(self.root, "calendar", today=date(2026, 11, 24))
        self.assertTrue(feed.publish_productivity_result(
            REQUEST_ID, True, "read-only", data))
        for _ in range(30):
            feed.publish("idle")
        raw = [json.loads(feed._messages.get_nowait())
               for _ in range(feed._messages.qsize())]
        self.assertEqual(sum(x["type"] == "productivity.result" for x in raw), 1)

    def test_productivity_panel_is_readonly_navigation(self):
        root = Path(__file__).resolve().parents[1]
        avatar = (root / "apps/satou-desktop/AvatarForm.cs").read_text(encoding="utf-8")
        panel = (root / "apps/satou-desktop/ProductivityPage.cs").read_text(encoding="utf-8")
        host = (root / "apps/satou-desktop/ProductivityForm.cs").read_text(encoding="utf-8")
        self.assertIn('case AvatarRadialCategory.Productivity:', avatar)
        self.assertIn('OpenProductivityPanel("reminders")', avatar)
        self.assertIn('type = "productivity.request"', avatar)
        self.assertIn('packetType == "productivity.result"', avatar)
        self.assertIn('ReadOnly = true', panel)
        self.assertNotIn("SqliteConnection", panel)
        self.assertNotIn("tools.prepare", panel)
        self.assertIn("internal sealed class ProductivityWorkspace", host)
        self.assertIn("internal sealed class ProductivityForm", host)


if __name__ == "__main__":
    unittest.main()
