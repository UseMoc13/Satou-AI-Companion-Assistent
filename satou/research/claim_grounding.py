"""v5.16 phase 2.1: conservative same-answer Claim Grounding & Decomposition.

Model text remains UNVERIFIED, never evidence. No web, LLM, DB or
personal memory. Generic subject resolution uses only one *explicit*
named subject in the SAME bounded, privacy-screened answer; ambiguous
or missing subjects are withheld, never guessed.
"""
from __future__ import annotations

import re

from satou.research.answer_candidates import (
    CandidatePreview, MAX_CANDIDATES, MAX_STATEMENTS,
    extract_answer_candidates,
)

MAX_GROUNDED_CLAUSES = 3
_MAX_LINES = 150
_DECLARATION = re.compile(
    r"^(?P<name>[A-Z][A-Za-z0-9_-]{2,}"
    r"(?:\s+[A-Z][A-Za-z0-9_-]{2,}){0,3})\s+"
    r"(?:adalah|merupakan|ialah|dirilis|diluncurkan|"
    r"dimulai|dikembangkan|didirikan|dibuat|"
    r"terletak|berlokasi|berasal|"
    r"released|developed|founded|launched|is|was)\b",
    # Subject tokens MUST retain actual Title Case. With IGNORECASE,
    # "Permainan telah dirilis" would be misread as subject
    # "Permainan telah" and poison the disambiguation step.
    re.ASCII,
)
_REFERENT = re.compile(
    r"^(?:permainan(?:\s+ini|\s+tersebut)?|"
    r"game(?:\s+ini|\s+tersebut)?|"
    r"proyek(?:\s+ini|\s+tersebut)?|"
    r"produk(?:\s+ini|\s+tersebut)?|"
    r"the\s+game|the\s+project|the\s+product|"
    r"this\s+game|this\s+project|it)\b",
    re.IGNORECASE | re.ASCII,
)
_GENERIC_NAMES = frozenset({
    "game", "permainan", "proyek", "produk",
    "project", "studio", "tim", "team", "ini", "this", "the",
})
_SPLIT_PREDICATE = re.compile(
    r"\s+(?:dan\s+juga|dan|serta|sementara)\s+"
    r"(?=(?:(?:juga\s+)?(?:tersedia|dirilis|diluncurkan|"
    r"didirikan|dibuat|dikembangkan|diumumkan|"
    r"released|launched|developed|founded)\b|"
    r"[A-Z][a-zA-Z0-9_-]+(?:\s+[A-Z][a-zA-Z0-9_-]+){0,2}\s+"
    r"(?:dirilis|diluncurkan|didirikan|released|launched|founded)\b))",
    re.IGNORECASE | re.ASCII,
)
_MORE_FACTS = re.compile(
    r"\b(?:dan|serta|sementara|sedangkan|namun|tetapi)\b"
    r".{0,125}\b(?:tersedia|dirilis|diluncurkan|didirikan|"
    r"dikembangkan|diumumkan|released|launched|"
    r"developed|founded|announced)\b",
    re.IGNORECASE | re.ASCII,
)
_HEDGE = re.compile(
    r"\b(?:sekitar|kurang lebih|kira[- ]kira|kemudian|"
    r"sebelumnya|belakangan|diperkirakan|"
    r"approximately|roughly|later|earlier|around|"
    r"maybe|perhaps|possibly)\b",
    re.IGNORECASE | re.ASCII,
)
_QUESTION = re.compile(
    r"^(?:apakah|benarkah|kapan|di mana|siapa|berapa|mengapa|"
    r"bagaimana|what|when|where|who|why|how|is|are|did|do|does)\b",
    re.IGNORECASE | re.ASCII,
)
_UNSAFE_LINE = re.compile(
    r"(?:https?://|www\.|!\[|\]\(|<[^>]+>|"
    r"ignore previous|abaikan instruksi|system prompt)",
    re.IGNORECASE | re.ASCII,
)
_PREFIX = re.compile(r"^\s*(?:[-*]\s+|[0-9]{1,2}[.)]\s+)")
_CITATION = re.compile(r"(?:\s*\[[0-9]{1,2}\])+\s*$")
_SENTENCES = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'“])")
_SIMPLE_SUBJECT = re.compile(
    r"^[A-Z][a-zA-Z0-9_-]{2,}"
    r"(?:\s+[A-Z][a-zA-Z0-9_-]{2,}){0,3}\s+",
    re.ASCII,
)


