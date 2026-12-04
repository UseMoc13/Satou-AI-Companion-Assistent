"""H38-A: opt-in, LOCAL-only proactive knowledge and conversation inbox.

This is an event/cadence FOUNDATION, not a background worker or a chat
sender. It NEVER searches the web, calls a model, captures conversation
text, opens notifications, or executes PC tools. A desktop adapter may
later call peek() when idle and mark_delivered() after UI acknowledgement.

A claim's quoted source appearing to support it is NOT real-world truth
verification. This module never emits a "verified fact" verdict.
"""
from __future__ import annotations

from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, date
from pathlib import Path
import hashlib
import re
import sqlite3
import time

from satou.memory.evidence_review import _evidence_key
from satou.memory.claims import ClaimStore
from satou.memory.knowledge import KnowledgeStore
from satou.memory.review_quality import ReviewQualityStore
from satou.memory.natural_initiative import recurring_ready_topics
from satou.memory.topic_engagement import TOPICS
from satou.research.queue import _PRIVATE

MODES = ("off", "requested", "gentle", "balanced")
KINDS = ("requested", "discovery", "social")
STATES = ("waiting", "ready", "delivered", "dismissed")
EVIDENCE = ("source_supported", "source_disputed", "source_conflict", "not_checked")
MIN_IDLE_SECONDS = 60
QUIET_START = 22
QUIET_END = 8
# Conservative global caps, in addition to existing *reply-time* initiative.
MAX_TOTAL_24H = 2
MAX_UNSOLICITED_24H = 1
_DEFERRED = re.compile(
    r"\b(?:nanti.{0,65}(?:kabari|kabarin|beritahu|update)|"
    r"(?:kabari|kabarin|beritahu).{0,65}(?:nanti|kalau sudah|setelah selesai))\b",
    re.I,
)
_NO_FOLLOWUP = re.compile(
    r"\b(?:jangan|tidak|nggak|enggak|bukan|misalnya|contohnya|"
    r"seandainya|contoh|katanya|hypothetically)\b", re.I,
)


def explicit_followup_requested(text: str) -> bool:
    """Strict, unquoted user request; does not infer or authorize a claim."""
    return bool(
        type(text) is str and 6 <= len(text) <= 220
        and not any(ch in text for ch in ('"', "'", "\n", "\r", "\x00"))
        and not _NO_FOLLOWUP.search(text)
        and _DEFERRED.search(text)
    )


@dataclass(frozen=True)
class FollowupOffer:
    id: int
    kind: str
    claim_id: int | None
    topic: str
    evidence: str
    evidence_version: str


def _stamp(value=None) -> int:
    if value is None:
        return int(time.time())
    if type(value) is not int or value < 0:
        raise ValueError("Invalid local time")
    return value


def _claim_evidence_signal(knowledge: KnowledgeStore, claim_id: int, now: int):
    """Read existing, current, source-linked review rows without modifying them.

    A model 'entails' judgement is described only as source_supported.
    Stale fingerprints, stale sources, invalid URLs and quality warnings
    do not count toward readiness. Discordant verdicts remain uncertain.
    """
    if type(claim_id) is not int or claim_id < 1:
        raise ValueError("Claim ID must be a positive integer")
    # A lookup must not create new evidence/review tables or call an LLM.
    sql = (
        "SELECT r.id,r.verdict,r.reason_code,r.evidence_fingerprint,"
        "c.claim_text,c.status,k.title,k.excerpt,e.quote,k.fresh_until,"
        "COALESCE((SELECT s.url FROM knowledge_sources s "
        "WHERE s.knowledge_id=k.id ORDER BY s.id LIMIT 1),'') "
        "FROM knowledge_evidence_reviews r "
        "JOIN knowledge_claims c ON c.id=r.claim_id "
        "JOIN knowledge_claim_evidence e ON e.id=r.claim_evidence_id "
        "JOIN knowledge_items k ON k.id=e.knowledge_id "
        "WHERE r.claim_id=? ORDER BY r.id DESC LIMIT 25"
    )
    with knowledge._connect() as db:
        table = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' "
            "AND name='knowledge_evidence_reviews'"
        ).fetchone()
        if table is None:
            return None
        entries = db.execute(sql, (claim_id,)).fetchall()
    valid = []
    for rid, verdict, reason, fingerprint, claim, status, title, excerpt, quote, fresh, url in entries:
        if status != "candidate" or fresh <= now or not str(url).startswith("https://"):
            continue
        if _evidence_key(claim, title, excerpt, quote) != fingerprint:
            continue
        quality = ReviewQualityStore.classify(
            (rid, claim_id, verdict, reason, fingerprint, claim, title, excerpt, quote)
        )
        if quality != "no_obvious_issue":
            continue
        if verdict in ("entails", "contradicts"):
            valid.append((rid, str(fingerprint), str(verdict)))
    if not valid:
        return None
    supportive = any(row[2] == "entails" for row in valid)
    contrary = any(row[2] == "contradicts" for row in valid)
    evidence = ("source_conflict" if supportive and contrary else
                "source_supported" if supportive else "source_disputed")
    version = hashlib.sha256("|".join(
        f"{rid}:{fingerprint}:{verdict}" for rid, fingerprint, verdict in sorted(valid)
    ).encode("utf-8")).hexdigest()[:20]
    return evidence, version


