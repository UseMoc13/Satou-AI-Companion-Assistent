"""D2D2A: expiring local perception hypotheses, separate from confirmed facts.

An entry is not proof that the hypothesis is true. The DB keeps ONLY
allowlisted signal codes, metadata and dates, no utterances, names, text,
embeddings, model output or project-specific values. No LLM retrieval yet.
"""
from __future__ import annotations

from contextlib import closing, contextmanager
from datetime import date, timedelta
from pathlib import Path
import sqlite3

from satou.memory.perception_signals import (
    EVIDENCE, LABELS, SUPPORTED_KEYS, PerceptionSignals
)

RETENTION_OPTIONS = frozenset((1, 3, 7))
MAX_MENTIONS = 12
MAX_DAYS = 7


class PerceptionLedger:
    """Transparent, locally editable short-lived hypotheses for both characters."""

    def __init__(self, path, *, retention_days=3):
        if type(retention_days) is not int or retention_days not in RETENTION_OPTIONS:
            raise ValueError("Invalid perception retention")
        self.path = Path(path)
        self.retention_days = retention_days
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS perception_hypotheses (
                kind TEXT PRIMARY KEY,
                status TEXT NOT NULL CHECK(status IN ('tentative','dismissed')),
                evidence_code TEXT NOT NULL,
                first_day TEXT NOT NULL,
                last_day TEXT NOT NULL,
                active_days INTEGER NOT NULL CHECK(active_days BETWEEN 1 AND 7),
                mentions INTEGER NOT NULL CHECK(mentions BETWEEN 1 AND 12),
                expires_on TEXT NOT NULL
            ) WITHOUT ROWID""")

    @contextmanager
    def _connect(self):
        with closing(sqlite3.connect(self.path, timeout=2)) as db, db:
            db.execute("PRAGMA secure_delete=ON")
            yield db

    @staticmethod
    def _validate_today(today):
        today = date.today() if today is None else today
        if type(today) is not date:
            raise ValueError("Invalid date")
        return today

    def _expiry(self, today):
        return (today + timedelta(days=self.retention_days - 1)).isoformat()

    def _prune(self, db, today):
        db.execute("DELETE FROM perception_hypotheses WHERE expires_on < ?",
                   (today.isoformat(),))

    def observe(self, signals: PerceptionSignals, *, today=None):
        """Only validated finite signal IDs can be persisted.

        Corrections set dismiss tombstones; a subsequent repeated utterance
        cannot silently restore a rejected perception until the tombstone
        expires. Once expired, a new direct statement can start over.
        """
        if type(signals) is not PerceptionSignals:
            raise ValueError("Invalid perception signal type")
        if any(s not in SUPPORTED_KEYS for s in
               (*signals.observations, *signals.corrections)):
            raise ValueError("Unrecognized perception signal")
        if len(set(signals.observations)) != len(signals.observations) or (
                len(set(signals.corrections)) != len(signals.corrections)):
            raise ValueError("Duplicate signal")
        today = self._validate_today(today)
        stamp = today.isoformat()
        expiry = self._expiry(today)
        changed = []
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._prune(db, today)
            for key in signals.corrections:
                row = db.execute(
                    "SELECT status FROM perception_hypotheses WHERE kind=?",
                    (key,)).fetchone()
                if row and row[0] == "tentative":
                    db.execute(
                        "UPDATE perception_hypotheses SET status='dismissed',"
                        "last_day=?, expires_on=? WHERE kind=?",
                        (stamp, expiry, key))
                    changed.append(key)
            if signals.corrections:
                return tuple(changed)
            for key in signals.observations:
                row = db.execute(
                    "SELECT status,last_day,active_days,mentions "
                    "FROM perception_hypotheses WHERE kind=?",
                    (key,)).fetchone()
                if row:
                    if row[0] == "dismissed":
                        continue
                    # Do not roll back the clock and artificially extend TTL.
                    if stamp < row[1]:
                        continue
                    days = min(MAX_DAYS, row[2] + int(stamp != row[1]))
                    mentions = min(MAX_MENTIONS, row[3] + 1)
                    db.execute(
                        "UPDATE perception_hypotheses SET "
                        "last_day=?,active_days=?,mentions=?,expires_on=? "
                        "WHERE kind=?",
                        (stamp, days, mentions, expiry, key))
                else:
                    db.execute(
                        "INSERT INTO perception_hypotheses "
                        "(kind,status,evidence_code,first_day,last_day,"
                        "active_days,mentions,expires_on) "
                        "VALUES (?,'tentative',?,?,?,1,1,?)",
                        (key, EVIDENCE[key], stamp, stamp, expiry))
                changed.append(key)
        return tuple(changed)

    def list_hypotheses(self, *, today=None, include_dismissed=False):
        """Read only pre-authored descriptions; never expose personal text."""
        if type(include_dismissed) is not bool:
            raise ValueError("Invalid include_dismissed")
        today = self._validate_today(today)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._prune(db, today)
            rows = db.execute(
                "SELECT kind,status,evidence_code,first_day,last_day,"
                "active_days,mentions,expires_on FROM perception_hypotheses "
                "ORDER BY kind").fetchall()
        result = []
        for key, status, evidence, first, last, days, mentions, expiration in rows:
            if (key not in SUPPORTED_KEYS or evidence != EVIDENCE[key]
                    or status not in {"tentative", "dismissed"}):
                continue
            if status == "dismissed" and not include_dismissed:
                continue
            category, description = LABELS[key]
            result.append({
                "id": key,
                "category": category,
                "perception": description,
                "status": status,
                "evidence_type": "explicit_user_statement",
                "evidence_code": evidence,
                "first_day": first,
                "last_day": last,
                "expires_on": expiration,
                "mentions": mentions,
                "active_days": days,
                # A heuristic label, not a calibrated probability.
                "confidence": ("sedang" if mentions >= 2 and days >= 2
                               else "rendah"),
                "confirmed_fact": False,
            })
        return result

    def dismiss(self, key: str, *, today=None):
        """User rejects a perception. It remains suppressed during its TTL."""
        if type(key) is not str or key not in SUPPORTED_KEYS:
            raise ValueError("Unknown perception id")
        today = self._validate_today(today)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._prune(db, today)
            cur = db.execute(
                "UPDATE perception_hypotheses SET status='dismissed',"
                "last_day=?,expires_on=? WHERE kind=? AND status='tentative'",
                (today.isoformat(), self._expiry(today), key))
            return cur.rowcount == 1

    def dismiss_if_current(self, key, expected_last_day, expected_mentions, *, today=None):
        """GUI optimistic lock: reject stale review snapshots before dismissing.

        A read-only list is not consent for a later, changed perception.
        No action on new observations added while a confirmation was open.
        """
        from satou.memory.perception_gui import DAY
        if (type(key) is not str or key not in SUPPORTED_KEYS
                or type(expected_last_day) is not str
                or DAY.fullmatch(expected_last_day) is None
                or type(expected_mentions) is not int
                or not 1 <= expected_mentions <= MAX_MENTIONS):
            raise ValueError("Invalid perception snapshot")
        today = self._validate_today(today)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._prune(db, today)
            result = db.execute(
                "UPDATE perception_hypotheses SET status='dismissed',"
                "last_day=?,expires_on=? "
                "WHERE kind=? AND status='tentative' AND last_day=? AND mentions=?",
                (today.isoformat(), self._expiry(today), key,
                 expected_last_day, expected_mentions))
            return result.rowcount == 1

    def clear(self):
        """Delete both tentative entries and suppression tombstones."""
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM perception_hypotheses")
