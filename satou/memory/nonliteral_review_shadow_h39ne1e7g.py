"""H39-NE1E.7G: conservative nonliteral-context review veto, SHADOW ONLY.

Review, not approval: users may discuss roleplay, scenarios, jokes, dreams,
and fictional speech without those phrases becoming permanent personal facts.
First run the unchanged privacy and temporal review gates. Detect only
explicit *qualifying frames*, not bare keywords in a title or subject.

This module deliberately does not edit the 7D policy, V3 classifier,
memory writers, user history, tool permissions, Groq or desktop runtime.
"""
from __future__ import annotations

import re

from satou.memory.semantic_extraction_shadow_h39ne1e7b import ShadowVerdict
from satou.memory.semantic_review_gate_h39ne1e7d import (
    ReviewDecision, review_decision,
)
from satou.memory.classifier_python_subject_shadow_h39ne1e7e import (
    propose_class_only_with_local_model, python_source_claim,
)

# Clausal indicators immediately after a comma. A bare word such as
# "Mimpi", "Drama", "Simulasi" in a title MUST NOT trigger a hold.
_POSTCLAUSE = re.compile(
    r",\s*(?:(?:eits|eh|jujur|btw)\s+)?"
    r"(?:"
    r"(?:cuma|hanya|sekadar|sekedar|ini|itu|padahal|sebenarnya|"
    r"buat|untuk|lagi|sedang|aku|saya|ceritanya|pura[\s-]*pura)"
    r"[\w\s-]{0,36}?\s+)?"
    r"(?:"
    r"bercanda(?:an)?|becanda(?:an)?|gurau|"
    r"simulasi|skenario|roleplay|akting|"
    r"latihan\s+peran|peran\s+karakter|"
    r"ceritanya\s+begitu|adegan\s+(?:drama|film)|"
    r"pura[\s-]*pura|bohong|mengarang"
    r")"
    r"(?:\s+(?:saja|aja|doang|kok|ini|itu|begitu|terus|lainnya|latihan))?"
    r"(?:[.!]?)$",
    re.I,
)

# Restrict scope to explicit suffix frames. Don't match a project/game
# title that merely contains 'mimpi', 'roleplay', or 'cerita'.
_CONTEXT_SUFFIX = re.compile(
    r"(?:"
    r"\s+dalam\s+(?:roleplay|skenario|cerita\s+fiksi|cerita\s+rekaan|"
    r"adegan\s+(?:drama|film)|mimpi|alam\s+mimpi)"
    r"|"
    r"\s+di\s+(?:dunia\s+(?:khayalan(?:ku)?|imajinasi(?:ku)?|khayalanku)"
    r"|dalam\s+mimpi|alam\s+mimpi)"
    r")"
    r"(?:\s+(?:ini|itu|semalam|tadi|saja|doang))?\.?$",
    re.I,
)


def nonliteral_review_decision(text: str) -> ReviewDecision:
    """Triage explicit nonliteral qualifiers; NEVER authorize persistence.

    'eligible' only means this narrow veto did not match. It does NOT
    establish truth, provenance, consent, or memory-writing permission.
    """
    base = review_decision(text)
    if base.reason != "eligible":
        return base
    if _POSTCLAUSE.search(text) or _CONTEXT_SUFFIX.search(text):
        return ReviewDecision("semantic_review_required",
                              "nonliteral_context")
    return base


def propose_nonliteral_gated_python(text: str) -> ShadowVerdict:
    """Read-only Python candidate, protected by original + 7G review gate."""
    gate = nonliteral_review_decision(text)
    if gate.reason != "eligible":
        return ShadowVerdict(gate.reason)
    kind, subject = python_source_claim(text)
    if kind == "none":
        return ShadowVerdict("unsupported_python_template")
    return ShadowVerdict("untrusted_proposal", kind, subject)


def propose_nonliteral_gated_local_v3(
    provider, model: str, text: str,
) -> ShadowVerdict:
    """Only safe-as-judged single claims reach unchanged localhost-only V3."""
    gate = nonliteral_review_decision(text)
    if gate.reason != "eligible":
        return ShadowVerdict(gate.reason)
    return propose_class_only_with_local_model(provider, model, text)
