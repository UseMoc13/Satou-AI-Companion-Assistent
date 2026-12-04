"""C3.3: owner-triggered, read-only Capri memory provenance/age inventory.

Explicitly NO memory writes, migrations, model requests, web, generated
recommendations, cloud transfer, or raw fact disclosure in the result.
Owner-facing metadata distinguishes store origin, not truth/proof.

Only fixed SQLite filenames and fixed SQL are used. The audit doesn't
instantiate the normal writable store constructors (which create tables).
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import re
import sqlite3

from satou.memory.capri_fact_validation_c3a import _preference_polarity

_MAX_SCAN = 256
_OLD_DAYS = 90
_DB_FILES = frozenset(("capri_manual_context.db", "satou.db"))
_REQUIRED = {
    "capri_manual_facts": frozenset(
        ("id", "kind", "subject", "updated_at", "created_at", "revision", "share_with_groq")
    ),
    "managed_memory": frozenset(
        ("id", "scope", "character", "category", "title", "content",
         "updated_at", "created_at")
    ),
    "companion_facts": frozenset(
        ("id", "owner", "key", "value", "created_at", "updated_at")
    ),
    "memories": frozenset(("id", "content", "created_at")),
}
_SOURCE_GROUPS = (
    "capri_manual", "managed_shared", "managed_capri",
    "legacy_user", "legacy_capri", "legacy_unscoped",
)


def _open_readonly(base: Path, filename: str):
    """Missing means no database is created; symlinks and invalid DBs fail."""
    if filename not in _DB_FILES or not isinstance(base, Path):
        raise ValueError("memory_audit_unavailable")
    target = base / filename
    if target.is_symlink():
        raise ValueError("memory_audit_unavailable")
    if not target.exists():
        return None
    if not target.is_file():
        raise ValueError("memory_audit_unavailable")
    uri = target.absolute().as_uri() + "?mode=ro"
    connection = sqlite3.connect(uri, uri=True, timeout=1.0)
    try:
        connection.execute("PRAGMA query_only=ON")
        connection.execute("PRAGMA trusted_schema=OFF")
        return connection
    except Exception:
        connection.close()
        raise


def _table_status(connection, name: str) -> str:
    # Name comes solely from the fixed internal _REQUIRED mapping.
    found = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone()
    if not found:
        return "missing_table"
    columns = {row[1] for row in connection.execute(
        f"PRAGMA table_info({name})").fetchall()}
    if not _REQUIRED[name].issubset(columns):
        raise ValueError("memory_audit_unavailable")
    return "ok"


def _age_bucket(value: object, now: datetime) -> str:
    if type(value) is not str or len(value) > 48:
        return "unknown"
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return "unknown"
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return "unknown"
    days = (now - parsed.astimezone(timezone.utc)).total_seconds() / 86400
    if days < -1 / 1440:  # >60 seconds in future: clock or malformed record
        return "future"
    if days < 30:
        return "recent"
    if days < _OLD_DAYS:
        return "older_30d"
    return "older_90d"


def _normalize(text: str) -> str:
    # Exact-text overlap only, never semantic similarity or inference.
    return re.sub(r"\s+", " ", text.casefold().strip(" \t\r\n.!?"))


def _source(rows, key, status, now, overlap, opinions, *, text_at,
            date_at, category_at=None):
    item = {
        "source": key, "status": status, "scanned": 0,
        "truncated": False,
        "recent": 0, "older_30d": 0, "older_90d": 0,
        "unknown": 0, "future": 0,
    }
    if status != "ok":
        return item
    # Fetch at most MAX_SCAN+1 rows to surface incompleteness. All fields
    # remain in local RAM; the returned payload contains no raw fact text.
    selected = rows[:_MAX_SCAN]
    item["truncated"] = len(rows) > _MAX_SCAN
    item["scanned"] = len(selected)
    for row in selected:
        bucket = _age_bucket(row[date_at], now)
        item[bucket] += 1
        value = row[text_at]
        if type(value) is not str or not 2 <= len(value) <= 4000:
            continue
        normalized = _normalize(value)
        if normalized:
            overlap[normalized].add(key)
        if category_at is not None and row[category_at] in ("preference", "likes"):
            polarity = _preference_polarity(value)
            if polarity:
                opinions[polarity[0]][polarity[1]].add(key)
    return item


def _read_group(connection, table, sql, params=()):
    if connection is None:
        return "missing_file", []
    state = _table_status(connection, table)
    if state != "ok":
        return state, []
    cursor = connection.execute(sql, params)
    return "ok", cursor.fetchmany(_MAX_SCAN + 1)


def audit_capri_memory_sources(data_dir: Path, *, now: datetime | None = None) -> dict:
    """Return bounded *metadata only* for Capri/manual/shared/legacy origins.

    Not a personal fact verifier. Old means time since last *record update*,
    including a share-permission change, not when a fact became untrue.
    """
    if not isinstance(data_dir, Path) or data_dir.is_symlink():
        raise ValueError("memory_audit_unavailable")
    timestamp = now if now is not None else datetime.now(timezone.utc)
    if type(timestamp) is not datetime or timestamp.tzinfo is None:
        raise ValueError("memory_audit_unavailable")
    timestamp = timestamp.astimezone(timezone.utc)

    overlap = defaultdict(set)
    opinions = defaultdict(lambda: {True: set(), False: set()})
    inventory = []
    connections = {}
    try:
        for filename in ("capri_manual_context.db", "satou.db"):
            try:
                connections[filename] = _open_readonly(data_dir, filename)
            except (OSError, sqlite3.Error, ValueError) as exc:
                raise ValueError("memory_audit_unavailable") from None

        manual = connections["capri_manual_context.db"]
        legacy = connections["satou.db"]
        plans = (
            ("capri_manual", manual, "capri_manual_facts",
             "SELECT subject,updated_at,kind FROM capri_manual_facts "
             "ORDER BY id LIMIT ?", (_MAX_SCAN + 1,), 0, 1, 2),
            ("managed_shared", legacy, "managed_memory",
             "SELECT content,updated_at,category FROM managed_memory "
             "WHERE scope='shared' AND character='' ORDER BY id LIMIT ?",
             (_MAX_SCAN + 1,), 0, 1, 2),
            ("managed_capri", legacy, "managed_memory",
             "SELECT content,updated_at,category FROM managed_memory "
             "WHERE scope='character' AND character='capri' "
             "ORDER BY id LIMIT ?", (_MAX_SCAN + 1,), 0, 1, 2),
            ("legacy_user", legacy, "companion_facts",
             "SELECT value,updated_at,key FROM companion_facts "
             "WHERE owner='user' ORDER BY id LIMIT ?",
             (_MAX_SCAN + 1,), 0, 1, 2),
            ("legacy_capri", legacy, "companion_facts",
             "SELECT value,updated_at,key FROM companion_facts "
             "WHERE owner='assistant:capri' ORDER BY id LIMIT ?",
             (_MAX_SCAN + 1,), 0, 1, 2),
            # Old freeform rows have no character/scope. Report age/count
            # only, and exclude their text from comparisons.
            ("legacy_unscoped", legacy, "memories",
             "SELECT NULL,created_at,NULL FROM memories ORDER BY id LIMIT ?",
             (_MAX_SCAN + 1,), 0, 1, None),
        )
        for key, connection, table, sql, args, text_at, date_at, category_at in plans:
            status, rows = _read_group(connection, table, sql, args)
            inventory.append(_source(
                rows, key, status, timestamp, overlap, opinions,
                text_at=text_at, date_at=date_at, category_at=category_at,
            ))
    except (OSError, sqlite3.Error, ValueError, TypeError):
        raise ValueError("memory_audit_unavailable") from None
    finally:
        for connection in connections.values():
            if connection is not None:
                connection.close()

    cross_store_overlap_groups = sum(
        len(sources) >= 2 for sources in overlap.values()
    )
    potential_preference_conflicts = sum(
        bool(states[True] and states[False])
        and len(states[True] | states[False]) >= 2
        for states in opinions.values()
    )
    # No raw memory, labels, exact object names, IDs, paths, provider tokens,
    # SQL errors, or source excerpts appear in the result.
    return {
        "stage": "audit", "read_only": True,
        "scope": "capri_shared_plus_unscoped_counts",
        "verification": "source_known_fact_unverified",
        "age_basis": "last_record_update",
        "age_review_days": _OLD_DAYS,
        "sources": inventory,
        "summary": {
            "scanned": sum(x["scanned"] for x in inventory),
            "older_90d": sum(x["older_90d"] for x in inventory),
            "unknown": sum(x["unknown"] for x in inventory),
            "future": sum(x["future"] for x in inventory),
            "source_gaps": sum(
                x["status"] not in ("ok",) for x in inventory),
            "truncated_sources": sum(x["truncated"] for x in inventory),
            "cross_source_exact_overlap_groups": cross_store_overlap_groups,
            "possible_preference_oppositions": potential_preference_conflicts,
        },
    }
