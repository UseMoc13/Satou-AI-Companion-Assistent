"""H35-B exercises isolated calendar databases and synthetic schedules."""
from contextlib import closing
from dataclasses import replace
from datetime import date, datetime, time, timedelta
from pathlib import Path
import os
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from satou.productivity.calendar import CalendarChangedError, LocalCalendar
from satou.productivity.calendar_models import EventDraft, ScheduleActivity, plan_schedule

DAY = date(2026, 11, 24)


def event(title="Latihan", hour=14, minutes=60, *, zone="WIB", day=DAY):
    return EventDraft.from_local(title, datetime.combine(day, time(hour)),
                                 zone=zone, duration=timedelta(minutes=minutes))


class LocalCalendarTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.root = root / "synthetic calendar data"
        self.calendar = LocalCalendar(self.root)

    def save(self, draft, calendar=None):
        change = (calendar or self.calendar).prepare_create(draft)
        return change.confirm(change.preview, accepted=True)

    def test_preview_rejection_and_replay_do_not_write(self):
        self.assertEqual(self.calendar.list_period(DAY, "day", zone="WIB"), ())
        self.assertFalse(self.root.exists())
        change = self.calendar.prepare_create(event())
        self.assertFalse(self.root.exists())
        self.assertIsNone(change.confirm(change.preview, accepted=False))
        self.assertIsNone(change.confirm(change.preview, accepted=True))
        self.assertFalse(self.root.exists())
        other = self.calendar.prepare_create(event())
        self.assertIsNone(other.confirm(replace(other.preview, after=event("Beda")), accepted=True))
        self.assertFalse(self.root.exists())

    def test_approved_create_persists_and_cannot_run_twice(self):
        change = self.calendar.prepare_create(event())
        created = change.confirm(change.preview, accepted=True)
        self.assertIsNone(change.confirm(change.preview, accepted=True))
        self.assertEqual(LocalCalendar(self.root).list_period(DAY, "day", zone="WIB"), (created,))
        self.assertTrue(os.path.samefile(self.calendar.path, self.root / "productivity" / "productivity.db"))
        with closing(sqlite3.connect(self.calendar.path)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)

    def test_period_listing_handles_timezone_day_boundaries(self):
        late = self.save(event(hour=23, minutes=120, zone="WIB"))
        earlier = self.save(event("Awal bulan", hour=9, day=DAY.replace(day=1)))
        following = DAY + timedelta(days=1)
        self.assertEqual(self.calendar.list_period(DAY, "day", zone="WIB"), (late,))
        self.assertEqual(self.calendar.list_period(following, "day", zone="WIB"), (late,))
        self.assertEqual(self.calendar.list_period(DAY, "day", zone="WITA"), ())
        self.assertEqual(self.calendar.list_period(DAY, "week", zone="WIB"), (late,))
        self.assertEqual(self.calendar.list_period(DAY, "month", zone="WIB"), (earlier, late))

    def test_calendar_endpoints_touch_without_conflict_and_other_zones_overlap(self):
        earlier = self.save(event(hour=14))
        adjacent = self.calendar.prepare_create(event("Sesudah", hour=15))
        self.assertEqual(adjacent.preview.conflicts, ())
        overlapping = self.calendar.prepare_create(event("Bersamaan", hour=15, zone="WITA"))
        self.assertEqual(overlapping.preview.conflicts, (earlier,))
        self.assertIsNotNone(overlapping.confirm(overlapping.preview, accepted=True))

    def test_conflicts_changed_between_preview_and_write_require_new_preview(self):
        held = self.calendar.prepare_create(event())
        other_session = LocalCalendar(self.root)
        earlier = self.save(event("Masuk lebih dulu"), other_session)
        with self.assertRaises(CalendarChangedError):
            held.confirm(held.preview, accepted=True)
        self.assertIsNone(held.confirm(held.preview, accepted=True))
        self.assertEqual(self.calendar.list_period(DAY, "day", zone="WIB"), (earlier,))

    def test_edit_and_delete_require_fresh_revision(self):
        original = self.save(event())
        stale_delete = self.calendar.prepare_delete(original.event_id)
        update = self.calendar.prepare_update(original.event_id, event("Ralat"))
        self.assertEqual(update.preview.before, original)
        self.assertEqual(update.preview.conflicts, ())
        changed = update.confirm(update.preview, accepted=True)
        self.assertEqual(changed.revision, original.revision + 1)
        with self.assertRaises(CalendarChangedError):
            stale_delete.confirm(stale_delete.preview, accepted=True)
        delete = self.calendar.prepare_delete(changed.event_id)
        self.assertEqual(delete.confirm(delete.preview, accepted=True), changed)
        self.assertEqual(self.calendar.list_period(DAY, "day", zone="WIB"), ())

    def test_foreign_database_is_preserved(self):
        self.calendar.path.parent.mkdir(parents=True)
        with closing(sqlite3.connect(self.calendar.path)) as db, db:
            db.execute("CREATE TABLE foreign_data (text TEXT)")
            db.execute("INSERT INTO foreign_data VALUES ('sample')")
        with self.assertRaises(ValueError):
            self.calendar.prepare_create(event())
        with closing(sqlite3.connect(self.calendar.path)) as db:
            self.assertEqual(db.execute("SELECT text FROM foreign_data").fetchone(), ("sample",))
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 0)

    def test_availability_is_checked_at_confirmation(self):
        active = [True]
        calendar = LocalCalendar(self.root, available=lambda: active[0])
        change = calendar.prepare_create(event())
        active[0] = False
        self.assertIsNone(change.confirm(change.preview, accepted=True))
        self.assertFalse(self.root.exists())


class CalendarTimeTests(unittest.TestCase):
    def test_planner_uses_explicit_times_and_duration(self):
        planned = plan_schedule(DAY, (
            ScheduleActivity("Baca", time(13)),
            ScheduleActivity("Belajar", time(14), timedelta(hours=5)),
            ScheduleActivity("Rehat", time(19), timedelta(minutes=30)),
        ), zone="WIB")
        self.assertEqual([(draft.local_start.hour, draft.local_end.hour) for draft in planned],
                         [(13, 14), (14, 19), (19, 19)])
        self.assertEqual(planned[-1].local_end.minute, 30)
        with self.assertRaises(ValueError):
            plan_schedule(DAY, (ScheduleActivity("Belum selesai", time(19)),), zone="WIB")
        with self.assertRaises(ValueError):
            plan_schedule(DAY, (
                ScheduleActivity("Satu", time(13), timedelta(hours=2)),
                ScheduleActivity("Dua", time(14), timedelta(hours=1)),
            ), zone="WIB")

    def test_named_zone_rejects_ambiguous_or_missing_wall_time(self):
        try:
            ZoneInfo("America/New_York")
        except ZoneInfoNotFoundError:
            with self.assertRaisesRegex(ValueError, "Zona waktu tidak tersedia"):
                event(zone="America/New_York")
            return
        for start in (datetime(2026, 3, 8, 2, 30), datetime(2026, 11, 1, 1, 30)):
            with self.subTest(start=start), self.assertRaisesRegex(ValueError, "ambigu"):
                EventDraft.from_local("Tes sintetis", start, zone="America/New_York", duration=timedelta(hours=1))


if __name__ == "__main__":
    unittest.main()
