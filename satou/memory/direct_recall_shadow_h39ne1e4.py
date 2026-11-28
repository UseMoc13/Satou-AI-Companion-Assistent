"""H39-NE1E.4 — bounded LOCAL-ONLY provenance review for direct memory recall.

This is an observability-only audit, not an answer selector or fact writer.
It compares user-owned legacy companion_facts with SHARED curated memories
using existing read interfaces; no raw memories, IDs, dates or names are
held in the report/log. Never calls an LLM, tools, or network.

A later updated_at timestamp means only "record edited later", NOT
"historically true" or "this must replace the earlier fact".
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
import re

from satou.memory.evidence_shadow_h39ne1e import _Evidence
from satou.memory.evidence_shadow_v2_h39ne1e import (
    _different_stage,
    _possible_conflict,
    _shared_named_subject,
)

_MAX_LEGACY = 60
_MAX_CURATED = 24
_MAX_QUESTION = 200
_LEGACY_PROJECT = frozenset({
    "proyek apa yang sedang saya kerjakan",
    "project apa yang sedang saya kerjakan",
    "apa proyek saya", "apa project saya",
    "saya sedang mengerjakan proyek apa",
})
_LEGACY_PREFERENCE = frozenset({
    "saya suka apa", "aku suka apa", "apa yang saya suka",
    "apa yang aku suka", "kamu ingat saya suka apa", "apa kesukaan saya",
})
_CURATED_PREFIXES = (
    "apa yang kamu ingat tentang ", "apa yang kau ingat tentang ",
    "apa yang kamu simpan tentang ", "what do you remember about ",
)


def direct_recall_scope(question: str) -> tuple[str, str] | None:
    """Only audited exact direct-recall patterns, never arbitrary chat text.

    Return (category, question_pattern), not an assertion that either
    answer or source is true. The selected actual reply is unchanged.
    """
    if type(question) is not str or len(question) > _MAX_QUESTION:
        return None
    normalized = re.sub(
        r"[?!.]+$", "", " ".join(question.casefold().split()),
    ).strip()
    if normalized in _LEGACY_PROJECT:
        return "project", "legacy_pattern"
    if normalized in _LEGACY_PREFERENCE:
        return "preference", "legacy_pattern"
    if normalized.startswith(_CURATED_PREFIXES):
        if any(term in normalized for term in ("proyek", "projek", "project")):
            return "project", "curated_pattern"
        if any(term in normalized for term in ("preferensi", "kesukaan", "favorit")):
            return "preference", "curated_pattern"
    return None


def _verified_timestamp(value: object) -> datetime | None:
    if type(value) is not str:
        return None
    try:
        when = datetime.fromisoformat(value)
    except (ValueError, OverflowError):
        return None
    return when if when.tzinfo is not None and when.utcoffset() is not None else None


@dataclass(frozen=True)
class DirectRecallAudit:
    """Anonymous bounded counter-only report. No private record fields."""

    category: str
    pattern: str
    legacy_count: int
    curated_count: int
    matched_pairs: int
    possible_conflicts: int
    duplicate_pairs: int
    curated_edited_later: int
    legacy_edited_later: int
    same_or_unknown_time: int
    legacy_truncated: bool

    def safe_log(self) -> str:
        return (
            "[H39-NE1E.4] direct memory shadow (no reply change): "
            f"category={self.category} pattern={self.pattern} "
            f"legacy={self.legacy_count} curated={self.curated_count} "
            f"matched={self.matched_pairs} conflicts={self.possible_conflicts} "
            f"duplicates={self.duplicate_pairs} "
            f"curated_edited_later={self.curated_edited_later} "
            f"legacy_edited_later={self.legacy_edited_later} "
            f"time_unknown_or_equal={self.same_or_unknown_time} "
            f"legacy_truncated={int(self.legacy_truncated)}"
        )


def audit_direct_recall_records(
    question: str,
    legacy_rows: list[dict],
    curated_rows: list[dict],
    *,
    legacy_truncated: bool = False,
) -> DirectRecallAudit | None:
    """Pure compare, supplied with already-scoped local records.

    A title can help name a subject, but it is NEVER used for the
    positive/negative content state. Historical/stage guards are reused
    verbatim from NE1E.3a to avoid contradictory detector definitions.
    """
    kind = direct_recall_scope(question)
    if kind is None:
        return None
    if (type(legacy_rows) is not list or type(curated_rows) is not list
            or type(legacy_truncated) is not bool
            or len(legacy_rows) > _MAX_LEGACY
            or len(curated_rows) > _MAX_CURATED):
        raise ValueError("Invalid bounded provenance inputs")
    category, pattern = kind
    legacy_type = "project" if category == "project" else "likes"
    left: list[tuple[_Evidence, datetime | None]] = []
    right: list[tuple[_Evidence, datetime | None]] = []
    for record in legacy_rows:
        if type(record) is not dict or record.get("owner") != "user":
            raise ValueError("Invalid legacy user record scope")
        if record.get("key") != legacy_type:
            continue
        value = record.get("value")
        if type(value) is not str or not 2 <= len(value) <= 150:
            raise ValueError("Invalid legacy value")
        left.append((_Evidence("legacy_fact", category, value),
                     _verified_timestamp(record.get("updated_at"))))
    for record in curated_rows:
        if (type(record) is not dict or record.get("scope") != "shared"
                or record.get("character") != ""
                or record.get("category") not in {"project", "preference"}):
            raise ValueError("Invalid curated user record scope")
        if record["category"] != category:
            continue
        title, value = record.get("title"), record.get("content")
        if (type(title) is not str or type(value) is not str
                or not 2 <= len(title) <= 60 or not 2 <= len(value) <= 280):
            raise ValueError("Invalid curated entry")
        right.append((_Evidence("curated", category, value, title),
                      _verified_timestamp(record.get("updated_at"))))
    matched = conflict = duplicate = curated_later = legacy_later = unknown = 0
    for legacy, lt in left:
        for curated, ct in right:
            if not _shared_named_subject(legacy, curated):
                continue
            if category == "project" and _different_stage(legacy.text, curated.text):
                continue
            matched += 1
            if legacy.signature and legacy.signature == curated.signature:
                duplicate += 1
            if not _possible_conflict(legacy, curated):
                continue
            conflict += 1
            if lt is None or ct is None or lt == ct:
                unknown += 1
            elif ct > lt:
                curated_later += 1
            else:
                legacy_later += 1
    return DirectRecallAudit(
        category=category,
        pattern=pattern,
        legacy_count=len(left),
        curated_count=len(right),
        matched_pairs=matched,
        possible_conflicts=conflict,
        duplicate_pairs=duplicate,
        curated_edited_later=curated_later,
        legacy_edited_later=legacy_later,
        same_or_unknown_time=unknown,
        legacy_truncated=legacy_truncated,
    )


def observe_direct_recall_sources(
    question: str, character: str, legacy_store, curated_store,
) -> DirectRecallAudit | None:
    """Read bounded existing user/SHARED records; never change originals.

    This is only called through an opt-in local runtime after a direct
    memory reply. No AI is involved. MemoryStore and StructuredMemory
    supply short-lived read connections and correctly scoped records.
    """
    if character not in {"satou", "capri"}:
        return None
    if direct_recall_scope(question) is None:
        return None
    if legacy_store is None or curated_store is None:
        return None
    items: list[dict] = []
    truncated = False
    for page in range((_MAX_LEGACY + 19) // 20):
        response = legacy_store.list_fact_details("user", page=page, page_size=20)
        if type(response) is not dict or response.get("owner") != "user":
            raise ValueError("Invalid legacy provenance page")
        page_items = response.get("items")
        if type(page_items) is not list or len(page_items) > 20:
            raise ValueError("Invalid legacy provenance page")
        if len(items) + len(page_items) > _MAX_LEGACY:
            raise ValueError("Legacy provenance exceeded bound")
        items.extend(page_items)
        total = response.get("total")
        if type(total) is not int or total < len(items):
            raise ValueError("Invalid legacy provenance count")
        truncated = total > _MAX_LEGACY
        if len(items) >= total or len(page_items) == 0:
            break
    curated = curated_store.list_entries("shared", character)
    return audit_direct_recall_records(
        question, items, curated, legacy_truncated=truncated,
    )
