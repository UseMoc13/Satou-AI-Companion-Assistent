"""v5.16 phase 2.2 — conservative attribute-level claim quality guard.

Model assertions are NEVER evidence. This module splits only one tightly
recognized game/developer/year construction into separate, *individually
UNVERIFIED* statements. Any unfamiliar relative-clause construction is
withheld instead of being silently treated as one supported claim.

No LLM, web, file, history, database writes or tool execution.
"""
from __future__ import annotations

import re

from satou.research.answer_candidates import (
    CandidatePreview, MAX_CANDIDATES, extract_answer_candidates,
)

# Full match for exactly one explicit named game/title and one explicitly
# named developer. We intentionally do NOT infer what title a pronoun means:
# such resolution must already pass Phase 2.1 in the SAME answer.
_TITLE = r"[A-Z][A-Za-z0-9_-]{2,}(?:\s+[A-Z][A-Za-z0-9_-]{2,}){0,3}"
_MAKER = r"(?:Team|Studio)\s+[A-Z][A-Za-z0-9_-]{2,}(?:\s+[A-Z][A-Za-z0-9_-]{2,}){0,2}"
_DEV_YEAR = re.compile(
    rf"^(?P<title>{_TITLE})\s+dikembangkan\s+oleh\s+"
    rf"(?P<maker>{_MAKER})\s+pada\s+tahun\s+"
    r"(?P<year>(?:18|19|20)\d{2})$",
    re.ASCII,
)
# The description ("sebuah game platformer", "game indie platformer")
# is NOT automatically turned into a factual candidate: without
# an independent evidence anchor, holding it is safer.
_DESCRIPTION_DEV_YEAR = re.compile(
    rf"^(?P<title>{_TITLE})\s+"
    r"(?:adalah|merupakan)\s+"
    r"(?:sebuah\s+|suatu\s+)?"
    r"(?:game|permainan)\s+"
    r"[a-zA-Z]+(?:\s+[a-zA-Z]+){0,3}\s+"
    r"yang\s+dikembangkan\s+oleh\s+"
    rf"(?P<maker>{_MAKER})\s+pada\s+tahun\s+"
    r"(?P<year>(?:18|19|20)\d{2})$",
    re.ASCII,
)
# Any other similar relative developer-year claim is too complicated to
# pass through as one putatively supported fact. Hold entire candidate.
_AMBIGUOUS_DEV_RELATION = re.compile(
    r"\b(?:yang\s+(?:dikembangkan|dibuat|didirikan)\s+oleh|"
    r"(?:dikembangkan|dibuat|didirikan)\s+oleh)\b"
    r".{0,130}\b(?:18|19|20)\d{2}\b",
    re.IGNORECASE | re.ASCII,
)
_DATED_RELATIVE = re.compile(
    r"\byang\s+(?:dirilis|diluncurkan|dibuat|dikembangkan|"
    r"didirikan|diperkenalkan|tersedia)\b",
    re.IGNORECASE | re.ASCII,
)


def is_atomic_developer_identity(value: str) -> bool:
    """Allow exactly one named game-to-maker relation without year.

    This is NOT general-purpose entity extraction. Every candidate still
    passes privacy and question/hedge/opinion checks elsewhere.
    """
    if type(value) is not str:
        return False
    match = re.fullmatch(
        rf"(?P<title>{_TITLE})\s+dikembangkan\s+oleh\s+{_MAKER}",
        value, flags=re.ASCII
    )
    if match is None:
        return False
    return match.group("title").casefold() not in {
        "permainan", "game", "proyek", "produk", "project",
        "studio", "team", "tim", "this", "the",
    }


def _split_known_developer_year(candidate: str) -> tuple[str, ...] | None:
    """Strictly preserve two facts entailed by the literal source sentence.

    'Developed by X in year Y' entails:
      a) developed by X (identity)
      b) developed in Y (date)
    The classification phrase is WITHHELD, not magically verified.
    """
    match = _DESCRIPTION_DEV_YEAR.fullmatch(candidate)
    if match is None:
        match = _DEV_YEAR.fullmatch(candidate)
    if match is None:
        return None
    subject, maker, year = match.group("title", "maker", "year")
    return (
        f"{subject} dikembangkan oleh {maker}",
        f"{subject} dikembangkan pada tahun {year}",
    )


def atomic_guard_preview(
    original: CandidatePreview | None,
) -> CandidatePreview | None:
    """Replace known compound model claims by individually checked facets.

    Never reconstructs information from another message or inferred
    evidence. All output stays bounded, local and in ephemeral RAM.
    """
    if original is None:
        return None
    if not original.grounding_mode:
        # This extra guard is only a follow-up to Phase 2.1 grounding.
        return original
    results: list[str] = []
    fingerprints: set[str] = set()
    withheld = 0
    split_count = 0
    omitted = original.omitted

    for text in original.candidates:
        if type(text) is not str:
            withheld += 1
            continue
        if _AMBIGUOUS_DEV_RELATION.search(text) or _DATED_RELATIVE.search(text):
            facets = _split_known_developer_year(text)
            if facets is None:
                withheld += 1
                continue
            split_count += 1
            # A maker identity has no date anchor; it is allowed ONLY via
            # the narrowly validated maker relation, not general prose.
            if not is_atomic_developer_identity(facets[0]):
                withheld += 2
                continue
            pieces = facets
        else:
            pieces = (text,)
        for piece in pieces:
            # Even synthetically separated identities pass the SAME
            # privacy, control-character, question and opinion gate as
            # normal candidates; only their time-anchor rule differs.
            result = extract_answer_candidates(
                piece, original.origin,
                allow_atomic_developer_identity=True,
            )
            checked = result is not None and result.candidates == (piece,)
            if not checked:
                withheld += 1
                continue
            key = piece.casefold()
            if key in fingerprints:
                continue
            fingerprints.add(key)
            if len(results) < MAX_CANDIDATES:
                results.append(piece)
            else:
                omitted += 1
    return CandidatePreview(
        origin=original.origin,
        candidates=tuple(results),
        omitted=omitted,
        checked_statements=original.checked_statements,
        grounding_mode=True,
        held=original.held + withheld,
        resolved=original.resolved,
        decomposed=original.decomposed,
        atomic_guard_mode=True,
        atomic_splits=split_count,
        atomic_withheld=withheld,
    )
