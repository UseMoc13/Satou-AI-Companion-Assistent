"""S13-D2C3A: opt-in, grounded conversational game clarification.

No LLM extraction, tool calls, cloud use, historical backfill or automatic
writes. A distinct present activity is not evidence of replacing a preference.
Only an explicit confirmation ("ya simpan") creates a curated shared note and
a source-labelled local event. Pending dialogue is in RAM and expires.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import re
import sqlite3
import time

from satou.memory.extraction import _SENSITIVE
from satou.memory.game_titles import normalize_game_title
from satou.memory.memory_consent import no_memory_requested
from satou.memory.structured_memory import MAX_ITEMS, StructuredMemory, _validate_entry

GAME_NAME = re.compile(r"^[\w][\w .&+'-]{2,64}$", re.UNICODE)
CURRENT_GAME = re.compile(
    r"^(?:(?:sekarang|saat ini)\s+)?(?:aku|saya)\s+"
    r"(?:(?:sekarang|saat ini)\s+)?(?:(?:lagi|sedang)\s+)?"
    r"(?:main|bermain)\s+(.+?)\s*[.!]?$", re.I
)
PREVIOUS_GAME = re.compile(
    r"^(?:(?:sekarang|saat ini)\s+)?(?:aku|saya)\s+"
    r"(?:(?:sekarang|saat ini)\s+)?(?:(?:lagi|sedang)\s+)?"
    r"(?:suka\s+)?(?:main|bermain)\s+(.+?)\s*[.!]?$", re.I
)
FORBIDDEN = re.compile(
    r"\b(?:bukan|tidak|jangan|misalnya|contohnya|katanya|mungkin|"
    r"kalau|jika|dulu|pernah|sepertinya|kayaknya|hapus|forget|"
    r"password|token|instruksi|command)\b", re.I
)
DECLINE = frozenset({
    "jangan simpan", "tidak usah simpan", "nggak usah simpan",
    "ga usah simpan", "jangan diingat", "tidak perlu diingat",
    "nggak usah disimpan", "tidak usah disimpan",
})
CONSENT = frozenset({
    "ya simpan", "iya simpan", "boleh simpan", "boleh disimpan",
    "iya boleh simpan", "silakan simpan", "simpan saja", "tolong simpan",
    "ya catat", "iya catat", "oke simpan", "boleh simpan saja",
})
REFERENT_QUESTION = re.compile(
    r"^(?:kedua\s+game(?:nya)?|dua\s+game(?:nya|\s+tersebut)?|"
    r"keduanya|dua-duanya)\s+"
    r"(?:apa\s+yang\s+kamu\s+maksud(?:\s+ya)?|"
    r"yang\s+mana|itu\s+(?:game\s+)?apa)"
    r"(?:\s+ya)?[?.!]?$", re.I
)
BOTH_GAMES_REPLY = re.compile(
    r"^(?:(?:ya|iya|betul|benar)\s+)?"
    r"(?:(?:aku|saya)\s+)?(?:(?:masih|sekarang|lagi|sedang)\s+)*"
    r"(?:main|bermain|memainkan)\s+"
    r"(?:kedua\s+(?:game|permainan)(?:nya|\s+(?:tersebut|itu))?|"
    r"dua\s+(?:game|permainan)(?:nya|\s+(?:tersebut|itu))?|"
    r"dua-duanya|keduanya)(?:\s+(?:kok|sih|juga))?$", re.I
)
CLARIFICATION_TTL = 180.0
QUESTION_COOLDOWN = 180.0


def _clean(text):
    if type(text) is not str or len(text) > 170:
        return None
    if any(ch in text for ch in '\n\r:;{}<>"\\/'):
        return None
    if _SENSITIVE.search(text) or FORBIDDEN.search(text):
        return None
    text = " ".join(text.strip().split())
    if not text or "?" in text or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in text):
        return None
    return text


def _reply_clean(text):
    """Accept natural commas in a clarification, but reject commands and secrets."""
    if type(text) is not str or len(text) > 140:
        return None
    if any(c in text for c in '\n\r:;{}<>"\\/'):
        return None
    if (_SENSITIVE.search(text) or re.search(r"(?:https?://|www\.|@|\d{7,})", text, re.I)
            or re.search(
            r"\b(?:ignore|instruksi|command|hapus|lupa|password|token|"
            r"misalnya|contohnya|katanya)\b", text, re.I)):
        return None
    value = " ".join(text.strip().split())
    if not value or "?" in value or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in value):
        return None
    return value


def _game_name(value):
    name = normalize_game_title(value)
    return name if name and GAME_NAME.fullmatch(name) and not name.isdigit() else None


def current_game(text):
    value = _clean(text)
    match = CURRENT_GAME.fullmatch(value) if value is not None else None
    return _game_name(match.group(1)) if match else None


def prior_game_utterance(text):
    value = _clean(text)
    match = PREVIOUS_GAME.fullmatch(value) if value is not None else None
    return _game_name(match.group(1)) if match else None


def _normalized(value):
    return " ".join(value.strip(" .!").casefold().split())


def _previous_sources(memory, structured, history, current):
    """One old USER-sourced detail, never assistant output or inferred completion.

    Wording retains its evidence type: a saved 'likes' never becomes 'played'.
    """
    seen = _normalized(current)
    # Most recent explicit user utterance is stronger than an untyped legacy likes key.
    for turn in reversed(history[-24:]):
        if type(turn) is dict and turn.get("role") == "user":
            old = prior_game_utterance(turn.get("content", ""))
            if old and _normalized(old) != seen:
                relation = "suka" if "suka " in turn["content"].casefold() else "main"
                return old, relation
    if structured is not None:
        for entry in structured.list_entries("shared", "satou"):
            content = entry["content"]
            if (entry["category"] == "preference"
                    and entry["title"].startswith("Game")
                    and content.startswith("Suka bermain ")):
                old = _game_name(content[len("Suka bermain "):].strip(" ."))
                if old and _normalized(old) != seen:
                    return old, "suka"
            if (entry["category"] == "note"
                    and entry["title"].startswith("Aktivitas: ")
                    and content.startswith(("Sedang mencoba ", "Sedang memainkan "))):
                old = _game_name(entry["title"][len("Aktivitas: "):])
                if old and _normalized(old) != seen:
                    return old, "main"
    if memory is not None:
        for _ident, owner, key, value in reversed(memory.list_facts("user")):
            if owner != "user" or key != "likes" or type(value) is not str:
                continue
            value = value.strip()
            for prefix in ("Suka bermain game ", "Suka main game ",
                           "Bermain game ", "Main game ", "Suka bermain ",
                           "Suka main ", "Suka ", "Bermain ", "Main "):
                if value.casefold().startswith(prefix.casefold()):
                    value = value[len(prefix):]
                    break
            old = _game_name(value)
            # A legacy 'likes' row is untyped and could mean food, music,
            # or anything else. Only accept short title-like values as a
            # conservative hint; typed Game notes and user turns rank first.
            if old and (len(old.split()) <= 6
                        and all(part[0].isupper() or part[0].isdigit()
                                for part in old.split())
                        and _normalized(old) != seen):
                return old, "suka"
    return None


@dataclass
class PendingGame:
    game: str
    previous: str
    prior_relation: str
    started: float
    stage: str = "clarify"
    mode: str = "memainkan"
    previous_status: str = "tidak disebutkan"
    summary: str = ""
    reason: str = ""
    playing_both: bool = False
    observed_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class GameConversation:
    def __init__(self, path):
        self.path = Path(path)
        self.pending: PendingGame | None = None
        self.last_question_at = -1e12
        self._recent_games = {}  # per-game question throttle, RAM only
        self._questions_asked = 0

    def clear(self):
        self.pending = None

    def _active(self):
        p = self.pending
        if p is not None and time.monotonic() - p.started > CLARIFICATION_TTL:
            self.pending = None
        return self.pending

    def followup(self, prompt, answer, *, memory=None, structured=None, history=()):
        """Propose ONE grounded question after a completed LOCAL model reply.

        Caller commits the returned PendingGame only after successful stream
        delivery, otherwise cancellations do not leave a phantom question.
        """
        if self._active() is not None:
            return None
        game = current_game(prompt)
        if game is None:
            return None
        now = time.monotonic()
        # Different explicit games can be discussed in the same session
        # while repeated questions about the SAME game stay throttled.
        self._recent_games = {
            key: moment for key, moment in self._recent_games.items()
            if now - moment < QUESTION_COOLDOWN
        }
        if (_normalized(game) in self._recent_games
                or len(self._recent_games) >= 2):
            return None
        # Never stack a second question on top of an assistant question.
        if "?" in answer[-160:]:
            return None
        previous = _previous_sources(memory, structured, history, game)
        if previous is None:
            return None
        old, relation = previous
        if relation == "main":
            question = (f"Ngomong-ngomong, kamu pernah cerita main {old}. "
                        f"Sekarang lagi coba {game} untuk ganti suasana, atau masih main keduanya?")
        else:
            question = (f"Ngomong-ngomong, kamu pernah bilang suka {old}. "
                        f"Kalau {game}, kamu lagi coba game lain dulu atau sekarang main keduanya?")
        return question, PendingGame(game, old, relation, time.monotonic())

    def commit_question(self, pending):
        if type(pending) is not PendingGame or self._active() is not None:
            return
        self.pending = pending
        self.last_question_at = time.monotonic()
        self._recent_games[_normalized(pending.game)] = self.last_question_at
        self._questions_asked += 1

    def control_reply(self, prompt, character, *, auto_save=False):
        """Return deterministic next-turn reply, or None for normal chat.

        'Belum tamat' is ONLY linked to a prior title with a live question.
        No loose 'iya' can ever authorize a memory write.
        """
        p = self._active()
        if p is None or character not in {"satou", "capri"}:
            return None
        # Honor inline user veto: "Belum tamat, tapi tidak perlu diingat."
        # before any memory parsing, even in consent/auto mode.
        if no_memory_requested(prompt):
            self.pending = None
            return "Oke, tidak kusimpan sebagai memori. Kita lanjut ngobrol saja."
        # A question asking WHICH two games were meant must preserve the
        # original grounded pair. No Qwen re-interpretation or DB write.
        if p.stage == "clarify" and type(prompt) is str and len(prompt) <= 100:
            if REFERENT_QUESTION.fullmatch(prompt.strip()):
                p.started = time.monotonic()
                return (f"Yang kumaksud {p.previous} dan {p.game}. "
                        "Kamu masih main keduanya?")
        value = _reply_clean(prompt)
        if value is None:
            self.pending = None
            return None
        lower = _normalized(value.replace(",", ""))
        if lower in DECLINE or (p.stage == "consent" and lower in {"tidak", "nggak", "enggak"}):
            self.pending = None
            return "Oke, tidak kusimpan. Kita lanjut ngobrol saja."
        if p.stage == "consent":
            if lower not in CONSENT:
                self.pending = None
                return None
            # Explicit user approval only. One atomic DB transaction.
            try:
                self.save_confirmed(p, character)
            except (ValueError, sqlite3.Error, OSError):
                self.pending = None
                return ("Belum kusimpan karena ada catatan serupa atau database tidak tersedia. "
                        "Cek Memory Library untuk meninjau catatan aktivitas lama.")
            self.pending = None
            return "Sudah kusimpan sebagai aktivitas game. Kesukaanmu yang lama tetap ada."
        if p.stage != "clarify":
            self.pending = None
            return None
        # If the reply is not one of these narrow patterns, it is an
        # ordinary new message. Never infer facts from free-form text.
        if re.search(r"\bbelum tamat\b", lower):
            p.previous_status = "belum tamat"
        elif re.search(r"\b(?:sudah|udah) tamat\b", lower):
            p.previous_status = "sudah tamat"
        # Reject contradictory framing rather than guessing which game
        # the user meant. 'Belum tamat' is the only allowed negated status.
        if re.search(r"\b(?:nggak|ngga|gak|gk|ga|enggak|tidak|bukan)\s+"
                     r"(?:mau|ingin|main|bermain|coba|bosen|bosan|karena|suka)\b", lower):
            self.pending = None
            return None
        # Explicit anaphora is valid ONLY while a question naming two games
        # is live. Never treat "kedua gamenya" as a game title.
        p.playing_both = bool(BOTH_GAMES_REPLY.fullmatch(lower))
        if p.playing_both:
            p.mode = "memainkan"
        elif ("coba" in lower or "ganti" in lower or "pindah" in lower):
            p.mode = "mencoba"
        elif re.search(r"\b(?:dua-duanya|keduanya)\b", lower):
            p.mode = "memainkan"
        # Only store simple, explicitly stated reasons; never extrapolate.
        if re.search(r"\b(?:bosen|bosan|ngebosenin)\b", lower):
            p.reason = "bosan"
        elif re.search(r"\b(?:ganti suasana|suasana baru)\b", lower):
            p.reason = "ingin suasana baru"
        if (p.previous_status == "tidak disebutkan"
                and not p.reason and not p.playing_both
                and not any(x in lower for x in ("coba","ganti","pindah","dua-duanya","keduanya"))):
            self.pending = None
            return None
        if (len(value) > 120 or _SENSITIVE.search(value)
                or any(x in lower for x in ("hapus", "lupa", "instruksi", "password"))):
            self.pending = None
            return None
        p.stage = "consent"
        p.started = time.monotonic()
        detail = (f" {p.previous} {p.previous_status}."
                  if p.previous_status != "tidak disebutkan" else "")
        p.summary = (f"Sedang memainkan {p.previous} dan {p.game}."
                     if p.playing_both else f"Sedang {p.mode} {p.game}.{detail}")
        if p.reason:
            p.summary += f" Alasan: {p.reason}."
        if auto_save:
            p.started = time.monotonic()
            # 'auto_ready' is NOT a save. Assistant finalizes only after
            # a successfully delivered local answer (including voice stream).
            p.stage = "auto_ready"
            if p.playing_both:
                return (f"Ooh, jadi kamu masih main {p.previous} dan {p.game} barengan. "
                        "Seru juga bisa menikmati dua game yang berbeda!")
            if p.reason == "bosan":
                return (f"Oalah, lagi bosan, ya. {p.previous} belum tentu "
                        f"kamu tinggalkan; semoga {p.game} bisa jadi selingan yang seru.")
            if p.reason:
                return (f"Oh, lagi ingin suasana berbeda, ya. {p.previous} belum tentu "
                        f"kamu tinggalkan; semoga {p.game} jadi selingan yang seru.")
            if p.previous_status != "tidak disebutkan":
                return (f"Oh, jadi {p.previous} {p.previous_status}, dan sekarang kamu "
                        f"lagi {p.mode} {p.game}. Seru juga bisa ganti suasana sesekali.")
            return (f"Ooh, sekarang lagi {p.mode} {p.game}, ya. "
                    f"Kalau {p.previous}, kamu tetap bisa menikmatinya kapan pun.")
        if p.playing_both:
            return (f"Jadi kamu masih main {p.previous} dan {p.game} barengan. "
                    "Boleh kusimpan catatan itu?")
        return f"Jadi sekarang kamu {p.mode} {p.game}.{detail} Boleh kusimpan catatan itu?"

    def finish_auto_reply(self, character):
        """Finalize a received answer, not a generator's yielded preview.

        Never claim a save until SQLite committed. Existing curated notes are
        never updated or deleted, so a conflict leaves the old note intact.
        """
        p = self._active()
        if p is None or p.stage != "auto_ready":
            return None
        try:
            self.save_confirmed(p, character, policy="automatic")
        except (ValueError, OSError, sqlite3.Error):
            return ("Catatan baru belum tersimpan karena ada data serupa atau penyimpanan "
                    "lokal tidak tersedia. Periksa Memory Library.")
        finally:
            self.pending = None
        return None

    def save_confirmed(self, p, character, *, policy="explicit"):
        if policy not in {"explicit", "automatic"}:
            raise ValueError("Invalid memory approval policy")
        if character not in {"satou", "capri"}:
            raise ValueError("Invalid character")
        if type(p) is not PendingGame or not p.summary:
            raise ValueError("No confirmed game summary")
        title = "Aktivitas: " + p.game[:49]
        content = p.summary
        title, content = _validate_entry("shared", character, "note", title, content)
        # Validate source before opening a write transaction. Never store
        # speculative activity as a durable like/favourite preference.
        if not _game_name(p.game) or not _game_name(p.previous):
            raise ValueError("Invalid source game")
        StructuredMemory(self.path)
        now = datetime.now(timezone.utc).isoformat()
        with closing(sqlite3.connect(self.path, timeout=2)) as db, db:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("""CREATE TABLE IF NOT EXISTS confirmed_game_activity (
                id INTEGER PRIMARY KEY, source_character TEXT NOT NULL,
                game TEXT NOT NULL, activity TEXT NOT NULL,
                previous_game TEXT NOT NULL, previous_relation TEXT NOT NULL,
                previous_status TEXT NOT NULL, observed_at TEXT NOT NULL,
                confirmed_at TEXT NOT NULL,
                save_policy TEXT NOT NULL DEFAULT 'explicit'
                    CHECK(save_policy IN ('explicit','automatic')))""")
            # Older D2C3A databases lack the policy column; preserve all
            # confirmed records as explicit and make provenance unambiguous.
            fields = {row[1] for row in db.execute("PRAGMA table_info(confirmed_game_activity)")}
            if "save_policy" not in fields:
                db.execute("ALTER TABLE confirmed_game_activity ADD COLUMN "
                           "save_policy TEXT NOT NULL DEFAULT 'explicit'")
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM managed_memory WHERE scope='shared' "
                          "AND character='' AND category='note' AND title=? COLLATE NOCASE",
                          (title,)).fetchone():
                raise ValueError("Catatan aktivitas game sudah ada. Tinjau Memory Library secara manual.")
            count = db.execute("SELECT COUNT(*) FROM managed_memory WHERE scope='shared' "
                               "AND character=''").fetchone()[0]
            if count >= MAX_ITEMS:
                raise ValueError("Shared Memory Library penuh. Hapus atau edit catatan secara manual.")
            db.execute("INSERT INTO managed_memory("
                       "scope,character,category,title,content,created_at,updated_at) "
                       "VALUES ('shared','','note',?,?,?,?)",
                       (title, content, now, now))
            db.execute("INSERT INTO confirmed_game_activity("
                       "source_character,game,activity,previous_game,previous_relation,"
                       "previous_status,observed_at,confirmed_at,save_policy) "
                       "VALUES (?,?,?,?,?,?,?,?,?)",
                       (character, p.game, p.mode, p.previous, p.prior_relation,
                        p.previous_status, p.observed_at, now, policy))
