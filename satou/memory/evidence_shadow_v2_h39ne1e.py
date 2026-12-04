"""H39-NE1E.3: conservative temporal/name-aware conflict shadow v2.

Does NOT merge, update, retrieve or expose private memories. The existing
NE1E.1 source selection, duplicate detection, memory budgets and aggregate
report structure stay unchanged; ONLY possible_conflicts is recomputed.

This is a review signal, not fact validation. Historical information and
ambiguous temporal or stage scopes should be left unflagged rather than
converting a plausible personal change into an asserted contradiction.
"""
from __future__ import annotations

from dataclasses import replace
import re

from satou.memory.evidence_shadow_h39ne1e import (
    _MAX_CANDIDATES,
    _Evidence,
    _parse_snippet,
    inspect_local_memory,
)

# Preserve complete proper-name spans, e.g. 'Hollow Knight' != 'Hollow World'.
# Generic context labels must never count as an entity anchor. In particular,
# do not cap a run of uppercase words here: a capped match can split
# "Orion West Proyek Orion West" into "Orion West Proyek Orion" + "West",
# manufacturing an invalid shorter entity "Orion". Allow short suffixes
# too (e.g. "Orion A" vs "Orion B").
_PROPER_SPAN = re.compile(
    r"\b[A-Z][A-Za-z0-9_-]{3,}(?:\s+[A-Z][A-Za-z0-9_-]*)*\b"
)
_IGNORE_NAME_WORDS = frozenset("""
aku saya kamu kau kami kita dia mereka mereka semua dan atau game gim
permainan proyek projek project pekerjaan aplikasi app aktivitas status
kesukaan suka menyukai tidak nggak ngak gak ga enggak sekarang dulu
sebelumnya tadinya kemarin hari ini saat saat ini kini sudah telah
belum masih sedang pernah untuk dengan dari pada ada fase tahap sprint
milestone catatan memori preferensi pengalaman bagian pertama kedua
ketiga keempat yang ini itu beralih selesai aktif rampung membuat
terakhir baru terbaru lama berhenti belum
""".split())
_WORD = re.compile(r"\w+", re.UNICODE)
_PAST = re.compile(
    r"\b(?:dulu|sebelumnya|tadinya|kemarin|waktu\s+itu|pernah|"
    r"pada\s+masa\s+lalu|formerly|previously|used\s+to)\b",
    re.IGNORECASE,
)
_NOW = re.compile(
    r"\b(?:sekarang|saat\s+ini|kini|hari\s+ini|currently|now)\b",
    re.IGNORECASE,
)
# A mention of two different project stages may be simultaneously true.
_STAGE = re.compile(
    r"\b(?:tahap|fase|sprint|milestone)\s+"
    r"([a-zA-Z0-9]+(?:[-_][a-zA-Z0-9]+)?)\b",
    re.IGNORECASE,
)
_ACTIVE = re.compile(
    r"\b(?:masih\s+(?:aktif|berjalan|dikerjakan|dikembangkan)|"
    r"sedang\s+(?:aktif|dikerjakan|berjalan|dikembangkan)|"
    r"belum\s+(?:selesai|rampung))\b", re.IGNORECASE,
)
_DONE = re.compile(
    r"\b(?:sudah\s+(?:selesai|rampung)|"
    r"telah\s+(?:selesai|rampung)|"
    r"proyek\s+(?:selesai|rampung)|"
    r"projek\s+(?:selesai|rampung))\b", re.IGNORECASE,
)
_NEG_PREF = re.compile(
    r"\b(?:(?:tidak|tak|nggak|enggak|gak|ga)\s+"
    r"(?:lagi\s+)?(?:suka|menyukai)|"
    r"berhenti\s+(?:suka|menyukai)|"
    r"tidak\s+lagi\s+(?:suka|menyukai)|"
    r"bukan\s+(?:penggemar|fans))\b", re.IGNORECASE,
)
_POS_PREF = re.compile(r"\b(?:suka|menyukai)\b", re.IGNORECASE)


