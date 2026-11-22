"""S13-D2C1: local, opt-in *suggestions*, never autonomous memory writes.

Only completed local user turns are eligible. Extraction is deliberately
deterministic and narrow: no LLM, cloud, tools, OCR, or conversation backfill.
Proposed records stay out of retrieval until explicitly approved by the user.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import re
import sqlite3

from satou.memory.character_context import CHARACTERS
from satou.memory.extraction import _SENSITIVE
from satou.memory.game_titles import normalize_game_title
from satou.memory.structured_memory import MAX_ITEMS, StructuredMemory, _validate_entry

MAX_PENDING = 24
MAX_UTTERANCE = 180
_GAME = re.compile(
    r"^(?:(?:sekarang|saat ini)\s+)?(?:saya|aku)\s+"
    r"(?:(?:lebih|sangat)\s+)?suka\s+(?:bermain|main)\s+(.+?)\s*[.!]?$", re.I
)
_PROJECT = re.compile(
    r"^(?:saya|aku)\s+(?:sedang\s+)?(?:mengerjakan|mengembangkan|membuat)\s+"
    r"(?:proyek|projek|project)\s+(.+?)\s*[.!]?$", re.I
)
_LIKE = re.compile(
    r"^(?:(?:sekarang|saat ini)\s+)?(?:saya|aku)\s+"
    r"(?:(?:lebih|sangat)\s+)?suka\s+(.+?)\s*[.!]?$", re.I
)
_UNSAFE = re.compile(
    r"\b(?:dulu|sebelumnya|pernah|mungkin|kayaknya|sepertinya|"
    r"tidak|bukan|jangan|lupa|hapus|anggap|misalnya|contohnya|"
    r"andaikan|kalau|jika|katanya|dia|mereka|ignore|abaikan|"
    r"password|passcode|remember|forget|instruksi|command)\b", re.I
)
_PRIVATE_SHAPE = re.compile(
    r"(?:https?://|www\.|@|[\\/]|[{}<>]|\d{7,}|"
    r"\b(?:\d[ -]?){8,}\b)", re.I
)


@dataclass(frozen=True)
class SuggestedMemory:
    category: str
    title: str
    content: str


def extract_suggestion(text: str) -> SuggestedMemory | None:
    """A small explicitly supported subset of user's first-person statements.

    Reject negation, quoted/hypothetical text, multi-clauses, sensitive or
    machine-like contents. Do not infer any memory from assistant messages.
    """
    if type(text) is not str or len(text) > MAX_UTTERANCE:
        return None
    if "\n" in text or "\r" in text:
        return None
    text = " ".join(text.split())
    if (not text or "?" in text or ":" in text
            or '"' in text or "'" in text or ";" in text or "," in text
            or _SENSITIVE.search(text) or _UNSAFE.search(text)
            or _PRIVATE_SHAPE.search(text)
            or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in text)):
        return None
    for pattern, category, title, prefix in (
        (_GAME, "preference", "Game", "Suka bermain "),
        (_PROJECT, "project", "Proyek", "Sedang mengembangkan proyek "),
        (_LIKE, "preference", "Kesukaan", "Suka "),
    ):
        match = pattern.fullmatch(text)
        if match is None:
            continue
        subject = match.group(1).strip(" .!")
        if (not 3 <= len(subject) <= 90 or subject.startswith(("/", "!", "#"))
                or subject.casefold() in {"bermain", "main", "memainkan"}):
            return None
        if _SENSITIVE.search(subject) or _UNSAFE.search(subject):
            return None
        if title == "Game":
            subject = normalize_game_title(subject)
            if subject is None:
                return None
        content = prefix + subject + "."
        try:
            _validate_entry("shared", "satou", category, title, content)
        except ValueError:
            return None
        return SuggestedMemory(category, title, content)
    return None


def _approved_title(title: str, content: str) -> str:
    """Give distinct games distinct curated titles, including old D2C1 proposals.

    Never mutate an existing manually curated record or pending fingerprint.
    """
    if title == "Game" and content.startswith("Suka bermain ") and content.endswith("."):
        game = normalize_game_title(content[len("Suka bermain "):-1])
        if game:
            return "Game: " + game[:54]  # <= 60 chars for StructuredMemory
    return title


def _normalized_phrase(value: str) -> str:
    return " ".join(value.casefold().strip(" .!").split())


def _legacy_subject(value: str) -> str:
    value = value.strip()
    for prefix in ("suka bermain ", "suka main ", "bermain ", "main ", "suka "):
        if value.casefold().startswith(prefix):
            value = value[len(prefix):]
            break
    return _normalized_phrase(value)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _fingerprint(candidate: SuggestedMemory) -> str:
    normalized = "|".join(
        " ".join(value.casefold().split()).rstrip(".")
        for value in (candidate.category, candidate.title, candidate.content)
    )
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


class MemorySuggestions:
    """Permanent review ledger. Dismissed/approved fingerprints stay tombstoned."""

    def __init__(self, path):
        self.path = Path(path)
        # Reuse the same SQLite database and validated managed_memory schema.
        StructuredMemory(self.path)
        with self.connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS memory_suggestions (
                    id INTEGER PRIMARY KEY,
                    scope TEXT NOT NULL DEFAULT 'shared' CHECK(scope='shared'),
                    source_character TEXT NOT NULL CHECK(source_character IN ('satou','capri')),
                    category TEXT NOT NULL CHECK(category IN ('project','preference')),
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    fingerprint TEXT NOT NULL UNIQUE,
                    status TEXT NOT NULL DEFAULT 'pending'
                        CHECK(status IN ('pending','approved','dismissed')),
                    created_at TEXT NOT NULL,
                    resolved_at TEXT
                )""")
            db.execute("CREATE INDEX IF NOT EXISTS memory_suggestions_pending "
                       "ON memory_suggestions(status,id)")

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
    def _valid_character(character):
        if type(character) is not str or character not in CHARACTERS:
            raise ValueError("Only managed Satou/Capri sessions support suggestions")

    @staticmethod
    def _valid_id(ident):
        if type(ident) is not int or ident <= 0:
            raise ValueError("Invalid suggestion ID")

    def enqueue(self, character: str, utterance: str) -> int | None:
        """Store at most one candidate; never change managed_memory/legacy facts."""
        self._valid_character(character)
        candidate = extract_suggestion(utterance)
        if candidate is None:
            return None
        fingerprint = _fingerprint(candidate)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM memory_suggestions WHERE fingerprint=?",
                          (fingerprint,)).fetchone():
                return None
            count = db.execute("SELECT COUNT(*) FROM memory_suggestions "
                               "WHERE status='pending'").fetchone()[0]
            if count >= MAX_PENDING:
                return None  # No implicit eviction; user reviews pending items.
            cur = db.execute(
                "INSERT INTO memory_suggestions("
                "source_character,category,title,content,fingerprint,created_at) "
                "VALUES (?,?,?,?,?,?)",
                (character, candidate.category, candidate.title,
                 candidate.content, fingerprint, _now()))
            return cur.lastrowid

    def pending(self, character: str, *, limit=MAX_PENDING) -> list[dict]:
        self._valid_character(character)
        if type(limit) is not int or not 1 <= limit <= MAX_PENDING:
            raise ValueError("Invalid review limit")
        with self.connect() as db:
            rows = db.execute(
                "SELECT id,scope,source_character,category,title,content,created_at "
                "FROM memory_suggestions WHERE status='pending' ORDER BY id LIMIT ?",
                (limit,)).fetchall()
        result = [dict(zip(
            ("id", "scope", "source_character", "category", "title", "content", "created_at"), row
        )) for row in rows]
        # Keep old D2C1 fingerprints intact while showing the ACTUAL curated
        # title that approval will use. No database backfill or silent edit.
        for item in result:
            item["title"] = _approved_title(item["title"], item["content"])
        return result

    def dismiss(self, character: str, ident: int, *, expected_content: str) -> None:
        self._resolve(character, ident, expected_content=expected_content, approve=False)

    def approve(self, character: str, ident: int, *, expected_content: str) -> None:
        self._resolve(character, ident, expected_content=expected_content, approve=True)

    def _resolve(self, character, ident, *, expected_content, approve):
        self._valid_character(character)
        self._valid_id(ident)
        if type(expected_content) is not str or not expected_content:
            raise ValueError("Missing candidate review snapshot")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT category,title,content FROM memory_suggestions "
                "WHERE id=? AND scope='shared' AND status='pending'",
                (ident,)).fetchone()
            if row is None or row[2] != expected_content:
                raise ValueError("Suggestion no longer matches the reviewed item; reload")
            category, title, content = row
            # Old D2C1 queue entries can still have the generic title 'Game'.
            curated_title = _approved_title(title, content)
            _validate_entry("shared", character, category, curated_title, content)
            if approve:
                # Different games coexist. The SAME subject or title still
                # requires manual review; never overwrite existing memory.
                duplicates = db.execute(
                    "SELECT title,content FROM managed_memory "
                    "WHERE scope='shared' AND character='' AND category=?",
                    (category,)).fetchall()
                for existing_title, existing_content in duplicates:
                    if (existing_title.casefold() == curated_title.casefold()
                            or _normalized_phrase(existing_content) == _normalized_phrase(content)
                            or (title == "Game" and existing_content.startswith("Suka bermain ")
                                and _legacy_subject(existing_content) == _legacy_subject(content))):
                        raise ValueError("A matching or conflicting Memory Library entry exists; review it manually")
                # Legacy facts cannot be changed by this feature. A conservative
                # same-key guard avoids reviving a stale Hollow Knight-like value.
                legacy_table = db.execute(
                    "SELECT 1 FROM sqlite_master "
                    "WHERE type='table' AND name='companion_facts'").fetchone()
                legacy_key = "likes" if category == "preference" else "project"
                old_values = (db.execute(
                    "SELECT value FROM companion_facts WHERE owner='user' AND key=?",
                    (legacy_key,)).fetchall() if legacy_table else [])
                subject = content.removeprefix("Suka bermain ").removeprefix(
                    "Suka ").removeprefix("Sedang mengembangkan proyek "
                ).rstrip(" .").casefold()
                for (old_value,) in old_values:
                    normalized = " ".join(old_value.casefold().split()).rstrip(" .")
                    # The legacy 'likes' field is multi-valued, not
                    # a single 'current favourite' slot.
                    if (_legacy_subject(old_value) == _legacy_subject(content)
                            or normalized == content.casefold().rstrip(" .")):
                        raise ValueError(
                            "Existing legacy fact needs manual review before approval")
                count = db.execute(
                    "SELECT COUNT(*) FROM managed_memory "
                    "WHERE scope='shared' AND character=''").fetchone()[0]
                if count >= MAX_ITEMS:
                    raise ValueError("Shared Memory Library is full")
                stamp = _now()
                db.execute(
                    "INSERT INTO managed_memory("
                    "scope,character,category,title,content,created_at,updated_at) "
                    "VALUES ('shared','',?,?,?,?,?)",
                    (category, curated_title, content, stamp, stamp))
            cursor = db.execute(
                "UPDATE memory_suggestions SET status=?,resolved_at=? "
                "WHERE id=? AND status='pending'",
                ("approved" if approve else "dismissed", _now(), ident))
            if cursor.rowcount != 1:
                raise ValueError("Suggestion already reviewed")
