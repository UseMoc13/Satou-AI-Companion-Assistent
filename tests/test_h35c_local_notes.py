"""Offline notes and SQLite migration tests with synthetic data."""
from contextlib import closing
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from satou.productivity.calendar import LocalCalendar
from satou.productivity.calendar_models import EventDraft
from satou.productivity.notes import LocalNotes, NoteChangedError, NoteDraft


class LocalNotesTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "productivity test"
        self.notes = LocalNotes(self.root)

    def save(self, draft):
        change = self.notes.prepare_create(draft)
        return change.confirm(change.preview, accepted=True)

    def version(self):
        with closing(sqlite3.connect(self.notes.path)) as db:
            return db.execute("PRAGMA user_version").fetchone()[0]

    def create_calendar_event(self, title):
        calendar = LocalCalendar(self.root)
        draft = EventDraft.from_local(title, datetime(2026, 11, 24, 9), zone="WIB",
                                      duration=timedelta(minutes=30))
        change = calendar.prepare_create(draft)
        return calendar, change.confirm(change.preview, accepted=True)

    def test_preview_rejection_and_substitution_leave_storage_untouched(self):
        draft = NoteDraft("Contoh")
        self.assertEqual(self.notes.search(), ())
        self.assertIsNone(self.notes.get("missing"))
        change = self.notes.prepare_create(draft)
        self.assertEqual(change.preview.after, draft)
        self.assertIsNone(change.confirm(change.preview, accepted=False))
        self.assertIsNone(change.confirm(change.preview, accepted=True))
        other = self.notes.prepare_create(draft)
        self.assertIsNone(other.confirm(replace(other.preview, after=NoteDraft("Berubah")), accepted=True))
        self.assertFalse(self.root.exists())

    def test_create_persists_with_utc_timestamps_and_deduplicated_tags(self):
        change = self.notes.prepare_create(NoteDraft(" Ide ", "Baris satu\nBaris dua", ["Uji", "uji", " UI "]))
        saved = change.confirm(change.preview, accepted=True)
        self.assertIsNone(change.confirm(change.preview, accepted=True))
        self.assertEqual(saved.details, NoteDraft("Ide", "Baris satu\nBaris dua", ("ui", "uji")))
        self.assertEqual(saved.created_utc, saved.updated_utc)
        self.assertEqual(saved.created_utc.tzinfo, timezone.utc)
        self.assertEqual(LocalNotes(self.root).get(saved.note_id), saved)

    def test_search_is_casefolded_literal_paginated_and_filterable(self):
        first = self.save(NoteDraft("Straße", "Catatan progres 50%_contoh", ("Uji",)))
        second = self.save(NoteDraft("Rencana", "Catatan progres", ("Pribadi",)))
        self.assertEqual(self.notes.search("STRASSE"), (first,))
        self.assertEqual(self.notes.search("%_"), (first,))
        self.assertEqual(self.notes.search("PROGRES", tag="uji"), (first,))
        self.assertEqual(self.notes.search("progres", tag="pribadi"), (second,))
        ordered = self.notes.search()
        self.assertEqual(self.notes.search(limit=1), ordered[:1])
        self.assertEqual(self.notes.search(limit=1, offset=1), ordered[1:])

    def test_edit_and_delete_check_revision_and_maintain_tags(self):
        original = self.save(NoteDraft("Contoh", tags=("lama",)))
        stale = LocalNotes(self.root).prepare_delete(original.note_id)
        update = self.notes.prepare_update(original.note_id, NoteDraft("Ralat", tags=("baru",)))
        self.assertEqual(update.preview.before, original)
        revised = update.confirm(update.preview, accepted=True)
        self.assertEqual(revised.created_utc, original.created_utc)
        self.assertGreaterEqual(revised.updated_utc, original.updated_utc)
        self.assertEqual(revised.revision, original.revision + 1)
        self.assertEqual(self.notes.search(tag="lama"), ())
        self.assertEqual(self.notes.search(tag="baru"), (revised,))
        with self.assertRaises(NoteChangedError):
            stale.confirm(stale.preview, accepted=True)
        delete = self.notes.prepare_delete(revised.note_id)
        self.assertEqual(delete.confirm(delete.preview, accepted=True), revised)
        self.assertIsNone(self.notes.get(revised.note_id))
        with closing(sqlite3.connect(self.notes.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM note_tags").fetchone()[0], 0)

    def test_migrates_h35b_only_after_approval_and_preserves_calendar(self):
        calendar, original = self.create_calendar_event("Kalender versi 1")
        self.assertEqual(self.version(), 1)
        self.assertEqual(self.notes.search(), ())
        pending = self.notes.prepare_create(NoteDraft("Draf"))
        self.assertIsNone(pending.confirm(pending.preview, accepted=False))
        self.assertEqual(self.version(), 1)
        self.save(NoteDraft("Catatan versi 2"))
        self.assertEqual(self.version(), 2)
        self.assertEqual(calendar.list_period(date(2026, 11, 24), "day", zone="WIB"), (original,))
        self.create_calendar_event("Kalender setelah migrasi")
        self.assertEqual(self.version(), 2)

    def test_migration_rolls_back_if_schema_conflicts(self):
        calendar, original = self.create_calendar_event("Tetap ada")
        with closing(sqlite3.connect(self.notes.path)) as db, db:
            db.execute("CREATE TABLE note_tags (preserved TEXT)")
            db.execute("INSERT INTO note_tags VALUES ('sample')")
        change = self.notes.prepare_create(NoteDraft("Catatan"))
        with self.assertRaises(sqlite3.OperationalError):
            change.confirm(change.preview, accepted=True)
        self.assertEqual(self.version(), 1)
        self.assertEqual(calendar.list_period(date(2026, 11, 24), "day", zone="WIB"), (original,))
        with closing(sqlite3.connect(self.notes.path)) as db:
            self.assertEqual(db.execute("SELECT preserved FROM note_tags").fetchone()[0], "sample")
            self.assertIsNone(db.execute("SELECT name FROM sqlite_schema WHERE name='notes'").fetchone())

    def test_availability_and_validation(self):
        with self.assertRaises(ValueError):
            NoteDraft(" ", "")
        with self.assertRaises(ValueError):
            NoteDraft("Contoh", tags=("ß" * 30,))
        with self.assertRaises(ValueError):
            self.notes.search(limit=True)
        enabled = [True]
        gated = LocalNotes(self.root, available=lambda: enabled[0])
        change = gated.prepare_create(NoteDraft("Sementara"))
        enabled[0] = False
        self.assertIsNone(change.confirm(change.preview, accepted=True))
        with self.assertRaises(ValueError):
            gated.search()
        self.assertFalse(self.root.exists())


if __name__ == "__main__":
    unittest.main()
