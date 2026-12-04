"""Local SQLite cache and approximate monthly search usage ledger.

No credentials, original queries, or chat memory are persisted. Keys are
SHA-256 hashes. Source snippets only persist when cache is explicitly enabled.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from satou.tools.web_search import SearchResult

MAX_CACHE_ENTRIES = 100
MAX_TTL_SECONDS = 86400


class SearchLedger:
    def __init__(self, data_dir: Path):
        self.path = Path(data_dir) / "satou_search.db"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS search_cache "
                "(key TEXT PRIMARY KEY, expires INTEGER NOT NULL, payload TEXT NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS search_usage "
                "(month TEXT NOT NULL, provider TEXT NOT NULL, attempts INTEGER NOT NULL, "
                "credits_estimate INTEGER NOT NULL, PRIMARY KEY(month, provider))"
            )

    @contextmanager
    def _connect(self):
        """Commit or roll back transactions AND always close the SQLite handle.

        sqlite3.Connection.__exit__ manages transactions only, so using
        with sqlite3.connect(...) directly leaves files locked on Windows.
        """
        db = sqlite3.connect(self.path, timeout=3)
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def _key(provider: str, query: str, count: int, depth: str) -> str:
        payload = json.dumps([provider, query, count, depth], ensure_ascii=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def get(self, provider: str, query: str, count: int, depth: str):
        key = self._key(provider, query, count, depth)
        with self._connect() as db:
            row = db.execute(
                "SELECT payload FROM search_cache WHERE key=? AND expires>?",
                (key, int(time.time()))
            ).fetchone()
        if row is None:
            return None
        try:
            data = json.loads(row[0])
            if not isinstance(data, list):
                return None
            return [
                SearchResult(item["title"], item["url"], item["snippet"])
                for item in data if isinstance(item, dict)
            ]
        except (KeyError, TypeError, ValueError):
            return None

    def put(self, provider: str, query: str, count: int, depth: str,
            results: list[SearchResult], ttl: int) -> None:
        if not 1 <= ttl <= MAX_TTL_SECONDS or not results:
            return
        data = [
            {"title": r.title, "url": r.url, "snippet": r.snippet}
            for r in results[:5]
        ]
        with self._connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO search_cache(key,expires,payload) VALUES(?,?,?)",
                (self._key(provider, query, count, depth),
                 int(time.time()) + ttl,
                 json.dumps(data, ensure_ascii=False)),
            )
            db.execute(
                "DELETE FROM search_cache WHERE key IN "
                "(SELECT key FROM search_cache ORDER BY expires DESC LIMIT -1 OFFSET ?)",
                (MAX_CACHE_ENTRIES,),
            )

    def cache_stats(self) -> tuple[int, int]:
        """Report valid and expired cache entry counts without exposing queries."""
        now = int(time.time())
        with self._connect() as db:
            row = db.execute(
                "SELECT COALESCE(SUM(CASE WHEN expires>? THEN 1 ELSE 0 END), 0), "
                "COALESCE(SUM(CASE WHEN expires<=? THEN 1 ELSE 0 END), 0) "
                "FROM search_cache",
                (now, now),
            ).fetchone()
        return int(row[0]), int(row[1])

    @staticmethod
    def _month() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m")

    def usage(self, provider: str) -> tuple[int, int]:
        with self._connect() as db:
            row = db.execute(
                "SELECT attempts, credits_estimate FROM search_usage "
                "WHERE month=? AND provider=?",
                (self._month(), provider),
            ).fetchone()
        return (int(row[0]), int(row[1])) if row else (0, 0)

    def record_attempt(self, provider: str, depth: str) -> None:
        # Approximate, not an authoritative vendor billing value.
        credit = 2 if provider == "tavily" and depth == "advanced" else 1
        with self._connect() as db:
            db.execute(
                "INSERT INTO search_usage(month,provider,attempts,credits_estimate) "
                "VALUES(?,?,1,?) ON CONFLICT(month,provider) DO UPDATE SET "
                "attempts=attempts+1, credits_estimate=credits_estimate+excluded.credits_estimate",
                (self._month(), provider, credit),
            )
