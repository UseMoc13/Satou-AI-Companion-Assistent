"""Satou v5: deterministic, privacy-first extraction of a tiny set of facts.

No LLM extraction or automatic ingestion of entire conversations.  Facts
are captured only from clear user statements, never from tool output or
assistant responses.  Ambiguous input simply remains regular chat.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Fact:
    owner: str
    key: str
    value: str


_NAME = re.compile(r"^(?:nama saya|namaku|panggil saya)\s+([\w .'-]{2,50})[.!]?$", re.I)
_LIKE = re.compile(r"^saya (?:suka|menyukai)\s+(.{2,75})[.!]?$", re.I)
_PROJECT = re.compile(r"^saya (?:sedang )?(?:mengerjakan|mengembangkan) (?:proyek|project)\s+(.{2,75})[.!]?$", re.I)
_ASSISTANT = re.compile(r"^(?:nama kamu|namamu) (?:adalah|itu)\s+([\w .'-]{2,50})[.!]?$", re.I)

# Obvious sensitive attributes are never inferred into persistent memory.
_SENSITIVE = re.compile(
    r"\b(password|kata sandi|pin|otp|token|api.?key|nomor kartu|kartu kredit|"
    r"rekening|nik|ktp|npwp|alamat rumah|penyakit|diagnosis|agama|politik|"
    r"orientasi seksual|ras|etnis)\b", re.I
)
_BAD = re.compile(r"\b(?:mungkin|sepertinya|kayaknya|tidak|bukan|jangan|lupa|hapus|"
                  r"apakah|siapa|kenapa|bagaimana)\b", re.I)


def extract_fact(text: str) -> Fact | None:
    """Extract only exact Indonesian first-person patterns; never guesses."""
    text = " ".join(text.strip().split())
    if not text or len(text) > 150 or "?" in text or _SENSITIVE.search(text):
        return None
    for pattern, owner, key in (
        (_NAME, "user", "name"),
        (_LIKE, "user", "likes"),
        (_PROJECT, "user", "project"),
        (_ASSISTANT, "assistant", "name"),
    ):
        m = pattern.fullmatch(text)
        if not m:
            continue
        value = m.group(1).strip(" .,!\t\n")
        if not value or _BAD.search(value) or len(value) < 2:
            return None
        return Fact(owner, key, value)
    return None


def should_auto_remember(text: str) -> bool:
    """Default v5 auto-capture requires a clear positive statement."""
    return extract_fact(text) is not None
