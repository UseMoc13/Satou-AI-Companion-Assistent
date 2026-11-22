"""S13-D2D3B: opt-in, *optional* natural contextual initiative.

The policy chooses ONLY when to offer an LLM a non-binding, evidence-scoped
hint. It never generates a fixed user-facing question, labels interests as
likes, or saves personal text. Works from prior aggregated topic counts and
current local user text; optional tentative perceptions are visibly marked.
"""
from __future__ import annotations

from contextlib import closing, contextmanager
from datetime import date
from pathlib import Path
import re
import sqlite3

from satou.memory.topic_engagement import (
    TOPICS, TOPIC_LABELS, classify_user_topic, is_safe_activity_utterance,
)
from satou.memory.perception_signals import EVIDENCE, LABELS, SUPPORTED_KEYS

MODES = {
    "off": (0, 0),
    "gentle": (1, 8),    # at most one hint/day; 8 other completed turns
    "balanced": (2, 5),  # at most two hints/day; 5 other completed turns
}
_BLOCK = re.compile(
    r"\b(?:mungkin|sepertinya|kayaknya|katanya|misalnya|contohnya|"
    r"jika|kalau|seandainya|dulu|pernah|sebelumnya|"
    r"bukan|tidak|nggak|gak|enggak|jangan|belum|"
    r"selesai|berhenti|batal|bosan|jenuh|capek|lelah|pusing|"
    r"tolong|bantu|jelaskan|terangkan|buatkan|carikan|"
    r"hapus|forget|delete|simpan|ingat)\b", re.I,
)
_FIRST_PERSON = re.compile(r"\b(?:aku|saya|gue|gw)\b", re.I)
_CURRENT = re.compile(
    r"\b(?:lagi|sedang|sekarang|masih|mengerjakan|ngerjain|"
    r"memperbaiki|mengembangkan|membuat|belajar|kuliah|kerja|"
    r"magang|main|bermain|memainkan|suka|sibuk)\b", re.I,
)
# A rejected perception may not become an implicit prompt to question
# the user about that same uncertain state.
_TOPIC_PERCEPTIONS = {
    "projects": ("busy_with_project", "project_in_progress"),
    "studies": ("academic_project", "coursework_in_progress"),
    "work": ("busy_recently",),
    "coding": (),
    "games": (),
}


def is_eligible_local_utterance(prompt):
    """Skip questions, tasks, negations, quotes, sensitive text and opt-outs."""
    return (is_safe_activity_utterance(prompt) and len(prompt) <= 280
            and "?" not in prompt and not _BLOCK.search(prompt)
            and not any(mark in prompt for mark in ('"', "'", "\n", "\r", ";"))
            and _FIRST_PERSON.search(prompt) is not None
            and _CURRENT.search(prompt) is not None)


def neutral_opportunity(prompt, prior_topics, perceptions=(), *, categories=None):
    """Return a bounded (topic, guidance) or None. Never return raw evidence.

    prior_topics MUST be a summary of completed *earlier* turns. Nothing
    inferred from frequency alone may be presented as a confirmed fact.
    """
    if not is_eligible_local_utterance(prompt):
        return None
    if type(prior_topics) not in (tuple, list) or len(prior_topics) > 5:
        return None
    if type(perceptions) not in (tuple, list) or len(perceptions) > 5:
        return None
    current = classify_user_topic(prompt, categories or ",".join(TOPICS))
    if not current:
        return None
    by_topic = {}
    for stat in prior_topics:
        if (type(stat) is dict and stat.get("topic") in TOPICS
                and type(stat.get("mentions")) is int
                and type(stat.get("days")) is int
                and type(stat.get("recurring")) is bool
                and stat["mentions"] >= 3 and stat["days"] >= 2
                and stat["recurring"]):
            by_topic[stat["topic"]] = stat
    if not by_topic:
        return None
    known = {}
    dismissed = set()
    for entry in perceptions:
        if (type(entry) is not dict
                or type(entry.get("id")) is not str
                or entry["id"] not in SUPPORTED_KEYS
                or entry.get("evidence_code") != EVIDENCE[entry["id"]]
                or entry.get("confirmed_fact") is not False):
            continue
        if entry.get("status") == "dismissed":
            dismissed.add(entry["id"])
        elif entry.get("status") == "tentative":
            known[entry["id"]] = entry
    eligible = [
        topic for topic in current if (topic in by_topic
            and not any(key in dismissed for key in _TOPIC_PERCEPTIONS[topic]))
    ]
    if not eligible:
        return None
    # Highest prior frequency wins; never introduce a topic absent today.
    topic = max(eligible, key=lambda code: (by_topic[code]["mentions"],
                                          -TOPICS.index(code)))
    label = TOPIC_LABELS[topic]
    hint = (
        "\nINISIATIF KONTEKSTUAL OPSIONAL (disetujui pengguna): "
        f"Kategori netral '{label}' sering DIBAHAS pada beberapa hari "
        "sebelumnya. Itu HANYA frekuensi pembahasan, BUKAN bukti pengguna "
        "menyukai topiknya, sedang sibuk, atau menyebut proyek yang sama. "
        "Utamakan pesan pengguna SAAT INI. Boleh menjawab biasa TANPA "
        "pertanyaan. Jika terasa relevan dan tidak mengganggu, boleh "
        "menambahkan MAKSIMAL SATU pertanyaan singkat yang natural, "
        "misalnya secara santai menanyakan minat pengguna pada topik "
        "yang sering dibahas TANPA menganggap sudah pasti disukai. "
        "Jangan bertanya hanya demi membuktikan dugaan; jangan mengaku "
        "menyimpan fakta, jangan menebak nama proyek atau mengutip data "
        "personal. Jangan pakai template 'Ngomong-ngomong'."
    )
    for key in _TOPIC_PERCEPTIONS[topic]:
        item = known.get(key)
        if item is None:
            continue
        # Only a code with an exact evidence match is trusted. Do NOT
        # copy any model-generated description or original user quote.
        hint += (
            "\nKesan latar SEMENTARA, tidak terkonfirmasi: "
            + LABELS[key][1] + ". Jangan nyatakan sebagai kenyataan; "
            "boleh abaikan sepenuhnya, khususnya jika bertentangan "
            "dengan pesan pengguna saat ini. Kalau sesuai konteks, "
            "cukup sesuaikan nada respons secara ringan, tidak perlu "
            "mengungkit kesan atau meminta konfirmasi berulang."
        )
        break
    return topic, hint


