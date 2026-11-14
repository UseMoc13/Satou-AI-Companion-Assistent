"""S10.5-C: conservative recognition of ungrounded screen requests from STT.

No correction, LLM, speech or screen I/O. A voice transcript can describe
where to search without clearly identifying the literal OCR/UI label.
In opt-in mode ask for user F7 edit instead of letting Qwen guess. This is
NOT a calibrated speech confidence score and never supplies authorization.
"""
from __future__ import annotations

import re

from satou.tools.local_screen_intent import explicit_user_label
from satou.tools.natural_screen_intent import natural_screen_query
from satou.tools.structured_router_s10 import route_candidate


def needs_screen_target_review(text: object, *, allow_followup: bool = False) -> bool:
    """True only for permitted screen intent lacking a grounded label.

    Explicit S10.5 followups use the expiring context gate separately.
    General chat, ambiguous text without screen intent and compound
    requests are not reclassified into tools by this function.
    """
    if type(text) is not str:
        return False
    if route_candidate(text, allow_followup=allow_followup) != "screen":
        return False
    return natural_screen_query(text) is None and explicit_user_label(text) is None


def target_named_in_transcript(text: object, target: object) -> bool:
    """Second guard against a proposed target absent from confirmed words.

    Whole-word (or whole-phrase) matching, not a fuzzy similarity guess.
    A typed TARGET and typed YA remain required for every real screen read.
    """
    if type(text) is not str or type(target) is not str:
        return False
    query = " ".join(target.split())
    if not 2 <= len(query) <= 80 or len(text) > 3000:
        return False
    return bool(re.search(
        r"(?<!\w)" + re.escape(query) + r"(?!\w)",
        " ".join(text.split()), re.IGNORECASE,
    ))
