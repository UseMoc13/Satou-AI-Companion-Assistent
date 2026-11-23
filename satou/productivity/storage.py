"""Shared SQLite storage for local productivity services."""
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3

_APPLICATION_ID = 0x53415443
CALENDAR_SCHEMA = 1
NOTES_SCHEMA = 2
TODOS_SCHEMA = 3
REMINDERS_SCHEMA = 4
_MIGRATIONS = {
    CALENDAR_SCHEMA: (
        """CREATE TABLE calendar_events (
            event_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            start_utc TEXT NOT NULL,
            end_utc TEXT NOT NULL CHECK(end_utc > start_utc),
            zone TEXT NOT NULL,
            revision INTEGER NOT NULL CHECK(revision > 0)
        )""",
        "CREATE INDEX calendar_events_start ON calendar_events(start_utc)",
    ),
    NOTES_SCHEMA: (
        """CREATE TABLE notes (
            note_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            created_utc TEXT NOT NULL,
            updated_utc TEXT NOT NULL,
            revision INTEGER NOT NULL CHECK(revision > 0)
        )""",
        """CREATE TABLE note_tags (
            note_id TEXT NOT NULL REFERENCES notes(note_id) ON DELETE CASCADE,
            tag TEXT NOT NULL,
            PRIMARY KEY(note_id, tag)
        )""",
        "CREATE INDEX notes_updated ON notes(updated_utc DESC, note_id)",
        "CREATE INDEX note_tags_tag ON note_tags(tag, note_id)",
    ),
    TODOS_SCHEMA: (
        """CREATE TABLE todos (
            todo_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('pending', 'in_progress', 'completed')),
            priority TEXT NOT NULL CHECK(priority IN ('low', 'normal', 'high')),
            due_utc TEXT,
            created_utc TEXT NOT NULL,
            updated_utc TEXT NOT NULL,
            revision INTEGER NOT NULL CHECK(revision > 0)
        )""",
        """CREATE TABLE todo_items (
            item_id TEXT PRIMARY KEY,
            todo_id TEXT NOT NULL REFERENCES todos(todo_id) ON DELETE CASCADE,
            position INTEGER NOT NULL CHECK(position >= 0),
            label TEXT NOT NULL,
            is_done INTEGER NOT NULL CHECK(is_done IN (0, 1)),
            UNIQUE(todo_id, position)
        )""",
        "CREATE INDEX todos_status_due ON todos(status, due_utc)",
        "CREATE INDEX todo_items_parent ON todo_items(todo_id, position)",
    ),
    REMINDERS_SCHEMA: (
        """CREATE TABLE reminders (
            reminder_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            trigger_utc TEXT NOT NULL,
            zone TEXT NOT NULL,
            todo_id TEXT REFERENCES todos(todo_id) ON DELETE SET NULL,
            state TEXT NOT NULL CHECK(state IN ('pending', 'delivered', 'dismissed')),
            snoozed_until_utc TEXT,
            delivered_utc TEXT,
            created_utc TEXT NOT NULL,
            updated_utc TEXT NOT NULL,
            revision INTEGER NOT NULL CHECK(revision > 0)
        )""",
        "CREATE INDEX reminders_due ON reminders(state, trigger_utc, snoozed_until_utc)",
        "CREATE INDEX reminders_todo ON reminders(todo_id)",
    ),
}


class ProductivityDatabase:
    def __init__(self, data_dir: Path):
        self.path = Path(data_dir).resolve() / "productivity" / "productivity.db"

    def _connect(self, mode: str) -> sqlite3.Connection:
        db = sqlite3.connect(self.path.as_uri() + f"?mode={mode}", uri=True)
        db.row_factory = sqlite3.Row
        return db

    @staticmethod
    def _version(db: sqlite3.Connection, *, creating: bool = False) -> int:
        app_id = db.execute("PRAGMA application_id").fetchone()[0]
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if creating and (app_id, version) == (0, 0):
            if db.execute("SELECT 1 FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' LIMIT 1").fetchone():
                raise ValueError("Database ini bukan database produktivitas Satou.")
            return 0
        if app_id != _APPLICATION_ID or version not in _MIGRATIONS:
            raise ValueError("Versi database produktivitas tidak didukung.")
        return version

    @contextmanager
    def read(self, minimum_version: int):
        if not self.path.exists():
            yield None
            return
        with closing(self._connect("ro")) as db:
            db.execute("BEGIN")
            yield db if self._version(db) >= minimum_version else None

    @contextmanager
    def write(self, minimum_version: int, *, creating: bool):
        if creating:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect("rwc" if creating else "rw")) as db, db:
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("BEGIN IMMEDIATE")
            version = self._version(db, creating=creating)
            if not creating and version < minimum_version:
                raise ValueError("Fitur belum tersedia dalam versi database ini.")
            if version == 0:
                db.execute(f"PRAGMA application_id = {_APPLICATION_ID}")
            for target in range(version + 1, minimum_version + 1):
                for statement in _MIGRATIONS[target]:
                    db.execute(statement)
                db.execute(f"PRAGMA user_version = {target}")
            yield db
