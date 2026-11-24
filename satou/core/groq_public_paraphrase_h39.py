"""H39-B3.28c: guarded Indonesian paraphrases for four PUBLIC concepts.

Not a generalized intent/PII classifier. Match the entire bounded, trusted
terminal string against a narrow source-controlled language grammar and
return ONLY a predetermined public question. Do not mirror source text into
system prompts or HTTP payloads. Unknown/ambiguous strings fail closed.
"""
from __future__ import annotations

import re

from satou.core.groq_public_concept_h39 import canonical_public_concept

_CANONICAL = (
    "Apa itu screenshot?",
    "Bagaimana cara kerja kamera?",
    "Apa perbedaan file dan folder?",
    "Apa fungsi kamera?",
)

# Every regex must fullmatch. No generic words, placeholders, text capture,
# optional suffixes, quoted text, raw user files, or arbitrary interpolation.
_PATTERNS = (
    re.compile(
        r"(?:"
        r"(?:apa\s+(?:itu|pengertian|maksud(?:nya)?)|pengertian)\s+screenshot"
        r"|(?:jelaskan|coba\s+jelaskan|tolong\s+jelaskan|bisa\s+jelaskan)"
        r"\s+(?:apa\s+itu\s+|pengertian\s+)?screenshot"
        r"|screenshot\s+(?:itu\s+)?(?:apa|apa\s+sih|maksudnya\s+apa)"
        r")",
        re.I,
    ),
    re.compile(
        r"(?:"
        r"(?:bagaimana|gimana)\s+cara\s+kerja\s+kamera"
        r"|kamera\s+(?:itu\s+)?(?:bekerja|kerjanya)\s+(?:bagaimana|gimana)"
        r"|(?:jelaskan|coba\s+jelaskan|tolong\s+jelaskan)"
        r"\s+cara\s+kerja\s+kamera"
        r")",
        re.I,
    ),
    re.compile(
        r"(?:"
        r"(?:apa|jelaskan)\s+(?:perbedaan|beda)\s+(?:antara\s+)?"
        r"file\s+(?:dan|dengan)\s+folder"
        r"|file\s+(?:dan|dengan)\s+folder\s+(?:itu\s+)?"
        r"(?:bedanya(?:\s+apa)?|beda\s+apa)"
        r")",
        re.I,
    ),
    re.compile(
        r"(?:"
        r"apa\s+(?:fungsi|kegunaan|manfaat)\s+kamera"
        r"|kamera\s+(?:itu\s+)?fungsinya\s+(?:apa|untuk\s+apa)"
        r"|(?:jelaskan|coba\s+jelaskan|tolong\s+jelaskan)"
        r"\s+fungsi\s+kamera"
        r")",
        re.I,
    ),
)

_ALLOWED_END = ("", "?", ".")


def resolve_public_paraphrase(text: str) -> str | None:
    """Canonical public-only question or None; input NEVER goes to Groq."""
    if type(text) is not str or not 1 <= len(text) <= 140:
        return None
    if text != text.strip() or any(ord(ch) < 32 for ch in text):
        return None
    # Existing exact question remains valid; this function does not widen
    # the provider's allowlist or alter canonical_public_concept.
    canonical = canonical_public_concept(text)
    if canonical is not None:
        return canonical
    for suffix in _ALLOWED_END:
        if suffix and not text.endswith(suffix):
            continue
        body = text[:-len(suffix)] if suffix else text
        if not body or body != body.strip():
            continue
        for regex, public_question in zip(_PATTERNS, _CANONICAL):
            if regex.fullmatch(body):
                return public_question
    return None
