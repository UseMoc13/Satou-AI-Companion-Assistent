"""H35-D2 reminder tests. All persistence stays under temporary directories."""
from contextlib import closing
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import unittest

from satou.productivity.calendar import LocalCalendar
from satou.productivity.calendar_models import EventDraft
from satou.productivity.notes import LocalNotes, NoteDraft
from satou.productivity.reminders import (
    LocalReminders, ReminderChangedError, ReminderDraft,
)
from satou.productivity.todos import LocalTodos, TodoDraft


class LocalReminderTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "synthetic"
        self.reminders = LocalReminders(self.root)
        self.now = datetime.now(timezone.utc)

    def save(self, draft):
        change = self.reminders.prepare_create(draft)
        return change.confirm(change.preview, accepted=True)

    def version(self):
        with closing(sqlite3.connect(self.reminders.path)) as db:
            return db.execute("PRAGMA user_version").fetchone()[0]

    def test_read_and_rejected_preview_do_not_create_database(self):
        self.assertEqual(self.reminders.list_reminders(), ())
        self.assertEqual(self.reminders.list_due(self.now), ())
        action = self.reminders.prepare_create(ReminderDraft(
            "Minum air", self.now + timedelta(hours=2)))
        self.assertIsNone(action.confirm(action.preview, accepted=False))
        self.assertIsNone(action.confirm(action.preview, accepted=True))
        forged = self.reminders.prepare_create(ReminderDraft(
            "Original", self.now + timedelta(hours=2)))
        self.assertIsNone(forged.confirm(replace(
            forged.preview,
            after=ReminderDraft("Berbeda", self.now + timedelta(hours=3))),
            accepted=True))
        self.assertFalse(self.root.exists())

    def test_create_reload_utc_and_pagination(self):
        future = self.now + timedelta(hours=2)
        first = self.save(ReminderDraft("Belajar", future, message="Materi kuis"))
        second = self.save(ReminderDraft("Makan", future + timedelta(hours=1)))
        self.assertEqual(first.state, "pending")
        self.assertEqual(first.revision, 1)
        self.assertEqual(first.details.trigger_utc, future)
        self.assertEqual(first.created_utc.tzinfo, timezone.utc)
        self.assertEqual(self.version(), 4)
        self.assertEqual(LocalReminders(self.root).get(first.reminder_id), first)
        self.assertEqual(self.reminders.list_reminders(), (first, second))
        self.assertEqual(self.reminders.list_reminders(limit=1), (first,))
        self.assertEqual(self.reminders.list_reminders(limit=1, offset=1), (second,))

    def test_due_read_is_read_only_ack_after_display_and_replay_fails(self):
        earlier = self.now - timedelta(hours=1)
        first = self.save(ReminderDraft("Sudah jatuh tempo", earlier))
        self.assertEqual(self.reminders.list_due(self.now), (first,))
        before = self.version()
        self.assertEqual(self.reminders.get(first.reminder_id), first)
        self.assertEqual(self.version(), before)
        with self.assertRaises(ReminderChangedError):
            self.reminders.acknowledge_shown(
                first.reminder_id, expected_revision=first.revision,
                shown_utc=earlier - timedelta(seconds=1))
        shown = self.reminders.acknowledge_shown(
            first.reminder_id, expected_revision=first.revision)
        self.assertEqual(shown.state, "delivered")
        self.assertIsNotNone(shown.delivered_utc)
        self.assertEqual(shown.revision, 2)
        self.assertEqual(self.reminders.list_due(self.now), ())
        self.assertEqual(self.reminders.list_reminders(state="delivered"), (shown,))
        with self.assertRaises(ReminderChangedError):
            self.reminders.acknowledge_shown(
                first.reminder_id, expected_revision=first.revision)

    def test_snooze_dismiss_and_explicit_approval(self):
        overdue = self.now - timedelta(minutes=30)
        future = self.now + timedelta(hours=4)
        saved = self.save(ReminderDraft("Bangun", overdue))
        snooze = self.reminders.prepare_snooze(saved.reminder_id, future)
        self.assertIsNone(snooze.confirm(snooze.preview, accepted=False))
        self.assertEqual(self.reminders.list_due(self.now), (saved,))
        fresh = self.reminders.prepare_snooze(saved.reminder_id, future)
        updated = fresh.confirm(fresh.preview, accepted=True)
        self.assertEqual(updated.snoozed_until_utc, future)
        self.assertEqual(self.reminders.list_due(self.now), ())
        self.assertEqual(self.reminders.list_due(future), (updated,))
        dismiss = self.reminders.prepare_dismiss(saved.reminder_id)
        cancelled = dismiss.confirm(dismiss.preview, accepted=True)
        self.assertEqual(cancelled.state, "dismissed")
        self.assertEqual(self.reminders.list_due(future), ())
        with self.assertRaises(ValueError):
            self.reminders.prepare_snooze(saved.reminder_id, future + timedelta(hours=1))

    def test_updates_stale_delete_and_one_time_confirmation(self):
        saved = self.save(ReminderDraft("A", self.now + timedelta(hours=2)))
        old_delete = self.reminders.prepare_delete(saved.reminder_id)
        update = self.reminders.prepare_update(
            saved.reminder_id,
            ReminderDraft("B", self.now + timedelta(hours=3)))
        changed = update.confirm(update.preview, accepted=True)
        self.assertEqual(changed.revision, 2)
        self.assertIsNone(update.confirm(update.preview, accepted=True))
        with self.assertRaises(ReminderChangedError):
            old_delete.confirm(old_delete.preview, accepted=True)
        self.assertEqual(self.reminders.get(saved.reminder_id), changed)
        delete = self.reminders.prepare_delete(saved.reminder_id)
        self.assertEqual(delete.confirm(delete.preview, accepted=True), changed)
        self.assertIsNone(self.reminders.get(saved.reminder_id))

    def test_link_to_existing_todo_and_delete_preserves_reminder(self):
        todos = LocalTodos(self.root)
        t = todos.prepare_create(TodoDraft("Assignment"))
        todo = t.confirm(t.preview, accepted=True)
        reminder = self.save(ReminderDraft(
            "Kerjakan assignment", self.now + timedelta(hours=2),
            todo_id=todo.todo_id))
        self.assertEqual(self.reminders.get(reminder.reminder_id).details.todo_id,
                         todo.todo_id)
        delete = todos.prepare_delete(todo.todo_id)
        delete.confirm(delete.preview, accepted=True)
        detached = self.reminders.get(reminder.reminder_id)
        self.assertIsNone(detached.details.todo_id)
        self.assertEqual(detached.details.title, reminder.details.title)
        self.assertEqual(detached.state, "pending")
        with self.assertRaises(ValueError):
            self.save(ReminderDraft(
                "Todo hilang", self.now + timedelta(hours=2),
                todo_id=todo.todo_id))

    def test_migration_from_v3_preserves_calendar_notes_and_todos(self):
        calendar = LocalCalendar(self.root)
        event_action = calendar.prepare_create(EventDraft.from_local(
            "Meeting", datetime(2026, 11, 24, 9), zone="WIB",
            duration=timedelta(hours=1)))
        event = event_action.confirm(event_action.preview, accepted=True)
        notes = LocalNotes(self.root)
        note_action = notes.prepare_create(NoteDraft("Research"))
        note = note_action.confirm(note_action.preview, accepted=True)
        todos = LocalTodos(self.root)
        todo_action = todos.prepare_create(TodoDraft("Complete lab"))
        todo = todo_action.confirm(todo_action.preview, accepted=True)
        self.assertEqual(self.version(), 3)
        reject = self.reminders.prepare_create(ReminderDraft(
            "Never", self.now + timedelta(days=1)))
        self.assertIsNone(reject.confirm(reject.preview, accepted=False))
        self.assertEqual(self.version(), 3)
        self.save(ReminderDraft("Trigger migration", self.now + timedelta(days=1)))
        self.assertEqual(self.version(), 4)
        self.assertEqual(calendar.list_period(
            date(2026, 11, 24), "day", zone="WIB"), (event,))
        self.assertEqual(notes.get(note.note_id), note)
        self.assertEqual(todos.get(todo.todo_id), todo)
        later = notes.prepare_create(NoteDraft("After migration"))
        self.assertIsNotNone(later.confirm(later.preview, accepted=True))

    def test_migration_schema_conflict_rolls_back_atomically(self):
        calendar = LocalCalendar(self.root)
        action = calendar.prepare_create(EventDraft.from_local(
            "Keep", datetime(2026, 11, 24, 9),
            zone="WIB", duration=timedelta(hours=1)))
        event = action.confirm(action.preview, accepted=True)
        with closing(sqlite3.connect(self.reminders.path)) as db, db:
            db.execute("CREATE TABLE reminders (preserve TEXT)")
            db.execute("INSERT INTO reminders VALUES ('keep')")
        change = self.reminders.prepare_create(ReminderDraft(
            "Blocked", self.now + timedelta(hours=1)))
        with self.assertRaises(sqlite3.OperationalError):
            change.confirm(change.preview, accepted=True)
        self.assertEqual(self.version(), 1)
        self.assertEqual(calendar.list_period(
            date(2026, 11, 24), "day", zone="WIB"), (event,))
        with closing(sqlite3.connect(self.reminders.path)) as db:
            self.assertEqual(
                db.execute("SELECT preserve FROM reminders").fetchone()[0],
                "keep")
            self.assertIsNone(db.execute(
                "SELECT name FROM sqlite_schema WHERE name='todos'").fetchone())

    def test_invalid_fields_timezones_and_pagination(self):
        values = [
            lambda: ReminderDraft("", self.now),
            lambda: ReminderDraft("N", datetime(2026, 11, 24)),
            lambda: ReminderDraft("N", self.now, zone="INVALID/Z"),
            lambda: ReminderDraft("N", self.now, message="\x00"),
            lambda: ReminderDraft("N", self.now, todo_id="bad"),
            lambda: ReminderDraft.from_local("N", self.now, zone="WIB"),
        ]
        for factory in values:
            with self.assertRaises(ValueError):
                factory()
        local = ReminderDraft.from_local(
            "WIB", datetime(2026, 11, 24, 13), zone="WIB")
        self.assertEqual(local.trigger_utc,
                         datetime(2026, 11, 24, 6, tzinfo=timezone.utc))
        self.assertEqual(local.local_trigger.hour, 13)
        with self.assertRaises(ValueError):
            self.reminders.list_reminders(limit=True)
        with self.assertRaises(ValueError):
            self.reminders.list_due(self.now, limit=0)
        with self.assertRaises(ValueError):
            self.reminders.list_due(datetime(2026, 11, 24))
        with self.assertRaises(ValueError):
            self.reminders.get("forged")

    def test_disabled_service_and_unrelated_database_preserved(self):
        enabled = [True]
        gated = LocalReminders(self.root, available=lambda: enabled[0])
        preview = gated.prepare_create(ReminderDraft(
            "No", self.now + timedelta(hours=2)))
        enabled[0] = False
        self.assertIsNone(preview.confirm(preview.preview, accepted=True))
        self.assertFalse(self.root.exists())
        self.root.joinpath("productivity").mkdir(parents=True)
        with closing(sqlite3.connect(self.reminders.path)) as db, db:
            db.execute("CREATE TABLE unrelated_data (txt TEXT)")
            db.execute("INSERT INTO unrelated_data VALUES ('keep')")
        with self.assertRaises(ValueError):
            self.save(ReminderDraft(
                "No overwrite", self.now + timedelta(hours=2)))
        with closing(sqlite3.connect(self.reminders.path)) as db:
            self.assertEqual(
                db.execute("SELECT txt FROM unrelated_data").fetchone()[0],
                "keep")


if __name__ == "__main__":
    unittest.main()
