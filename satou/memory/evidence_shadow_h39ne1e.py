"""H39-NE1E.1 — read-only local memory evidence diagnostics (SHADOW ONLY).

Analyzes ONLY memory snippets and conversation turns that the legacy local
chat path has already selected for this model turn. No SQLite access, writes,
LLM calls, network, raw-history logging, prompt modification or permissions.

The overlap/conflict heuristics are intentionally narrow and diagnostic:
possible_conflicts means "review this pair", NEVER an established false fact.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re

_MAX_CANDIDATES = 32
_MAX_ITEM_CHARS = 2000
_MAX_HISTORY_MESSAGES = 12
_SHADOW_MEMORY_BUDGET = 900
_WORDS = re.compile(r"\w+", re.UNICODE)
_LEGACY_FACT = re.compile(r"^(user|assistant)\.(name|likes|project|other):\s*(.+)$", re.S)
_STOP = frozenset("""
aku saya kamu kau kita kami dan dengan tentang pada untuk dari yang masih
sedang sekarang sebelumnya lama terbaru dulu baru kini sebuah ini itu
apa siapa kapan bagaimana berapa apakah ingat memang tadi adalah atau
memory memori catatan informasi data fact fakta
""".split())
_ANCHOR_STOP = frozenset("""
proyek projek project pekerjaan kerja aplikasi app game gim permainan
kesukaan suka favorit favoritenya preferensi pengalaman note catatan
sedang sekarang sudah telah belum masih tidak bukan selesai aktif
tamat lanjut berjalan dikerjakan mengerjakan bermain mencoba selesai
aku saya kamu satou capri waktu waktu dulu tahap awal kedua ketiga
""".split())
_PROJECT_ACTIVE = re.compile(
    r"\b(?:masih\s+(?:aktif|berjalan|dikerjakan)|"
    r"sedang\s+(?:dikerjakan|berjalan|dikembangkan)|"
    r"belum\s+selesai|belum\s+rampung)\b", re.I
)
_PROJECT_DONE = re.compile(
    r"\b(?:sudah\s+(?:selesai|rampung)|telah\s+(?:selesai|rampung)|"
    r"proyek\s+selesai|proyek\s+rampung)\b", re.I
)
_PREF_NEGATIVE = re.compile(r"\b(?:tidak|nggak|gak|enggak|ga)\s+suka\b", re.I)
_PREF_POSITIVE = re.compile(r"\b(?:aku|saya)?\s*suka\b", re.I)


@dataclass(frozen=True)
class _Evidence:
    source: str
    category: str
    text: str
    title: str = ""

    @property
    def signature(self) -> str:
        return " ".join(_WORDS.findall(self.text.casefold()))


@dataclass(frozen=True)
class MemoryShadowReport:
    """Only anonymous aggregate counters; never carries memory text/titles."""

    candidates: int
    legacy_freeform: int
    legacy_facts: int
    curated: int
    exact_duplicates: int
    possible_conflicts: int
    off_topic_candidates: int
    context_chars: int
    history_chars: int
    memory_budget_exceeded: bool
    suggested_count: int
    suggested_chars: int

    def safe_log(self) -> str:
        """No user text, named entities, hashes, paths, or per-item IDs."""
        return (
            "[H39-NE1E.1] memory shadow (no response change): "
            f"candidates={self.candidates} legacy_freeform={self.legacy_freeform} "
            f"legacy_facts={self.legacy_facts} curated={self.curated} "
            f"exact_duplicates={self.exact_duplicates} "
            f"possible_conflicts={self.possible_conflicts} "
            f"off_topic={self.off_topic_candidates} "
            f"context_chars={self.context_chars} history_chars={self.history_chars} "
            f"over_budget={int(self.memory_budget_exceeded)} "
            f"hypothetical_selected={self.suggested_count}"
        )


def _parse_snippet(raw: str) -> _Evidence | None:
    if type(raw) is not str or not 1 <= len(raw) <= _MAX_ITEM_CHARS:
        return None
    if raw.startswith("managed."):
        key, sep, payload = raw.partition(": ")
        if not sep:
            return None
        source_key = key[len("managed."):]
        if "." not in source_key:
            return None
        owner, category = source_key.rsplit(".", 1)
        if owner not in {"pengguna", "satou", "capri"} or category not in {
            "preference", "project", "note", "experience",
        }:
            return None
        try:
            data = json.loads(payload)
        except (TypeError, ValueError, RecursionError):
            return None
        if (type(data) is not dict or set(data) != {"judul", "isi"}
                or type(data["judul"]) is not str
                or type(data["isi"]) is not str):
            return None
        # The title is relevant to finding an anchor; it is not promoted
        # into a verified new fact.
        return _Evidence("curated", category, data["isi"][:_MAX_ITEM_CHARS].strip(),
                         data["judul"][:120].strip())

    match = _LEGACY_FACT.fullmatch(raw)
    if match:
        _owner, key, value = match.groups()
        category = {"likes": "preference", "project": "project",
                    "name": "name", "other": "note"}[key]
        return _Evidence("legacy_fact", category, value.strip())

    # Historical /remember strings have no typed provenance; do not
    # assign them to a particular owner or infer confirmed facts.
    return _Evidence("legacy_freeform", "unknown", raw.strip())


def _terms(text: str) -> set[str]:
    return {s for s in _WORDS.findall(text.casefold())
            if len(s) > 2 and s not in _STOP}


def _subjects(text: str) -> set[str]:
    """Conservative shared proper-name anchors; ordinary verbs don't count."""
    return {
        term.casefold() for term in re.findall(
            r"\b[A-Z][A-Za-z0-9_-]{3,}\b", text
        )
        if term.casefold() not in _ANCHOR_STOP
    }


