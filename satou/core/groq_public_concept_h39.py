"""H39-B3.28b: fixed, public educational concept questions only.

A "public concept" is not an intent classifier decision: it is a canonical,
source-controlled message with known, non-private content. The user's typed
string is used locally to select an exact template; arbitrary input,
device state, OCR, tools, history and memory are NEVER interpolated here.

Only an explicit, trusted terminal command may opt in the runtime route.
This module is pure and cannot initiate a network request or change consent.
"""
from __future__ import annotations

# The catalog is intentionally very small for security review.
_PUBLIC_QUESTIONS = (
    "Apa itu screenshot?",
    "Bagaimana cara kerja kamera?",
    "Apa perbedaan file dan folder?",
    "Apa fungsi kamera?",
)
_CATALOG = {question.casefold(): question for question in _PUBLIC_QUESTIONS}

_PUBLIC_SYSTEM = {
    "satou": (
        "Kamu Satou, AI companion yang hangat dan tenang. "
        "Jawab satu pertanyaan pengetahuan umum bahasa Indonesia secara "
        "akurat, ringkas dan jelas. Tidak ada akses layar, kamera, file, "
        "memori pribadi atau tool. Jangan mengklaim akses perangkat."
    ),
    "capri": (
        "Kamu Capri, AI companion yang ceria dan ringan. "
        "Jawab satu pertanyaan pengetahuan umum bahasa Indonesia secara "
        "akurat, ringkas dan jelas. Tidak ada akses layar, kamera, file, "
        "memori pribadi atau tool. Jangan mengklaim akses perangkat."
    ),
}


def canonical_public_concept(text: str) -> str | None:
    """Resolve an EXACT public template; no user text may be returned."""
    if type(text) is not str or not 1 <= len(text) <= 120:
        return None
    if text != text.strip() or any(ord(ch) < 32 for ch in text):
        return None
    return _CATALOG.get(text.casefold())


def public_concept_count() -> int:
    return len(_PUBLIC_QUESTIONS)


def build_public_concept_messages(character_id: str, text: str) -> list[dict]:
    """Always return source-controlled public text, never caller text."""
    canonical = canonical_public_concept(text)
    if canonical is None or character_id not in _PUBLIC_SYSTEM:
        raise ValueError("Not an approved public concept")
    return [
        {"role": "system", "content": _PUBLIC_SYSTEM[character_id]},
        {"role": "user", "content": canonical},
    ]


def is_exact_public_concept_payload(messages) -> bool:
    """Final HTTP-boundary validation; reject history or custom instructions."""
    if type(messages) is not list or len(messages) != 2:
        return False
    if any(type(m) is not dict or set(m) != {"role", "content"}
           or type(m["content"]) is not str for m in messages):
        return False
    if messages[0]["role"] != "system" or messages[1]["role"] != "user":
        return False
    if messages[0]["content"] not in _PUBLIC_SYSTEM.values():
        return False
    canonical = canonical_public_concept(messages[1]["content"])
    return canonical is not None and messages[1]["content"] == canonical
