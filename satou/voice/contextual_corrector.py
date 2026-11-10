"""S3: suggest narrowly scoped transcript corrections; never auto-rewrite speech.

Only exact documented aliases are considered. The user must confirm a
proposed result before it reaches the LLM. Fuzzy matching and AI guessing
are intentionally not enabled for arbitrary microphone input.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

from satou.voice.vocabulary import alias_candidates


@dataclass(frozen=True)
class CorrectionProposal:
    original: str
    proposed: str
    heard: str
    canonical: str
    source: str


def propose_correction(transcript: str, vocabulary: dict[str, Any]) -> CorrectionProposal | None:
    """Return one unambiguous substitution proposal, or None.

    Avoid changing already-correct terms, overlapping matches, multi-alias
    utterances, and excessively long or empty transcripts. Each candidate
    must originate from an explicit local vocabulary alias.
    """
    if not isinstance(transcript, str) or not transcript.strip() or len(transcript) > 500:
        return None

    candidates = alias_candidates(transcript, vocabulary)
    if len(candidates) != 1:
        return None
    candidate = candidates[0]
    heard, canonical = candidate["heard"], candidate["canonical"]
    if heard.casefold() == canonical.casefold():
        return None

    pattern = re.compile(r"(?<!\w)" + re.escape(heard.strip()) + r"(?!\w)", re.IGNORECASE)
    matches = list(pattern.finditer(transcript))
    # A correction must target exactly one mention, never a whole sentence.
    if len(matches) != 1:
        return None

    # Do not propose a second game if its canonical title is already present.
    if re.search(r"(?<!\w)" + re.escape(canonical) + r"(?!\w)", transcript, re.IGNORECASE):
        return None

    match = matches[0]
    proposed = transcript[:match.start()] + canonical + transcript[match.end():]
    if proposed == transcript:
        return None
    return CorrectionProposal(
        original=transcript,
        proposed=proposed,
        heard=transcript[match.start():match.end()],
        canonical=canonical,
        source=candidate["source"],
    )


def proposal_prompt(proposal: CorrectionProposal) -> str:
    """Display both versions without claiming that any correction is certain."""
    original = " ".join(proposal.original.split())[:200]
    proposed = " ".join(proposal.proposed.split())[:200]
    return (
        f'Aku mendengar: "{original}". '
        f'Apakah maksudmu: "{proposed}"? '
        "F8: gunakan usulan, F9: rekam ulang, ESC: batalkan. "
        "Tidak ada perubahan yang dikirim ke AI sebelum dikonfirmasi."
    )