class InitiativeCadence:
    """Local persistent quota for *hints offered*, not the LLM's actual questions.

    Only an aggregate day, count, turn number and allowlisted category are
    retained. A failed or cancelled response must never advance this state.
    """

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS initiative_quota (
                key TEXT PRIMARY KEY CHECK (key='shared'),
                day TEXT NOT NULL,
                turns INTEGER NOT NULL CHECK (turns >= 0),
                hints_today INTEGER NOT NULL CHECK (hints_today BETWEEN 0 AND 2),
                last_hint_turn INTEGER NOT NULL CHECK (last_hint_turn >= 0),
                last_topic TEXT NOT NULL
            ) WITHOUT ROWID""")

    @contextmanager
    def _connect(self):
        with closing(sqlite3.connect(self.path, timeout=2)) as db, db:
            db.execute("PRAGMA secure_delete=ON")
            yield db

    def snapshot(self, mode, *, today=None):
        if type(mode) is not str or mode not in MODES:
            raise ValueError("Unsupported initiative mode")
        today = date.today() if today is None else today
        if type(today) is not date:
            raise ValueError("Invalid date")
        with self._connect() as db:
            row = db.execute(
                "SELECT day,turns,hints_today,last_hint_turn,last_topic "
                "FROM initiative_quota WHERE key='shared'").fetchone()
        previous_day, turns, hints, last_turn, last_topic = (
            row if row is not None else ("", 0, 0, 0, ""))
        if previous_day != today.isoformat():
            hints = 0
        cap, min_gap = MODES[mode]
        return {
            "mode": mode,
            "turns": turns,
            "hints_today": hints,
            "hints_limit": cap,
            "last_topic": last_topic if last_topic in TOPICS else "",
            "eligible": bool(
                cap and hints < cap and (not last_turn
                                         or turns - last_turn >= min_gap)
            ),
        }

    def completed(self, *, hint_topic=None, today=None):
        if hint_topic is not None and (
                type(hint_topic) is not str or hint_topic not in TOPICS):
            raise ValueError("Unknown initiative topic")
        today = date.today() if today is None else today
        if type(today) is not date:
            raise ValueError("Invalid date")
        day = today.isoformat()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT day,turns,hints_today,last_hint_turn,last_topic "
                "FROM initiative_quota WHERE key='shared'").fetchone()
            if row is None:
                turns, hints, last_turn, last_topic, last_day = 0, 0, 0, "", ""
            else:
                last_day, turns, hints, last_turn, last_topic = row
            if last_day != day:
                hints = 0
            turns += 1
            if hint_topic:
                hints = min(2, hints + 1)
                last_turn, last_topic = turns, hint_topic
            db.execute(
                "INSERT INTO initiative_quota "
                "(key,day,turns,hints_today,last_hint_turn,last_topic) "
                "VALUES('shared',?,?,?,?,?) "
                "ON CONFLICT(key) DO UPDATE SET "
                "day=excluded.day,turns=excluded.turns,"
                "hints_today=excluded.hints_today,"
                "last_hint_turn=excluded.last_hint_turn,"
                "last_topic=excluded.last_topic",
                (day, turns, hints, last_turn, last_topic),
            )

    def clear(self):
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM initiative_quota")