def _opposing_status(first: _Evidence, second: _Evidence) -> bool:
    if first.category != second.category or first.category not in {"project", "preference"}:
        return False
    # Two different games or projects are never declared contradictory
    # from category alone. Require an explicit shared subject.
    if not _subjects(first.title + " " + first.text) & _subjects(second.title + " " + second.text):
        return False
    if first.category == "project":
        active_a, active_b = bool(_PROJECT_ACTIVE.search(first.text)), bool(_PROJECT_ACTIVE.search(second.text))
        done_a, done_b = bool(_PROJECT_DONE.search(first.text)), bool(_PROJECT_DONE.search(second.text))
        return (active_a and done_b) or (done_a and active_b)
    negative_a, negative_b = bool(_PREF_NEGATIVE.search(first.text)), bool(_PREF_NEGATIVE.search(second.text))
    positive_a = bool(_PREF_POSITIVE.search(first.text)) and not negative_a
    positive_b = bool(_PREF_POSITIVE.search(second.text)) and not negative_b
    return (positive_a and negative_b) or (negative_a and positive_b)


def inspect_local_memory(
    question: str,
    selected_snippets: list[str],
    history: list[dict] | tuple[dict, ...] = (),
    *,
    memory_budget: int = _SHADOW_MEMORY_BUDGET,
) -> MemoryShadowReport:
    """Return counters only; do not modify inputs or model context.

    This does NOT query storage. It cannot establish whether the old
    retriever omitted a relevant record, and its selection is *hypothetical*.
    """
    if type(question) is not str or not isinstance(selected_snippets, (list, tuple)):
        raise ValueError("Invalid shadow inputs")
    if not isinstance(history, (list, tuple)) or type(memory_budget) is not int or not 100 <= memory_budget <= 4000:
        raise ValueError("Invalid shadow configuration")

    snippets = selected_snippets[:_MAX_CANDIDATES]
    parsed = tuple(
        evidence for evidence in (_parse_snippet(item) for item in snippets)
        if evidence is not None
    )
    memory_chars = sum(len(item) for item in snippets if isinstance(item, str))
    history_chars = sum(
        len(entry.get("content", "")) for entry in history[-_MAX_HISTORY_MESSAGES:]
        if type(entry) is dict and type(entry.get("content")) is str
    )

    signatures: set[tuple[str, str]] = set()
    duplicate_count = 0
    for entry in parsed:
        signature = (entry.category, entry.signature)
        if not signature[1]:
            continue
        if signature in signatures:
            duplicate_count += 1
        else:
            signatures.add(signature)

    conflicts = 0
    for index, first in enumerate(parsed):
        for other in parsed[index + 1:]:
            if _opposing_status(first, other):
                conflicts += 1

    query_terms = _terms(question)
    ranked = []
    off_topic = 0
    for index, entry in enumerate(parsed):
        words = _terms(entry.title + " " + entry.text)
        overlap = len(query_terms & words)
        # Category aliases are a weak signal; no arbitrary content is
        # promoted into the current query's truth.
        q = question.casefold()
        category_hint = (
            entry.category == "project" and any(x in q for x in ("proyek", "projek", "project"))
            or entry.category == "preference" and any(x in q for x in ("suka", "favorit", "game", "gim", "kesukaan"))
            or entry.category == "experience" and "pengalaman" in q
            or entry.category == "name" and "nama" in q
        )
        score = overlap * 3 + (2 if category_hint else 0)
        if score == 0:
            off_topic += 1
        weight = {"curated": 3, "legacy_fact": 2, "legacy_freeform": 1}[entry.source]
        ranked.append((score, weight, -index, entry))

    ranked.sort(reverse=True, key=lambda item: item[:3])
    proposed_chars = 0
    proposed_count = 0
    fingerprints: set[tuple[str, str]] = set()
    for score, _weight, _index, entry in ranked:
        if score == 0:
            continue
        fingerprint = (entry.category, entry.signature)
        if fingerprint in fingerprints:
            continue
        cost = len(entry.title) + len(entry.text) + 1
        if proposed_chars + cost > memory_budget:
            continue
        fingerprints.add(fingerprint)
        proposed_count += 1
        proposed_chars += cost

    return MemoryShadowReport(
        candidates=len(parsed),
        legacy_freeform=sum(e.source == "legacy_freeform" for e in parsed),
        legacy_facts=sum(e.source == "legacy_fact" for e in parsed),
        curated=sum(e.source == "curated" for e in parsed),
        exact_duplicates=duplicate_count,
        possible_conflicts=conflicts,
        off_topic_candidates=off_topic,
        context_chars=memory_chars,
        history_chars=history_chars,
        memory_budget_exceeded=memory_chars > memory_budget,
        suggested_count=proposed_count,
        suggested_chars=proposed_chars,
    )
