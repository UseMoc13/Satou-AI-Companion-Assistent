"""Opt-in local recent dialogue, independent of facts and legacy interaction logs."""
from contextlib import contextmanager
from pathlib import Path
import json
import re
import sqlite3
from satou.memory.extraction import _SENSITIVE

CHARACTERS = frozenset(("satou", "capri"))
REQUEST_ID = re.compile(r"^memory-[A-Za-z0-9_-]{1,40}$")
MAX_TURNS = 12
MAX_MESSAGE = 4000
MAX_CONTEXT_CHARS = 12000


def validate_character(character):
    if type(character) is not str or character not in CHARACTERS:
        raise ValueError("Invalid character")


class CharacterContext:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS preferences (character TEXT PRIMARY KEY, enabled INTEGER NOT NULL CHECK(enabled IN (0,1)))")
            db.execute("CREATE TABLE IF NOT EXISTS turns (id INTEGER PRIMARY KEY, character TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS character_turns ON turns(character,id)")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=2)
        try:
            db.execute("PRAGMA secure_delete=ON")
            with db:
                yield db
        finally:
            db.close()

    def enabled(self, character):
        validate_character(character)
        with self.connect() as db:
            row = db.execute("SELECT enabled FROM preferences WHERE character=?", (character,)).fetchone()
            return bool(row and row[0] == 1)

    def configure(self, character, enabled):
        validate_character(character)
        if type(enabled) is not bool:
            raise ValueError("Invalid toggle")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO preferences(character,enabled) VALUES (?,?) ON CONFLICT(character) DO UPDATE SET enabled=excluded.enabled", (character,int(enabled)))
            if not enabled:
                db.execute("DELETE FROM turns WHERE character=?", (character,))

    def clear(self, character):
        validate_character(character)
        with self.connect() as db:
            db.execute("DELETE FROM turns WHERE character=?", (character,))

    def append(self, character, question, answer):
        validate_character(character)
        if any(type(value) is not str or not value.strip() or len(value) > MAX_MESSAGE
               or _SENSITIVE.search(value) or "\x00" in value
               or any(0xD800 <= ord(ch) <= 0xDFFF for ch in value)
               for value in (question, answer)):
            return False
        if question.lstrip().startswith(("/", "!")):
            return False
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            enabled = db.execute("SELECT enabled FROM preferences WHERE character=?", (character,)).fetchone()
            if not enabled or enabled[0] != 1:
                return False
            db.execute("INSERT INTO turns(character,question,answer) VALUES (?,?,?)", (character,question,answer))
            rows = db.execute("SELECT id,length(question)+length(answer) FROM turns WHERE character=? ORDER BY id DESC", (character,)).fetchall()
            total = 0
            keep = []
            for ident, size in rows:
                total += size
                if len(keep) >= MAX_TURNS or total > MAX_CONTEXT_CHARS:
                    break
                keep.append(ident)
            db.execute("DELETE FROM turns WHERE character=? AND id NOT IN (" + ",".join("?" for _ in keep) + ")", (character,*keep))
            return True

    def history(self, character):
        validate_character(character)
        with self.connect() as db:
            rows = db.execute("SELECT question,answer FROM turns WHERE character=? AND EXISTS (SELECT 1 FROM preferences WHERE character=? AND enabled=1) ORDER BY id DESC LIMIT ?", (character,character,MAX_TURNS)).fetchall()
        history = []
        total = 0
        for question,answer in rows:
            if any(type(text) is not str or not text.strip() or len(text)>MAX_MESSAGE or _SENSITIVE.search(text) for text in (question,answer)):
                continue
            total += len(question)+len(answer)
            if total > MAX_CONTEXT_CHARS:
                break
            history[0:0] = [{"role":"user","content":question},{"role":"assistant","content":answer}]
        return history

    def summary(self, character):
        enabled = self.enabled(character)
        rows = self.history(character)
        # Bounded previews, only on an explicit local Settings request.
        return {"enabled": enabled, "turns": len(rows)//2,
                "preview": rows[-4:] and "\n\n".join(
                    ("Kamu: " if row["role"] == "user" else character.title()+": ")+row["content"][:500]
                    for row in rows[-4:]) or ""}


def validate_memory_request(line):
    try:
        if type(line) is not str or len(line.encode("utf-8")) > 512:
            return None
        body = json.loads(line)
        if type(body) is not dict or set(body) != {"version","type","request_id","payload"}:
            return None
        if type(body["version"]) is not int or body["version"] != 1 or body["type"] != "memory.request":
            return None
        ident, data = body["request_id"],body["payload"]
        if type(ident) is not str or not REQUEST_ID.fullmatch(ident) or type(data) is not dict:
            return None
        validate_character(data.get("character"))
        action = data.get("action")
        if type(action) is not str or action not in ("load","enable","disable","clear"):
            return None
        if set(data) != {"character","action"}:
            return None
        return ident,data
    except (ValueError, TypeError, RecursionError):
        return None
