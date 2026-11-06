"""Deterministic read-only arithmetic for very simple Indonesian requests.

Deliberately narrow scope: only standalone binary addition/subtraction/
multiplication expressions with numbers 0..999. No eval, shell, or LLM.
Unrecognized or ambiguous phrases are left to ordinary conversation.
"""
from __future__ import annotations

import re

_UNITS = {
    "nol": 0, "kosong": 0, "satu": 1, "dua": 2, "tiga": 3,
    "empat": 4, "lima": 5, "enam": 6, "tujuh": 7, "delapan": 8,
    "sembilan": 9,
}
_TENS = {"sepuluh": 10, "sebelas": 11}
_OPS = {
    "ditambah": "+", "tambah": "+", "plus": "+",
    "dikurangi": "-", "kurang": "-", "minus": "-",
    "dikali": "*", "kali": "*",
}
_PATTERN = re.compile(
    r"^(?:berapa(?:kah)?\s+|hitung(?:lah)?\s+)?"
    r"(.+?)\s+(ditambah|tambah|plus|dikurangi|kurang|minus|dikali|kali)\s+"
    r"(.+?)[?!.]*$",
    re.IGNORECASE,
)


def parse_number(value: str) -> int | None:
    value = " ".join(value.casefold().split())
    if value.isdecimal() and len(value) <= 3:
        return int(value)
    if value in _UNITS:
        return _UNITS[value]
    if value in _TENS:
        return _TENS[value]
    if value == "seratus":
        return 100
    if value == "sembilan ratus sembilan puluh sembilan":
        return 999
    # "dua puluh", "dua puluh satu", "dua ratus lima puluh"
    parts = value.split()
    if not parts or len(parts) > 5:
        return None
    if "ratus" in parts:
        idx = parts.index("ratus")
        if idx != 1 or parts[0] not in _UNITS or _UNITS[parts[0]] == 0:
            return None
        hundreds = _UNITS[parts[0]] * 100
        if len(parts) == 2:
            return hundreds
        suffix = parse_number(" ".join(parts[2:]))
        return hundreds + suffix if suffix is not None and suffix < 100 else None
    if len(parts) in (2, 3) and parts[0] in _UNITS and _UNITS[parts[0]] > 0 and parts[1] == "puluh":
        total = 10 * _UNITS[parts[0]]
        if len(parts) == 2:
            return total
        return total + _UNITS[parts[2]] if parts[2] in _UNITS and _UNITS[parts[2]] > 0 else None
    if len(parts) == 2 and parts[1] == "belas" and parts[0] in _UNITS and _UNITS[parts[0]] >= 2:
        return 10 + _UNITS[parts[0]]
    return None


def arithmetic_reply(text: str) -> str | None:
    phrase = " ".join(text.casefold().strip().split())
    # Spoken Indonesian often places "berapa?" at the end rather than
    # the beginning: "Satu, tambah dua berapa?". Remove only that exact
    # question suffix and an optional pause comma, not arbitrary wording.
    phrase = re.sub(r"[?!.]+$", "", phrase).strip()
    phrase = re.sub(r"\\s+berapa(?:kah)?$", "", phrase).strip()
    phrase = re.sub(r",\\s*", " ", phrase)
    match = _PATTERN.fullmatch(phrase)
    if not match:
        return None
    left_text, op_text, right_text = match.groups()
    left, right = parse_number(left_text), parse_number(right_text)
    if left is None or right is None:
        return None
    op = _OPS[op_text.casefold()]
    result = left + right if op == "+" else left - right if op == "-" else left * right
    return f"{left} {op} {right} = {result}."
