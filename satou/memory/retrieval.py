"""Lightweight, opt-in contextual retrieval of local companion facts.

No embeddings, network calls or LLM-generated SQL. SQLite remains the single
source of truth; the assistant passes selected facts to the chat model.
"""
from __future__ import annotations

import re
from typing import Sequence

from satou.memory.store import MemoryStore

_WORD = re.compile(r"\w+", re.UNICODE)
_STOP = frozenset({
    "apa", "yang", "saya", "aku", "kamu", "kau", "dia", "ini", "itu",
    "dan", "atau", "untuk", "dengan", "tentang", "bisa", "tolong",
    "coba", "dong", "dari", "pada", "saat", "mau", "ingin", "ada",
    "jadi", "kalau", "bagaimana", "berdasarkan", "menurut", "sebuah",
})
# Topic aliases improve recall without claiming to be true semantic vectors.
_ALIASES = {
    "game": {"game", "gim", "gaming", "permainan", "main", "bermain", "videogame"},
    "project": {"project", "proyek", "projek", "pekerjaan", "kerjaan", "tugas"},
    "like": {"suka", "menyukai", "favorit", "kesukaan", "preferensi", "selera"},
    "name": {"nama", "namaku", "namamu", "identitas", "panggilan"},
}
_CANONICAL = {token: key for key, variants in _ALIASES.items() for token in variants}
_FOLLOWUP = frozenset({
    "itu", "tadi", "tersebut", "lainnya", "lanjut", "lagi", "mirip",
})


def _tokens(value: str) -> set[str]:
    return {
        _CANONICAL.get(word, word)
        for word in _WORD.findall(value.casefold())
        if word not in _STOP and len(word) > 2
    }


def contextual_facts(
    store: MemoryStore,
    question: str,
    history: Sequence[dict[str, str]] = (),
    limit: int = 5,
    char_budget: int = 700,
) -> list[str]:
    """Score and select only currently stored facts in a bounded prompt budget.

    Previous user turns are consulted only for short follow-up questions
    containing a reference word. Assistant answers are not used as facts.
    """
    if not 1 <= limit <= 20 or not 50 <= char_budget <= 4000:
        raise ValueError("Invalid retrieval limit or budget")
    words = _tokens(question)
    raw_words = set(_WORD.findall(question.casefold()))
    if len(raw_words) <= 12 and raw_words & _FOLLOWUP:
        for turn in reversed(history[-8:]):
            if turn.get("role") == "user" and turn.get("content", "").strip():
                words |= _tokens(turn["content"])
                break

    question_lower = question.casefold()
    own_name = any(x in question_lower for x in (
        "nama saya", "nama aku", "namaku", "panggil saya", "panggil aku"
    ))
    satou_name = any(x in question_lower for x in (
        "nama kamu", "namamu", "nama satou"
    ))
    profile = any(x in question_lower for x in (
        "ingat tentang saya", "ingat tentang aku",
        "ingat dengan saya", "tahu tentang saya", "ketahui tentang saya",
    ))
    asking_preference = bool(words & {"like", "game"}) and bool(
        words & {"rekomendasi", "rekomendasikan", "saran", "sarankan", "cocok", "like"}
    )
    ranked: list[tuple[int, int, str]] = []
    for ident, owner, key, value in store.list_facts():
        if own_name and owner == "assistant" and key == "name":
            continue
        if satou_name and owner == "user" and key == "name":
            continue
        content_words = _tokens(value)
        overlap = len(words & content_words)
        score = 3 * overlap
        if key == "name":
            if owner == "user" and own_name:
                score += 8
            if owner == "assistant" and satou_name:
                score += 8
        if owner == "user" and profile:
            score += 5
        if owner == "user" and key == "likes" and asking_preference:
            score += 4
        if owner == "user" and key == "project" and "project" in words:
            score += 5
        # A name should not leak into unrelated recommendations simply
        # because a generic pronoun appears in the question.
        if score > 0:
            ranked.append((score, ident, f"{owner}.{key}: {value}"))

    ranked.sort(key=lambda item: (-item[0], item[1]))
    result: list[str] = []
    used = 0
    for _, _, entry in ranked:
        needed = len(entry) + 1
        if used + needed > char_budget:
            continue
        result.append(entry)
        used += needed
        if len(result) >= limit:
            break
    return result
