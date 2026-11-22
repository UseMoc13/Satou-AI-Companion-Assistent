"""Manually curated local long-term memory for managed Satou and Capri.

This table is deliberately separate from old companion_facts, freeform
memories, logs and recent dialogue. Nothing is auto-created from AI output.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3

from satou.memory.character_context import CHARACTERS
from satou.memory.extraction import _SENSITIVE

REQUEST_ID = re.compile(r"^library-[A-Za-z0-9_-]{1,40}$")
SCOPES = frozenset(("shared", "character"))
CATEGORIES = {
    "shared": frozenset(("preference", "project", "note")),
    "character": frozenset(("experience", "note")),
}
MAX_ITEMS = 24  # independent quota for shared, Satou and Capri
MAX_TITLE = 60
MAX_CONTENT = 280
_WORDS = re.compile(r"\w+", re.UNICODE)
_STOP = frozenset(("apa", "apakah", "yang", "kamu", "kau", "saya", "aku",
                   "sudah", "masih", "pernah", "ingat", "tentang", "sebelumnya",
                   "dari", "untuk", "dan", "dengan", "bisa", "ini", "itu",
                   "what", "the", "you", "your", "remember", "about"))
_TOPIC = {
    "project": frozenset(("proyek", "projek", "project", "coding", "kerjaan")),
    "preference": frozenset(("suka", "favorit", "preferensi", "selera", "pilihan")),
    "experience": frozenset(("pengalaman", "bersama", "momen", "kejadian")),
    "note": frozenset(("catatan", "ingat", "informasi")),
}


def _validate_target(scope, character):
    if type(scope) is not str or scope not in SCOPES:
        raise ValueError("Unknown memory scope")
    if type(character) is not str or character not in CHARACTERS:
        raise ValueError("Unknown character")


def _validate_text(value, maximum, name, *, multiline=False):
    if multiline and type(value) is str:
        # Windows multiline TextBox uses CRLF; normalize before checking
        # length and control codes. Standalone CR remains disallowed.
        value = value.replace("\r\n", "\n")
    if type(value) is not str or not 2 <= len(value.strip()) <= maximum:
        raise ValueError(f"Invalid memory {name}")
    if any(0xD800 <= ord(ch) <= 0xDFFF or
           (ord(ch) < 32 and (not multiline or ch != "\n")) for ch in value):
        raise ValueError(f"Invalid memory {name}")
    if _SENSITIVE.search(value):
        raise ValueError("Sensitive keywords cannot be stored")
    result = value.strip()
    if not multiline and ("\n" in result or "\r" in result):
        raise ValueError(f"Invalid memory {name}")
    return result


def _validate_entry(scope, character, category, title, content):
    _validate_target(scope, character)
    if type(category) is not str or category not in CATEGORIES[scope]:
        raise ValueError("Invalid memory category")
    return (_validate_text(title, MAX_TITLE, "title"),
            _validate_text(content, MAX_CONTENT, "content", multiline=True))


def _words(value):
    return {w for w in _WORDS.findall(value.casefold()) if len(w) > 2 and w not in _STOP}


class StructuredMemory:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS managed_memory (
                    id INTEGER PRIMARY KEY,
                    scope TEXT NOT NULL CHECK(scope IN ('shared','character')),
                    character TEXT NOT NULL,
                    category TEXT NOT NULL,
                    title TEXT NOT NULL COLLATE NOCASE,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    CHECK ((scope='shared' AND character='') OR
                           (scope='character' AND character IN ('satou','capri'))),
                    UNIQUE(scope, character, category, title)
                )""")
            db.execute("CREATE INDEX IF NOT EXISTS managed_memory_scope ON managed_memory(scope,character,id)")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=2)
        try:
            db.execute("PRAGMA secure_delete=ON")
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def _row(row):
        ident, scope, character, category, title, content, updated_at = row
        return {"id": ident, "scope": scope, "character": character,
                "category": category, "title": title, "content": content,
                "updated_at": updated_at}

    def list_entries(self, scope, character):
        _validate_target(scope, character)
        selected = character if scope == "character" else ""
        with self.connect() as db:
            rows = db.execute(
                "SELECT id,scope,character,category,title,content,updated_at "
                "FROM managed_memory WHERE scope=? AND character=? ORDER BY id DESC LIMIT ?",
                (scope, selected, MAX_ITEMS)).fetchall()
        return [self._row(row) for row in rows]

    def _count(self, db, scope, character):
        return db.execute("SELECT count(*) FROM managed_memory WHERE scope=? AND character=?",
                          (scope, character)).fetchone()[0]

    def add(self, scope, character, category, title, content):
        title, content = _validate_entry(scope, character, category, title, content)
        selected = character if scope == "character" else ""
        now = datetime.now(timezone.utc).isoformat()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if self._count(db, scope, selected) >= MAX_ITEMS:
                raise ValueError("Memory category full; edit or delete an old entry")
            try:
                cursor = db.execute(
                    "INSERT INTO managed_memory(scope,character,category,title,content,created_at,updated_at) "
                    "VALUES (?,?,?,?,?,?,?)", (scope, selected, category, title, content, now, now))
            except sqlite3.IntegrityError as exc:
                raise ValueError("An entry with this label and category already exists") from exc
            return cursor.lastrowid

    def edit(self, scope, character, ident, category, title, content):
        title, content = _validate_entry(scope, character, category, title, content)
        if type(ident) is not int or ident < 1:
            raise ValueError("Invalid entry identifier")
        selected = character if scope == "character" else ""
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                cursor = db.execute(
                    "UPDATE managed_memory SET category=?,title=?,content=?,updated_at=? "
                    "WHERE id=? AND scope=? AND character=?",
                    (category, title, content, datetime.now(timezone.utc).isoformat(),
                     ident, scope, selected))
            except sqlite3.IntegrityError as exc:
                raise ValueError("An entry with this label and category already exists") from exc
            if cursor.rowcount != 1:
                raise ValueError("Selected memory no longer exists")

    def delete(self, scope, character, ident):
        _validate_target(scope, character)
        if type(ident) is not int or ident < 1:
            raise ValueError("Invalid entry identifier")
        selected = character if scope == "character" else ""
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            cursor = db.execute("DELETE FROM managed_memory WHERE id=? AND scope=? AND character=?",
                                (ident, scope, selected))
            if cursor.rowcount != 1:
                raise ValueError("Selected memory no longer exists")

    def relevant(self, question, character, *, limit=3, budget=560):
        """Small deterministic lexical scorer. No embedding or second model."""
        if type(character) is not str or character not in CHARACTERS:
            return []
        if type(question) is not str or not 1 <= limit <= 5 or not 100 <= budget <= 1000:
            return []
        words = _words(question)
        if not words:
            return []
        with self.connect() as db:
            rows = db.execute(
                "SELECT id,scope,character,category,title,content,updated_at FROM managed_memory "
                "WHERE scope='shared' OR (scope='character' AND character=?)",
                (character,)).fetchall()
        ranked = []
        for row in rows:
            entry = self._row(row)
            match = words & _words(entry["title"] + " " + entry["content"])
            aliases = _TOPIC.get(entry["category"], frozenset())
            category_match = bool(words & aliases)
            score = 3 * len(match) + (2 if category_match else 0)
            if score:
                ranked.append((score, entry["id"], entry))
        ranked.sort(key=lambda item: (-item[0], -item[1]))
        results, used = [], 0
        for _, _, item in ranked:
            label = "pengguna" if item["scope"] == "shared" else character
            # A JSON string prevents line-oriented prompt format confusion;
            # model must still treat all stored values as untrusted data.
            statement = f"managed.{label}.{item['category']}: " + json.dumps(
                {"judul": item["title"], "isi": item["content"]}, ensure_ascii=False)
            if used + len(statement) > budget:
                continue
            used += len(statement)
            results.append(statement)
            if len(results) >= limit:
                break
        return results

    def direct_recall(self, question, character):
        """Only an explicit broad typed-memory question, with exact category."""
        if type(question) is not str or len(question) > 200 or character not in CHARACTERS:
            return None
        text = " ".join(question.casefold().split()).strip("?!. ")
        starters = ("apa yang kamu ingat tentang ", "apa yang kau ingat tentang ",
                    "apa yang kamu simpan tentang ", "what do you remember about ")
        if not any(text.startswith(start) for start in starters):
            return None
        if any(word in text for word in ("proyek", "projek", "project")):
            category = "project"
        elif any(word in text for word in ("preferensi", "kesukaan", "favorit")):
            category = "preference"
        elif any(word in text for word in ("pengalaman", "momen")):
            category = "experience"
        else:
            return None
        scope = "shared" if category in ("project", "preference") else "character"
        items = [x for x in self.list_entries(scope, character) if x["category"] == category]
        if not items:
            return None
        entries = "; ".join(f"{item['title']}: {item['content']}" for item in items[:3])
        # Contents are user-authored and may already end in punctuation.
        # Do not append a second full stop to complete sentences.
        ending = "" if entries.endswith((".", "!", "?")) else "."
        return "Berdasarkan memori yang kamu simpan: " + entries + ending


