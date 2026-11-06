"""Separate v2 SQLite schema; never touches original source databases.

Every connection is transaction-managed AND explicitly closed. sqlite3.Connection
as a context manager commits/rolls back but does not close the handle, which
causes WinError 32 on Windows when temporary SQLite files are deleted.
"""
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timezone


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


class MemoryStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS memories (id INTEGER PRIMARY KEY, content TEXT NOT NULL UNIQUE, category TEXT NOT NULL DEFAULT 'manual', created_at TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS interactions (id INTEGER PRIMARY KEY, role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS tool_audit (id INTEGER PRIMARY KEY, tool TEXT NOT NULL, decision TEXT NOT NULL, created_at TEXT NOT NULL)")

    @contextmanager
    def connect(self):
        """Create one short-lived connection, commit or roll back, then close."""
        db = sqlite3.connect(self.path)
        try:
            with db:
                yield db
        finally:
            db.close()

    def remember(self, content: str, category: str = 'manual') -> bool:
        content = content.strip()
        if not content:
            return False
        with self.connect() as db:
            cursor = db.execute("INSERT OR IGNORE INTO memories(content, category, created_at) VALUES (?,?,?)", (content, category, timestamp()))
            return cursor.rowcount == 1

    def all_memories(self) -> list[tuple[int, str]]:
        with self.connect() as db:
            return db.execute("SELECT id, content FROM memories ORDER BY id").fetchall()

    def forget(self, ident: int) -> bool:
        with self.connect() as db:
            return db.execute("DELETE FROM memories WHERE id=?", (ident,)).rowcount > 0

    def search(self, query: str, limit: int = 5) -> list[str]:
        # Deterministic lexical baseline. Semantic embeddings are reserved for next migration step.
        terms = {w.strip('.,!?()[]{}:;"\'').lower() for w in query.split() if len(w) > 3}
        ranked = []
        for _, content in self.all_memories():
            normalized = content.lower()
            score = sum(1 for term in terms if term and term in normalized)
            if score:
                ranked.append((score, content))
        ranked.sort(key=lambda item: item[0], reverse=True)
        return [content for _, content in ranked[:limit]]

    def log(self, role: str, content: str):
        with self.connect() as db:
            db.execute("INSERT INTO interactions(role,content,created_at) VALUES (?,?,?)", (role,content,timestamp()))

    def audit_tool(self, name: str, decision: str) -> None:
        """Store only minimal tool metadata: never prompts, file paths or content."""
        if decision not in {"proposed", "approved", "denied", "completed", "failed"}:
            raise ValueError("Invalid tool audit decision")
        if name not in {"system_status", "workspace_files", "read_workspace_file"}:
            raise ValueError("Tool tidak dikenal")
        with self.connect() as db:
            db.execute(
                "INSERT INTO tool_audit(tool,decision,created_at) VALUES (?,?,?)",
                (name, decision, timestamp()),
            )

    def recent_tool_audit(self, limit: int = 20) -> list[tuple[str, str, str]]:
        if not 1 <= limit <= 100:
            raise ValueError("Invalid audit limit")
        with self.connect() as db:
            return db.execute(
                "SELECT tool,decision,created_at FROM tool_audit "
                "ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
