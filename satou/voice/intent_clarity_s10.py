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


def voice_clarity_status(settings: object) -> str:
    """Explain whether S10.5-C actually runs in this voice session.

    A configured flag alone is not enough: voice routing, structured
    routing and transcript confirmation must all be enabled. This emits
    only feature flags, not environment values, secrets or transcripts.
    """
    if not getattr(settings, "assistant_enabled", True):
        return "[Satou] S10.5-C Clarity Guard: NONAKTIF (mode Assistant mati)."
    if not getattr(settings, "voice_intent_clarity_guard_enabled", False):
        return "[Satou] S10.5-C Clarity Guard: NONAKTIF (opt-in .env)."
    required = (
        ("SATOU_STRUCTURED_TOOL_ROUTER_ENABLED", "structured_tool_router_enabled"),
        ("SATOU_VOICE_STRUCTURED_ROUTER_ENABLED", "voice_structured_router_enabled"),
        ("SATOU_VOICE_CONFIRMATION", "voice_confirmation"),
    )
    missing = [name for name, field in required if not getattr(settings, field, False)]
    if missing:
        return ("[Satou] S10.5-C Clarity Guard: BELUM AKTIF; aktifkan " +
                ", ".join(missing) + " agar review target suara berlaku.")
    return ("[Satou] S10.5-C Clarity Guard: AKTIF. Target layar ambigu "
            "memerlukan koreksi F7/F9; F8 bukan izin tool.")