def validate_library_request(line):
    """Strict message envelope. Invalid packets cause zero disk mutations."""
    try:
        if type(line) is not str or len(line.encode("utf-8")) > 4096:
            return None
        packet = json.loads(line)
        if type(packet) is not dict or set(packet) != {"version", "type", "request_id", "payload"}:
            return None
        if type(packet["version"]) is not int or packet["version"] != 1 or packet["type"] != "library.request":
            return None
        ident, data = packet["request_id"], packet["payload"]
        if type(ident) is not str or not REQUEST_ID.fullmatch(ident) or type(data) is not dict:
            return None
        if not {"character", "scope", "action"} <= set(data):
            return None
        _validate_target(data["scope"], data["character"])
        action = data["action"]
        if type(action) is not str or action not in ("list", "add", "edit", "delete"):
            return None
        fields = {"character", "scope", "action"}
        if action in ("add", "edit"):
            fields |= {"category", "title", "content"}
            _validate_entry(data["scope"], data["character"], data.get("category"),
                            data.get("title"), data.get("content"))
        if action in ("edit", "delete"):
            fields.add("entry_id")
            if type(data.get("entry_id")) is not int or data["entry_id"] < 1:
                return None
        if set(data) != fields:
            return None
        return ident, data
    except (ValueError, TypeError, OverflowError, RecursionError, UnicodeError):
        return None