def _name_spans(text: str) -> set[str]:
    """Extract a small set of explicit proper-name labels, not raw nouns."""
    spans = set()
    for match in _PROPER_SPAN.finditer(text):
        # Titles can be adjacent to the memory body. Split at generic
        # words (e.g. "Aurora Proyek Aurora") instead of swallowing a
        # legitimate entity inside one long regex match.
        segment: list[str] = []
        for token in match.group().split() + [""]:
            if token and token.casefold() not in _IGNORE_NAME_WORDS:
                segment.append(token)
                continue
            if segment and any(len(t) > 3 for t in segment):
                spans.add(" ".join(segment).casefold())
            segment = []
    return spans


def _has_phrase(text: str, phrase: str) -> bool:
    return re.search(
        r"(?<!\w)" + re.escape(phrase) + r"(?!\w)",
        text.casefold(),
    ) is not None


def _shared_named_subject(first: _Evidence, second: _Evidence) -> bool:
    # A curated title is a label, not a verified statement; it is only
    # allowed to improve entity matching, never to establish fact polarity.
    first_label = first.title + " " + first.text
    second_label = second.title + " " + second.text
    first_names = _name_spans(first_label)
    second_names = _name_spans(second_label)
    if first_names and second_names:
        # Complete, explicit entities have to agree. A common prefix alone
        # ("Orion" in "Orion East" and "Orion West") is not evidence
        # that the statements refer to the same project.
        return bool(first_names & second_names)
    # A lower-case legacy fact may not expose a capitalized name at all,
    # whereas a curated title does. Preserve that conservative fallback,
    # but only when one side has no recognized proper-name candidate.
    return any(
        _has_phrase(first_label, name) and _has_phrase(second_label, name)
        for name in (first_names | second_names)
    )


def _status(value: str, category: str) -> str | None:
    """Return current-scope polarity or abstain; no time inference."""
    past = bool(_PAST.search(value))
    # Both a past reference and a present reference, or an unqualified
    # past statement, require temporal reasoning outside this detector.
    if past:
        return None
    if category == "project":
        active = bool(_ACTIVE.search(value))
        done = bool(_DONE.search(value))
        if active == done:
            return None
        return "active" if active else "done"
    if category == "preference":
        negative = bool(_NEG_PREF.search(value))
        positive = bool(_POS_PREF.search(value)) and not negative
        if negative == positive:
            return None
        return "dislike" if negative else "like"
    return None


def _different_stage(first: str, second: str) -> bool:
    phases_a = {token.casefold() for token in _STAGE.findall(first)}
    phases_b = {token.casefold() for token in _STAGE.findall(second)}
    # If either statement is explicitly stage-scoped and the other is
    # not, don't assume it describes the same project phase.
    return bool(phases_a or phases_b) and phases_a != phases_b


def _possible_conflict(first: _Evidence, second: _Evidence) -> bool:
    if first.category != second.category or first.category not in {"project", "preference"}:
        return False
    if not _shared_named_subject(first, second):
        return False
    if first.category == "project" and _different_stage(first.text, second.text):
        return False
    first_status = _status(first.text, first.category)
    second_status = _status(second.text, second.category)
    return (
        first_status is not None
        and second_status is not None
        and first_status != second_status
    )


def inspect_local_memory_v2(
    question: str,
    selected_snippets: list[str],
    history: list[dict] | tuple[dict, ...] = (),
    *,
    memory_budget: int = 900,
):
    """Inspect ONLY already-selected local snippets; return counts only.

    The NE1E.1 shadow remains available as the frozen comparison baseline.
    Nothing in this function affects model input, direct recall or SQLite.
    """
    baseline = inspect_local_memory(
        question, selected_snippets, history, memory_budget=memory_budget,
    )
    parsed = tuple(
        item for item in (
            _parse_snippet(raw) for raw in selected_snippets[:_MAX_CANDIDATES]
        )
        if item is not None
    )
    possible_conflicts = sum(
        _possible_conflict(left, right)
        for index, left in enumerate(parsed)
        for right in parsed[index + 1:]
    )
    return replace(baseline, possible_conflicts=possible_conflicts)