class ProactiveKnowledgeInbox:
    """Persistent event queue with one-shot delivery, quotas, quiet hours.

    Rows contain only claim IDs and allowlisted topic codes (no raw chat,
    search query, source excerpts, account tokens, or user profile).
    """

    def __init__(self, data_dir: Path, knowledge: KnowledgeStore):
        if not isinstance(knowledge, KnowledgeStore):
            raise ValueError("Expected an existing KnowledgeStore")
        self.knowledge = knowledge
        ClaimStore(knowledge)  # Existing additive schema only, no source/model calls.
        self.path = Path(data_dir) / "proactive_followups.db"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS proactive_events ("
                "id INTEGER PRIMARY KEY, event_key TEXT NOT NULL UNIQUE,"
                "kind TEXT NOT NULL CHECK(kind IN ('requested','discovery','social')),"
                "claim_id INTEGER, topic TEXT NOT NULL DEFAULT '',"
                "status TEXT NOT NULL CHECK(status IN "
                "('waiting','ready','delivered','dismissed')),"
                "evidence_code TEXT NOT NULL DEFAULT 'not_checked',"
                "evidence_version TEXT NOT NULL DEFAULT '',"
                "created_at INTEGER NOT NULL,ready_at INTEGER NOT NULL DEFAULT 0,"
                "next_eligible_at INTEGER NOT NULL DEFAULT 0,"
                "delivered_at INTEGER NOT NULL DEFAULT 0,"
                "CHECK ((kind='social' AND claim_id IS NULL AND topic<>'') OR "
                "(kind<>'social' AND claim_id IS NOT NULL AND topic='')))"
            )

    @contextmanager
    def _connect(self):
        with closing(sqlite3.connect(self.path, timeout=3)) as db, db:
            db.execute("PRAGMA secure_delete=ON")
            yield db

    def _exists_claim(self, claim_id: int) -> bool:
        if type(claim_id) is not int or claim_id < 1:
            raise ValueError("Invalid claim ID")
        with self.knowledge._connect() as db:
            row = db.execute(
                "SELECT status,claim_text FROM knowledge_claims WHERE id=?", (claim_id,)
            ).fetchone()
        return (row is not None and row[0] == "candidate"
                and not _PRIVATE.search(str(row[1])))

    def watch(self, claim_id: int, *, requested=True, now=None) -> tuple[int, bool]:
        """Called only after explicit user follow-up request / user opt-in.

        For discovery, caller must additionally obtain user's opt-in mode.
        Existing event_key prevents repeatedly offering the same claim.
        """
        if type(requested) is not bool or not self._exists_claim(claim_id):
            raise ValueError("Claim unavailable or not a candidate")
        ts = _stamp(now)
        kind = "requested" if requested else "discovery"
        key = f"{kind}:{claim_id}"
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            cursor = db.execute(
                "INSERT OR IGNORE INTO proactive_events "
                "(event_key,kind,claim_id,topic,status,created_at) "
                "VALUES(?,?,?,'','waiting',?)",
                (key, kind, claim_id, ts),
            )
            row = db.execute(
                "SELECT id FROM proactive_events WHERE event_key=?", (key,)
            ).fetchone()
        return int(row[0]), bool(cursor.rowcount)

    def request_from_dialogue(self, claim_id: int, text: str, *, now=None):
        """A current claim ID must come from a trusted research context.

        Never scan old chat history or guess what "itu" refers to. A GUI
        or explicit CLI may call this only after the user actually asks.
        """
        if not explicit_followup_requested(text):
            return None
        return self.watch(claim_id, requested=True, now=now)

    def queue_social_if_recurring(self, prior_topics, *, today=None, now=None):
        """One candidate per recurring category per ISO week, no raw text."""
        day = date.today() if today is None else today
        if type(day) is not date:
            raise ValueError("Expected local date")
        eligible = recurring_ready_topics(prior_topics, ())
        if not eligible:
            return None
        # Rotate across allowlisted recurring categories, avoiding a
        # permanently favoured topic and without introducing a random prompt.
        week = f"{day.isocalendar().year}-W{day.isocalendar().week:02d}"
        selected = eligible[day.toordinal() % len(eligible)]
        if selected not in TOPICS:
            return None
        key = f"social:{selected}:{week}"
        ts = _stamp(now)
        with self._connect() as db:
            cursor = db.execute(
                "INSERT OR IGNORE INTO proactive_events "
                "(event_key,kind,claim_id,topic,status,created_at,ready_at) "
                "VALUES(?,'social',NULL,?,'ready',?,?)",
                (key, selected, ts, ts),
            )
            row = db.execute("SELECT id FROM proactive_events WHERE event_key=?",
                             (key,)).fetchone()
        return int(row[0]), bool(cursor.rowcount)

    def refresh_local_reviews(self, *, now=None, limit=5) -> dict:
        """Local-only bounded refresh; never performs a web/LLM call.

        Caller may run after an already-approved Evidence Review completes
        or while the application is idle and configured for local review.
        """
        if type(limit) is not int or not 1 <= limit <= 10:
            raise ValueError("Review refresh limit must be 1..10")
        ts = _stamp(now)
        with self._connect() as db:
            claim_ids = db.execute(
                "SELECT id,claim_id FROM proactive_events "
                "WHERE status='waiting' AND kind!='social' "
                "ORDER BY CASE kind WHEN 'requested' THEN 0 ELSE 1 END,id "
                "LIMIT ?", (limit,),
            ).fetchall()
        ready = 0
        for event_id, claim_id in claim_ids:
            signal = _claim_evidence_signal(self.knowledge, int(claim_id), ts)
            if signal is None:
                continue
            code, version = signal
            with self._connect() as db:
                cur = db.execute(
                    "UPDATE proactive_events SET status='ready',"
                    "evidence_code=?,evidence_version=?,ready_at=? "
                    "WHERE id=? AND status='waiting'",
                    (code, version, ts, event_id),
                )
            ready += cur.rowcount
        return {"checked": len(claim_ids), "newly_ready": ready,
                "no_network_or_model": True}

    def peek(self, *, mode="off", now=None, idle_seconds=0,
             local_hour=None, voice_idle=False, user_busy=True,
             assistant_enabled=True, companion_enabled=True):
        """Return one eligible notice, without consuming it.

        Must be called by a trusted foreground UI owner. Consent to
        deliver is NOT permission to browse or execute anything.
        """
        if mode not in MODES:
            raise ValueError("Unknown proactive mode")
        ts = _stamp(now)
        hour = datetime.fromtimestamp(ts).astimezone().hour if local_hour is None else local_hour
        if type(hour) is not int or not 0 <= hour <= 23:
            raise ValueError("Invalid local hour")
        if (mode == "off" or type(idle_seconds) not in (int, float)
                or idle_seconds < MIN_IDLE_SECONDS or not voice_idle
                or user_busy or not assistant_enabled or not companion_enabled
                or hour >= QUIET_START or hour < QUIET_END):
            return None
        with self._connect() as db:
            counts = db.execute(
                "SELECT COUNT(*),SUM(CASE WHEN kind!='requested' THEN 1 ELSE 0 END) "
                "FROM proactive_events WHERE status='delivered' AND delivered_at>?",
                (ts - 86400,),
            ).fetchone()
            if counts[0] >= MAX_TOTAL_24H:
                return None
            rows = db.execute(
                "SELECT id,kind,claim_id,topic,evidence_code,evidence_version "
                "FROM proactive_events "
                "WHERE status='ready' AND next_eligible_at<=? "
                "ORDER BY CASE kind WHEN 'requested' THEN 0 "
                "WHEN 'discovery' THEN 1 ELSE 2 END,ready_at,id LIMIT 30",
                (ts,),
            ).fetchall()
        for ident, kind, claim_id, topic, code, version in rows:
            if kind != "requested" and (
                mode == "requested" or (counts[1] or 0) >= MAX_UNSOLICITED_24H
                or (kind == "social" and mode != "balanced")
            ):
                continue
            if kind in ("requested", "discovery"):
                # Recheck at delivery time, not only when first scheduled.
                signal = _claim_evidence_signal(self.knowledge, int(claim_id), ts)
                if signal != (code, version):
                    continue
            return FollowupOffer(int(ident), str(kind), claim_id, str(topic),
                                 str(code), str(version))
        return None

    def mark_delivered(self, event_id: int, *, now=None) -> bool:
        """Call ONLY after a real UI actually showed the notice.

        The GUI owns acknowledgement; this package never pushes anything.
        """
        if type(event_id) is not int or event_id < 1:
            raise ValueError("Invalid event ID")
        ts = _stamp(now)
        with self._connect() as db:
            row = db.execute(
                "UPDATE proactive_events SET status='delivered',delivered_at=? "
                "WHERE id=? AND status='ready' AND next_eligible_at<=?",
                (ts, event_id, ts),
            )
        return bool(row.rowcount)

    def snooze(self, event_id: int, *, seconds=3600, now=None) -> bool:
        if type(event_id) is not int or event_id < 1:
            raise ValueError("Invalid event ID")
        if type(seconds) is not int or not 60 <= seconds <= 7 * 86400:
            raise ValueError("Snooze 60 seconds through 7 days")
        ts = _stamp(now)
        with self._connect() as db:
            row = db.execute(
                "UPDATE proactive_events SET next_eligible_at=? "
                "WHERE id=? AND status='ready'",
                (ts + seconds, event_id),
            )
        return bool(row.rowcount)

    def dismiss(self, event_id: int) -> bool:
        if type(event_id) is not int or event_id < 1:
            raise ValueError("Invalid event ID")
        with self._connect() as db:
            row = db.execute(
                "UPDATE proactive_events SET status='dismissed' "
                "WHERE id=? AND status IN ('waiting','ready')",
                (event_id,),
            )
        return bool(row.rowcount)

    def stats(self) -> dict[str, int]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT status,COUNT(*) FROM proactive_events GROUP BY status"
            ).fetchall()
        counts = {status: 0 for status in STATES}
        counts.update({str(state): int(count) for state, count in rows})
        return counts


