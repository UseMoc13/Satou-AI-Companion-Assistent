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
    def __init__(self, path: Path, *, character_id: str = ""):
        if character_id not in {"", "satou", "capri"}:
            raise ValueError("Unknown memory character")
        self.character_id = character_id
        self._assistant_owner = "assistant:capri" if character_id == "capri" else "assistant"
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS memories (id INTEGER PRIMARY KEY, content TEXT NOT NULL UNIQUE, category TEXT NOT NULL DEFAULT 'manual', created_at TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS interactions (id INTEGER PRIMARY KEY, role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS tool_audit (id INTEGER PRIMARY KEY, tool TEXT NOT NULL, decision TEXT NOT NULL, created_at TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS companion_facts (id INTEGER PRIMARY KEY, owner TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, UNIQUE(owner,key,value))")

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
        # H36: the integrated suite catalog supplies fixed, source-owned IDs.
        # No arguments, prompts, app names, window titles, or private UI content.
        from satou.tools.agent_desktop_suite_catalog_h36 import SPECS
        if type(name) is not str or name not in {
            "system_status", "workspace_files", "read_workspace_file",
            "agent_desktop_status", "agent_desktop_notepad_summary",
            "agent_desktop_inventory", *SPECS,
        }:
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

    def remember_fact(self, owner: str, key: str, value: str) -> bool:
        """Add one structured, explicitly approved fact without altering legacy data."""
        if owner not in {"user", "assistant"} or key not in {"name", "likes", "project", "other"}:
            raise ValueError("Invalid memory owner/category")
        if owner == "assistant":
            if self.character_id and key == "name":
                raise ValueError("Character identity is set at startup")
            owner = self._assistant_owner
        value = " ".join(value.strip().split())
        if not 2 <= len(value) <= 150:
            raise ValueError("Memory value must be 2-150 characters")
        from satou.memory.extraction import _SENSITIVE
        if _SENSITIVE.search(value):
            raise ValueError("Sensitive information is not stored automatically")
        with self.connect() as db:
            if key == "name":
                # A name is single-valued per owner. Replace previous name.
                existing = db.execute(
                    "SELECT value FROM companion_facts WHERE owner=? AND key=?",
                    (owner, key)
                ).fetchall()
                if len(existing) == 1 and existing[0][0].casefold() == value.casefold():
                    return False
                db.execute("DELETE FROM companion_facts WHERE owner=? AND key=?", (owner, key))
            existing = db.execute(
                "SELECT 1 FROM companion_facts WHERE owner=? AND key=? AND lower(value)=lower(?)",
                (owner, key, value)
            ).fetchone()
            if existing:
                return False
            now = timestamp()
            db.execute(
                "INSERT INTO companion_facts(owner,key,value,created_at,updated_at) "
                "VALUES (?,?,?,?,?)", (owner, key, value, now, now)
            )
            return True

    def list_facts(self, owner: str | None = None) -> list[tuple[int, str, str, str]]:
        if owner is not None and owner not in {"user", "assistant"}:
            raise ValueError("Invalid memory owner")
        with self.connect() as db:
            owners = ("user", self._assistant_owner) if owner is None else (
                self._assistant_owner if owner == "assistant" else "user",)
            placeholders = ",".join("?" for _ in owners)
            rows = db.execute(
                f"SELECT id,owner,key,value FROM companion_facts WHERE owner IN ({placeholders}) ORDER BY id",
                owners).fetchall()
            return [(ident, "assistant" if stored == self._assistant_owner else stored, key, value)
                    for ident, stored, key, value in rows
                    if not (self.character_id and stored == self._assistant_owner and key == "name")]

    def _fact_owner_token(self, owner: str) -> str:
        if owner == "user":
            return "user"
        if owner == "assistant":
            return self._assistant_owner
        raise ValueError("Invalid fact owner")

    def list_fact_details(self, owner: str, *, page: int = 0, page_size: int = 20) -> dict:
        """Paginated view of the original companion_facts rows; no migration.

        Character identity records are deliberately excluded from editable UI.
        """
        stored = self._fact_owner_token(owner)
        if type(page) is not int or not 0 <= page <= 999:
            raise ValueError("Invalid facts page")
        if type(page_size) is not int or not 1 <= page_size <= 20:
            raise ValueError("Invalid facts page size")
        filter_sql = "owner=? AND NOT (owner!='user' AND key='name')"
        with self.connect() as db:
            total = db.execute(
                "SELECT count(*) FROM companion_facts WHERE " + filter_sql,
                (stored,),
            ).fetchone()[0]
            rows = db.execute(
                "SELECT id,key,value,created_at,updated_at FROM companion_facts "
                "WHERE " + filter_sql + " ORDER BY id DESC LIMIT ? OFFSET ?",
                (stored, page_size, page * page_size),
            ).fetchall()
        return {
            "source": "legacy:companion_facts",
            "owner": owner, "page": page, "page_size": page_size,
            "total": total,
            "items": [
                {"id": ident, "owner": owner, "key": key, "value": value,
                 "created_at": created, "updated_at": updated}
                for ident, key, value, created, updated in rows
            ],
        }

    def _checked_fact(self, db, ident: int, owner: str, key: str, expected_value: str):
        stored = self._fact_owner_token(owner)
        if type(ident) is not int or ident < 1 or key not in {"name", "likes", "project", "other"}:
            raise ValueError("Invalid fact selection")
        if stored != "user" and key == "name":
            raise ValueError("Character identity is managed in character settings")
        row = db.execute(
            "SELECT owner,key,value FROM companion_facts WHERE id=? AND owner=? AND key=?",
            (ident, stored, key),
        ).fetchone()
        if row is None:
            raise ValueError("Fact no longer exists or is outside selected scope")
        if type(expected_value) is not str or row[2] != expected_value:
            raise ValueError("Fact changed since the list was loaded; refresh first")
        return stored, row[2]

    def edit_fact_checked(self, ident: int, owner: str, key: str, value: str,
                          *, expected_value: str) -> None:
        """Edit in place, preserving record ID/creation time and user/character scope."""
        from satou.memory.extraction import _SENSITIVE
        if type(value) is not str or any(ord(ch) < 32 or 0xD800 <= ord(ch) <= 0xDFFF
                                         for ch in value):
            raise ValueError("Invalid fact text")
        value = " ".join(value.strip().split())
        if not 2 <= len(value) <= 150 or _SENSITIVE.search(value):
            raise ValueError("Fact value must be 2-150 non-sensitive characters")
        with self.connect() as db:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE")
            stored, old_value = self._checked_fact(db, ident, owner, key, expected_value)
            if old_value == value:
                return
            duplicate = db.execute(
                "SELECT 1 FROM companion_facts WHERE owner=? AND key=? AND "
                "lower(value)=lower(?) AND id!=?",
                (stored, key, value, ident),
            ).fetchone()
            if duplicate:
                raise ValueError("A fact with the same value already exists")
            if key == "name":
                another = db.execute(
                    "SELECT 1 FROM companion_facts WHERE owner=? AND key=? AND id!=?",
                    (stored, key, ident),
                ).fetchone()
                if another:
                    raise ValueError("Multiple names exist; use the existing fact controls")
            db.execute(
                "UPDATE companion_facts SET value=?,updated_at=? WHERE id=? AND owner=? AND key=?",
                (value, timestamp(), ident, stored, key),
            )

    def delete_fact_checked(self, ident: int, owner: str, key: str,
                            *, expected_value: str) -> None:
        """Delete exactly one existing legacy record after scope/selection checks."""
        with self.connect() as db:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE")
            stored, _ = self._checked_fact(db, ident, owner, key, expected_value)
            cursor = db.execute(
                "DELETE FROM companion_facts WHERE id=? AND owner=? AND key=?",
                (ident, stored, key),
            )
            if cursor.rowcount != 1:
                raise ValueError("Selected fact no longer exists")

    def forget_fact(self, ident: int) -> bool:
        if not isinstance(ident, int) or ident < 1:
            raise ValueError("Invalid memory identifier")
        with self.connect() as db:
            return db.execute(
                "DELETE FROM companion_facts WHERE id=? AND owner IN (?,?)",
                (ident, "user", self._assistant_owner)
            ).rowcount > 0

    def relevant_facts(self, query: str, limit: int = 5) -> list[str]:
        """Small lexical scorer, no extra model, no embeddings or external calls."""
        if not 1 <= limit <= 20:
            raise ValueError("Invalid memory limit")
        import re
        words = {w for w in re.findall(r"\w+", query.casefold()) if len(w) > 3}
        rows = self.list_facts()
        scored = []
        lowered_query = query.casefold()
        wants_user_name = any(x in lowered_query for x in (
            "nama saya", "nama aku", "namaku", "panggil saya", "panggil aku"
        ))
        wants_assistant_name = any(x in lowered_query for x in (
            "nama kamu", "namamu", "nama satou", "siapa namamu"
        ))
        profile_question = any(phrase in query.casefold() for phrase in (
            "apa yang kamu ingat", "apa yang kau ingat",
            "apa yang kamu tahu tentang saya", "apa yang kamu ketahui tentang saya",
            "apa yang kamu ingat tentang aku", "ingat tentang saya",
        ))
        for _id, owner, key, value in rows:
            value_words = set(re.findall(r"\w+", value.casefold()))
            overlap = len(words & value_words)
            if profile_question and owner == "user":
                overlap += 2
            if key == "name" and owner == "user" and wants_user_name:
                overlap += 2
            if key == "name" and owner == "assistant" and wants_assistant_name:
                overlap += 2
            if key == "name" and owner == "assistant" and wants_user_name:
                continue
            if key == "name" and owner == "user" and wants_assistant_name:
                continue
            if "suka" in query.casefold() and key == "likes":
                overlap += 2
            # General preference questions about games need not repeat a
            # stored game's exact title to retrieve the user's likes.
            if key == "likes" and any(term in lowered_query for term in (
                "game", "gim", "permainan", "bermain", "gaming"
            )) and any(term in value.casefold() for term in (
                "game", "gim", "bermain", "gaming", "permainan"
            )):
                overlap += 1
            if ("proyek" in query.casefold() or "project" in query.casefold()) and key == "project":
                overlap += 2
            if overlap:
                scored.append((overlap, _id, f"{owner}.{key}: {value}"))
        scored.sort(key=lambda x: (-x[0], x[1]))
        return [entry[2] for entry in scored[:limit]]
