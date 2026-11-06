"""Deterministic, read-only answers to direct companion memory questions.

A small local model can misinterpret "user.name: William" as its own name.
This module therefore formats *only explicitly stored facts* for a few
strictly matched questions. Normal conversation still goes to the LLM.
"""
from __future__ import annotations

import re

from satou.memory.store import MemoryStore


def _clean(text: str) -> str:
    text = " ".join(text.casefold().split())
    return re.sub(r"[?!.]+$", "", text).strip()


def memory_recall_reply(text: str, store: MemoryStore, assistant_name: str = "Satou") -> str | None:
    """Return a factual answer, or None when the question is not explicit recall."""
    query = _clean(text)
    user_name = {
        "siapa nama saya", "siapa nama aku", "siapa namaku",
        "nama saya siapa", "nama aku siapa", "namaku siapa",
        "kamu tahu nama saya", "kamu ingat nama saya",
    }
    assistant_name_questions = {
        "siapa nama kamu", "siapa namamu", "nama kamu siapa",
        "namamu siapa", "siapa nama satou",
    }
    user_profile = {
        "apa yang kamu ingat tentang saya", "apa yang kamu ingat tentang aku",
        "apa yang kamu tahu tentang saya", "apa yang kamu ketahui tentang saya",
        "apa yang kau ingat tentang saya", "kamu ingat apa tentang saya",
        "apa saja yang kamu ingat tentang saya",
        "apa yang kamu ingat dengan saya",
        "apa yang kamu ingat dengan aku",
    }
    user_likes = {
        "saya suka apa", "aku suka apa", "apa yang saya suka",
        "apa yang aku suka", "kamu ingat saya suka apa",
        "apa kesukaan saya",
    }
    user_projects = {
        "proyek apa yang sedang saya kerjakan",
        "project apa yang sedang saya kerjakan",
        "apa proyek saya", "apa project saya",
        "saya sedang mengerjakan proyek apa",
    }
    if query not in user_name | assistant_name_questions | user_profile | user_likes | user_projects:
        return None

    rows = store.list_facts()
    user = [(key, value) for _, owner, key, value in rows if owner == "user"]
    assistant = [(key, value) for _, owner, key, value in rows if owner == "assistant"]

    if query in user_name:
        names = [value for key, value in user if key == "name"]
        return f"Nama kamu {names[-1]}." if names else (
            "Aku belum menyimpan namamu. Kamu bisa menyimpannya dengan /remember-fact Nama saya ..."
        )
    if query in assistant_name_questions:
        names = [value for key, value in assistant if key == "name"]
        return f"Namaku {names[-1] if names else assistant_name}."

    if query in user_likes:
        values = [value for key, value in user if key == "likes"]
        if not values:
            return "Aku belum menyimpan informasi tentang hal yang kamu sukai."
        return "Yang kamu suka menurut memori tersimpan: " + "; ".join(values) + "."

    if query in user_projects:
        values = [value for key, value in user if key == "project"]
        if not values:
            return "Aku belum menyimpan informasi tentang proyek yang kamu kerjakan."
        return "Proyek yang kamu kerjakan menurut memori tersimpan: " + "; ".join(values) + "."

    if not user:
        return "Aku belum memiliki fakta tentang kamu dalam memori companion."
    descriptions = {
        "name": "Nama", "likes": "Kesukaan",
        "project": "Proyek", "other": "Catatan",
    }
    facts = [f"{descriptions.get(key, key)}: {value}" for key, value in user]
    return "Ini yang tersimpan tentang kamu: " + "; ".join(facts) + "."