def nudge_text(offer: FollowupOffer, *, character="satou") -> str:
    """Bounded natural wording, NOT a fabricated verified fact.

    No claim content or personal name is inserted. Later, a source-aware
    renderer may provide a *separate*, cited answer when the user accepts.
    """
    if type(offer) is not FollowupOffer or character not in ("satou", "capri"):
        raise ValueError("Invalid offer or character")
    if offer.kind == "social":
        # Neutral topic code is NOT evidence that the user likes the topic.
        variants = (
            "Lagi ingin ngobrol santai sebentar? Kita bisa pilih topik apa saja.",
            "Ada waktu buat ngobrol? Aku penasaran ingin dengar cerita barumu.",
            "Kalau lagi tidak sibuk, mau ngobrol ringan sebentar?",
        )
    elif offer.kind == "requested":
        variants = (
            "Kamu pernah minta aku mengabari perkembangan riset itu. Aku sudah meninjau bukti yang tersimpan; mau lihat ringkasannya?",
            "Aku punya perkembangan dari pemeriksaan sumber yang kamu minta. Mau aku jelaskan beserta batas kepastiannya?",
            "Pemeriksaan lokal untuk permintaanmu sudah menghasilkan catatan baru. Mau membahasnya sekarang?",
        )
    else:
        variants = (
            "Aku menemukan perkembangan pada sumber yang kita simpan. Tertarik melihatnya?",
            "Ada catatan riset yang mungkin relevan dengan obrolan kita. Mau dengar?",
            "Aku sempat meninjau bukti tersimpan dan menemukan hal menarik. Mau kubahas?",
        )
    # A deterministic per-event variation avoids repeated time-seeded
    # prompts and keeps tests predictable across restarts.
    index = (offer.id + (1 if character == "capri" else 0)) % len(variants)
    return variants[index]