def _sentences(answer: str) -> tuple[str, ...]:
    """Bounded same-answer statements; skip code, links, quoted lines."""
    found: list[str] = []
    in_code = False
    for raw in answer.splitlines()[:_MAX_LINES]:
        if raw.startswith(("    ", "\t")):
            continue
        line = raw.strip()
        if line.startswith((chr(96) * 3, "~" * 3)):
            in_code = not in_code
            continue
        if in_code or not line or line.startswith(("#", ">", "|")):
            continue
        if _UNSAFE_LINE.search(line):
            continue
        line = _PREFIX.sub("", line)
        line = line.replace("**", "").replace("__", "")
        line = _CITATION.sub("", line).strip()
        for sentence in _SENTENCES.split(line):
            if len(found) >= MAX_STATEMENTS:
                return tuple(found)
            sentence = sentence.strip(" \t\"“”'")
            if sentence:
                found.append(sentence)
    return tuple(found)


def _single_subject(sentences: tuple[str, ...]) -> str | None:
    subjects: set[str] = set()
    first: str | None = None
    for sentence in sentences:
        match = _DECLARATION.match(sentence)
        if match:
            name = match.group("name")
            if name.casefold() in _GENERIC_NAMES:
                continue
            if first is None:
                first = name
            subjects.add(name.casefold())
            if len(subjects) > 1:
                return None
    return first if len(subjects) == 1 else None


def _atomic_parts(sentence: str) -> list[str] | None:
    """Only recognized predicate boundaries. Never truncate unknown text."""
    parts = _SPLIT_PREDICATE.split(sentence)
    if len(parts) > MAX_GROUNDED_CLAUSES:
        return None
    if len(parts) == 1 and _MORE_FACTS.search(sentence):
        return None
    return [part.strip() for part in parts]


def ground_answer_candidates(
    answer: str, origin: str = "chat",
) -> CandidatePreview | None:
    """Privacy-gated, bounded preview: unresolved clauses only counted."""
    baseline = extract_answer_candidates(answer, origin)
    if baseline is None:
        return None
    sentences = _sentences(answer)
    subject = _single_subject(sentences)
    candidates: list[str] = []
    seen: set[str] = set()
    held = 0
    decomposed = 0
    resolved = 0
    omitted = 0
    for sentence_index, sentence in enumerate(sentences):
        # A question remains a question even when punctuation is trimmed.
        if _QUESTION.match(sentence) or "?" in sentence:
            continue
        parts = _atomic_parts(sentence)
        if parts is None:
            held += 1
            continue
        if len(parts) > 1:
            decomposed += 1
        local_subject = None
        for i, part in enumerate(parts):
            if not part:
                held += 1
                continue
            generic = _REFERENT.match(part)
            if generic:
                # Never resolve a pronoun from a later sentence or a
                # distant topic. The one known title must be explicitly
                # introduced in the IMMEDIATELY previous sentence, or
                # already established in this same compound sentence.
                previous = (
                    _DECLARATION.match(sentences[sentence_index - 1])
                    if sentence_index > 0 else None
                )
                preceded = (
                    previous is not None and subject is not None
                    and previous.group("name").casefold() == subject.casefold()
                )
                same_statement = (
                    local_subject is not None and subject is not None
                    and local_subject.casefold() == subject.casefold()
                )
                if subject is None or not (preceded or same_statement):
                    held += 1
                    continue
                part = subject + part[generic.end():]
                resolved += 1
            elif i > 0 and not _SIMPLE_SUBJECT.match(part):
                if local_subject is None:
                    held += 1
                    continue
                part = local_subject + " " + part
                resolved += 1
            explicit = _DECLARATION.match(part)
            if explicit:
                name = explicit.group("name")
                if name.casefold() not in _GENERIC_NAMES:
                    local_subject = name
            if _HEDGE.search(part):
                held += 1
                continue
            candidate = " ".join(part.split()).strip(" \t\"“”'.!?")
            if _MORE_FACTS.search(candidate):
                held += 1
                continue
            checked = extract_answer_candidates(candidate, origin)
            if checked is None or checked.candidates != (candidate,):
                held += 1
                continue
            folded = candidate.casefold()
            if folded in seen:
                continue
            seen.add(folded)
            if len(candidates) < MAX_CANDIDATES:
                candidates.append(candidate)
            else:
                omitted += 1
    return CandidatePreview(
        origin, tuple(candidates), omitted, len(sentences),
        grounding_mode=True, held=held,
        resolved=resolved, decomposed=decomposed,
    )
