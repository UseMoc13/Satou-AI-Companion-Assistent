"""H35-D1 synthetic Todo tests; never touch the user's productivity database."""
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
from satou.productivity.todos import (
    ChecklistItem, LocalTodos, TodoChangedError, TodoDraft,
)


class LocalTodoTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "synthetic"
        self.todos = LocalTodos(self.root)

    def save(self, draft):
        action = self.todos.prepare_create(draft)
        return action.confirm(action.preview, accepted=True)

    def version(self):
        with closing(sqlite3.connect(self.todos.path)) as db:
            return db.execute("PRAGMA user_version").fetchone()[0]

    def test_rejected_and_forged_preview_have_zero_side_effects(self):
        self.assertEqual(self.todos.list_todos(), ())
        action = self.todos.prepare_create(TodoDraft("Belajar"))
        self.assertIsNone(action.confirm(action.preview, accepted=False))
        self.assertIsNone(action.confirm(action.preview, accepted=True))
        forged = self.todos.prepare_create(TodoDraft("Belajar"))
        self.assertIsNone(forged.confirm(
            replace(forged.preview, after=TodoDraft("Perintah berbeda")), accepted=True))
        self.assertFalse(self.root.exists())

    def test_create_restart_and_checklist_identity(self):
        due = datetime(2026, 11, 24, 13, tzinfo=timezone.utc)
        saved = self.save(TodoDraft(
            "  Tugas kuliah ", priority="high", due_utc=due,
            checklist=(ChecklistItem("Cari referensi"), ChecklistItem("Tulis laporan", True)),
        ))
        self.assertEqual(saved.details.title, "Tugas kuliah")
        self.assertEqual(len(saved.details.checklist), 2)
        self.assertNotEqual(saved.details.checklist[0].item_id, saved.details.checklist[1].item_id)
        self.assertEqual(saved.created_utc.tzinfo, timezone.utc)
        self.assertEqual(saved, LocalTodos(self.root).get(saved.todo_id))
        self.assertEqual(self.todos.list_todos(status="pending", priority="high"), (saved,))
        self.assertEqual(self.version(), 3)

    def test_update_checklist_and_stale_delete(self):
        task = self.save(TodoDraft("Tugas", checklist=(ChecklistItem("Awal"),)))
        stale = LocalTodos(self.root).prepare_delete(task.todo_id)
        item = task.details.checklist[0]
        revised = self.todos.prepare_update(
            task.todo_id,
            TodoDraft("Tugas revisi", status="in_progress",
                      checklist=(ChecklistItem(item.label, True, item.item_id),
                                 ChecklistItem("Tambahan"))),
        )
        saved = revised.confirm(revised.preview, accepted=True)
        self.assertEqual(saved.revision, task.revision + 1)
        self.assertEqual(saved.details.checklist[0].item_id, item.item_id)
        self.assertTrue(saved.details.checklist[0].is_done)
        self.assertIsNone(revised.confirm(revised.preview, accepted=True))
        with self.assertRaises(TodoChangedError):
            stale.confirm(stale.preview, accepted=True)
        self.assertEqual(self.todos.get(saved.todo_id), saved)
        deleted = self.todos.prepare_delete(saved.todo_id)
        self.assertEqual(deleted.confirm(deleted.preview, accepted=True), saved)
        self.assertIsNone(self.todos.get(saved.todo_id))
        with closing(sqlite3.connect(self.todos.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM todo_items").fetchone()[0], 0)

    def test_foreign_checklist_id_refused(self):
        first = self.save(TodoDraft("First", checklist=(ChecklistItem("A"),)))
        second = self.save(TodoDraft("Second", checklist=(ChecklistItem("B"),)))
        with self.assertRaises(ValueError):
            self.todos.prepare_update(second.todo_id, TodoDraft(
                "Second", checklist=(first.details.checklist[0],),
            ))
        with self.assertRaises(ValueError):
            self.todos.prepare_create(TodoDraft("Bad", checklist=first.details.checklist))

    def test_list_filter_and_pagination(self):
        self.save(TodoDraft("Rendah", priority="low"))
        high = self.save(TodoDraft("Tinggi", priority="high", status="completed"))
        self.assertEqual(self.todos.list_todos(status="completed"), (high,))
        records = self.todos.list_todos()
        self.assertEqual(self.todos.list_todos(limit=1), records[:1])
        self.assertEqual(self.todos.list_todos(limit=1, offset=1), records[1:])
        self.assertEqual(self.todos.list_todos(priority="high"), (high,))

    def test_migration_preserves_calendar_and_notes(self):
        calendar = LocalCalendar(self.root)
        draft = EventDraft.from_local(
            "Rapat", datetime(2026, 11, 24, 10), zone="WIB",
            duration=timedelta(hours=1),
        )
        event_change = calendar.prepare_create(draft)
        event = event_change.confirm(event_change.preview, accepted=True)
        notes = LocalNotes(self.root)
        note_change = notes.prepare_create(NoteDraft("Ide"))
        note = note_change.confirm(note_change.preview, accepted=True)
        self.assertEqual(self.version(), 2)
        rejected = self.todos.prepare_create(TodoDraft("Belum"))
        self.assertIsNone(rejected.confirm(rejected.preview, accepted=False))
        self.assertEqual(self.version(), 2)
        self.save(TodoDraft("Akhirnya dibuat"))
        self.assertEqual(self.version(), 3)
        self.assertEqual(calendar.list_period(date(2026, 11, 24), "day", zone="WIB"), (event,))
        self.assertEqual(notes.get(note.note_id), note)
        newer_note = notes.prepare_create(NoteDraft("Setelah migrasi"))
        self.assertIsNotNone(newer_note.confirm(newer_note.preview, accepted=True))
        self.assertEqual(self.version(), 3)

    def test_migration_conflict_rolls_back(self):
        calendar = LocalCalendar(self.root)
        draft = EventDraft.from_local(
            "Tetap ada", datetime(2026, 11, 24, 8), zone="WIB",
            duration=timedelta(hours=1),
        )
        event = calendar.prepare_create(draft)
        original = event.confirm(event.preview, accepted=True)
        with closing(sqlite3.connect(self.todos.path)) as db, db:
            db.execute("CREATE TABLE todo_items (preserved TEXT)")
            db.execute("INSERT INTO todo_items VALUES ('keep')")
        action = self.todos.prepare_create(TodoDraft("Migrasi"))
        with self.assertRaises(sqlite3.OperationalError):
            action.confirm(action.preview, accepted=True)
        self.assertEqual(self.version(), 1)
        self.assertEqual(calendar.list_period(date(2026, 11, 24), "day", zone="WIB"), (original,))
        with closing(sqlite3.connect(self.todos.path)) as db:
            self.assertEqual(db.execute("SELECT preserved FROM todo_items").fetchone()[0], "keep")
            self.assertIsNone(db.execute(
                "SELECT name FROM sqlite_schema WHERE name='todos'").fetchone())

    def test_validation_availability_and_unrelated_db(self):
        for draft in [
            lambda: TodoDraft(" "),
            lambda: TodoDraft("Hi", status="unknown"),
            lambda: TodoDraft("Hi", priority="urgent"),
            lambda: TodoDraft("Hi", due_utc=datetime(2026, 11, 24)),
            lambda: TodoDraft("Hi", checklist=(ChecklistItem(" "),)),
            lambda: TodoDraft("Hi", checklist=(ChecklistItem("A", is_done=1),)),
        ]:
            with self.assertRaises(ValueError):
                draft()
        with self.assertRaises(ValueError):
            self.todos.list_todos(limit=True)
        enabled = [True]
        gated = LocalTodos(self.root, available=lambda: enabled[0])
        approval = gated.prepare_create(TodoDraft("Batal"))
        enabled[0] = False
        self.assertIsNone(approval.confirm(approval.preview, accepted=True))
        self.assertFalse(self.root.exists())
        self.root.joinpath("productivity").mkdir(parents=True)
        with closing(sqlite3.connect(self.todos.path)) as db, db:
            db.execute("CREATE TABLE external_data (x TEXT)")
        with self.assertRaises(ValueError):
            self.save(TodoDraft("Tidak boleh menimpa database lain"))


if __name__ == "__main__":
    unittest.main()
