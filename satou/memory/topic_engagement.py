"""S13-D2D1: local, opt-in topic engagement counts, NOT personal facts.

Only user-authored completed LOCAL chat turns may be observed. The tracker
stores aggregate topic/day/count, never excerpts, embeddings, speaker identity,
a claim about liking or being busy, or raw text. A topic is a neutral signal.
No network, LLM classifier, proactive questions or character-persona changes.
"""
from __future__ import annotations

from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
import re
import sqlite3

from satou.memory.extraction import _SENSITIVE
from satou.memory.memory_consent import no_memory_requested

TOPICS = ("projects", "studies", "work", "coding", "games")
TOPIC_LABELS = {
    "projects": "Proyek",
    "studies": "Perkuliahan",
    "work": "Pekerjaan",
    "coding": "Pemrograman",
    "games": "Game & hiburan",
}
MAX_DAILY_MENTIONS = 20
MAX_INPUT_CHARS = 700
RETENTION_OPTIONS = frozenset((1, 3, 7))
_DEFAULT_CATEGORIES = ",".join(TOPICS)

_PATTERNS = {
    "projects": re.compile(
        r"\b(?:(?:projek|proyek)(?:ku|mu|nya)?|projects?|aplikasi|repository|repo|"
        r"fitur|roadmap)\b", re.I),
    "studies": re.compile(
        r"\b(?:kuliah|perkuliahan|kampus|universitas|semester|dosen|skripsi|"
        r"mata\s+kuliah|tugas\s+(?:kuliah|kampus)|kelas)\b", re.I),
    "work": re.compile(
        r"\b(?:kerja|bekerja|pekerjaan|kantor|magang|internship|"
        r"klien|client)\b", re.I),
    "coding": re.compile(
        r"\b(?:python|javascript|typescript|java|laravel|database|sql|"
        r"postgresql|pemrograman|kode|coding|bug|error|debug|"
        r"github|git|frontend|backend)\b", re.I),
    "games": re.compile(
        r"\b(?:game|gim|gaming|bermain|main|hollow\s+knight|arknights|"
        r"celeste|stardew\s+valley)\b", re.I),
}
# No monitoring of sensitive/personal discussions, even if other keywords
# appear in the same sentence. Conservative false negatives are preferred.
_PRIVATE = re.compile(
    r"(?:"
    r"https?://|www\.|@|\d{7,}|"
    r"\b(?:jangan\s+(?:di\s*)?(?:pantau|lacak|hitung)|"
    r"email|e-mail|telepon|nomor\s+hp|handphone|whatsapp|"
    r"keluarga|pasangan|pacar|hubungan\s+pribadi|"
    r"rumah\s+sakit|kesehatan|mental|depresi|stres|stress|"
    r"keuangan\s+pribadi|gaji|rekening|utang|pinjaman|"
    r"lokasi\s+rumah|alamat|pribadi|privat|rahasia|password|kata\s+sandi|token|"
    r"agama|politik|ras|etnis)\b"
    r")", re.I,
)


def parse_categories(value):
    """Only exact, nonduplicated allowlisted codes; invalid config means OFF."""
    if type(value) is not str or len(value) > 100:
        return frozenset()
    parts = [p.strip() for p in value.split(",")]
    if not parts or any(p not in TOPICS for p in parts) or len(set(parts)) != len(parts):
        return frozenset()
    return frozenset(parts)


def is_safe_activity_utterance(text):
    """Shared conservative filter for D2D1/D2D2A; no raw-text persistence."""
    return (type(text) is str and 0 < len(text) <= MAX_INPUT_CHARS
            and bool(text.strip()) and not no_memory_requested(text)
            and not _SENSITIVE.search(text) and not _PRIVATE.search(text)
            and not any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF
                        for c in text))


def classify_user_topic(text, categories=_DEFAULT_CATEGORIES):
    """Return at most five neutral topic codes, never an inferred preference."""
    allowed = parse_categories(categories)
    if not allowed or not is_safe_activity_utterance(text):
        return ()
    return tuple(topic for topic in TOPICS if topic in allowed and _PATTERNS[topic].search(text))


class TopicEngagement:
    """Shared Satou/Capri lightweight counts in an independent local SQLite DB."""

    def __init__(self, path, *, categories=_DEFAULT_CATEGORIES, retention_days=7):
        if type(retention_days) is not int or retention_days not in RETENTION_OPTIONS:
            raise ValueError("Invalid topic retention")
        self.allowed = parse_categories(categories)
        if not self.allowed:
            raise ValueError("No eligible tracking categories")
        self.retention_days = retention_days
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS topic_daily (
                day TEXT NOT NULL,
                topic TEXT NOT NULL,
                mentions INTEGER NOT NULL CHECK(mentions BETWEEN 1 AND 20),
                PRIMARY KEY (day, topic)
            ) WITHOUT ROWID""")

    def _connect(self):
        # SQLite with-closing behavior is explicit; Windows can remove temp DBs.
        from contextlib import contextmanager

        @contextmanager
        def session():
            with closing(sqlite3.connect(self.path, timeout=2)) as db, db:
                db.execute("PRAGMA secure_delete=ON")
                yield db
        return session()

    def _prune(self, db, today):
        cutoff = (today - timedelta(days=self.retention_days - 1)).isoformat()
        db.execute("DELETE FROM topic_daily WHERE day < ? OR day > ?",
                   (cutoff, today.isoformat()))

    def observe(self, text, *, today=None):
        topics = classify_user_topic(text, ",".join(t for t in TOPICS if t in self.allowed))
        if not topics:
            return ()
        today = today or date.today()
        if type(today) is not date:
            raise ValueError("Invalid date")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._prune(db, today)
            for topic in topics:
                db.execute(
                    "INSERT INTO topic_daily(day,topic,mentions) VALUES (?,?,1) "
                    "ON CONFLICT(day,topic) DO UPDATE SET "
                    "mentions=MIN(?,topic_daily.mentions+1)",
                    (today.isoformat(), topic, MAX_DAILY_MENTIONS))
        return topics

    def summary(self, *, today=None):
        today = today or date.today()
        if type(today) is not date:
            raise ValueError("Invalid date")
        cutoff = (today - timedelta(days=self.retention_days - 1)).isoformat()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._prune(db, today)
            rows = db.execute(
                "SELECT topic,SUM(mentions),COUNT(*) FROM topic_daily "
                "WHERE day BETWEEN ? AND ? GROUP BY topic",
                (cutoff, today.isoformat())).fetchall()
        by_topic = {topic: (mentions, days) for topic, mentions, days in rows}
        return [
            {"topic": topic, "label": TOPIC_LABELS[topic],
             "mentions": int(by_topic.get(topic, (0, 0))[0]),
             "days": int(by_topic.get(topic, (0, 0))[1]),
             "recurring": bool(
                 by_topic.get(topic, (0, 0))[0] >= 3
                 and by_topic.get(topic, (0, 0))[1] >= 2),
             "kind": "topic_frequency_only"}
            for topic in TOPICS if topic in self.allowed
        ]

    def clear(self):
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM topic_daily")
