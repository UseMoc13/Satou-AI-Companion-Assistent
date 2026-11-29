"""H39-B3.27f — non-mutating conversation QA diagnostics for Groq A/B/C.

These heuristics are descriptive, imperfect indicators for human review.
Never rewrite, retry, block, or re-prompt the model. No network, files,
personal memory, private logs, device data or tool permissions are touched.
Only fixed category names are returned or stored; no user text is retained.
"""
from __future__ import annotations

import re

from satou.core.social_turn_policy_h39 import (
    social_reply_review, social_turn_type,
)

_GREETING_SERVICE = re.compile(
    r"\b(?:ada\s+(?:(?:apa|yang)\s+)?(?:bisa|yang\s+bisa)\s+"
    r"(?:aku|saya|ku)?\s*bantu|apa\s+kabar|ada\s+cerita\s+apa"
    r"|ada\s+apa\s+yang\s+bisa)\b", re.I,
)
_BOREDOM_QUESTION = re.compile(
    r"\b(?:topik\s+(?:apa|tertentu)|(?:mau|ingin|pengen)\s+(?:ngobrol|bahas)"
    r"|ngobrol\s+tentang\s+apa|ada\s+cerita\s+seru"
    r"|mau\s+cerita\s+(?:apa|tentang))\b", re.I,
)
_UNSOLICITED_HELP = re.compile(
    r"\b(?:bisa\s+(?:aku|saya)\s+bantu|"
    r"aku\s+bisa\s+(?:membantu|bantu)|"
    r"bisa\s+membantu|ngecek\s+struktur)\b", re.I,
)
_ONE_IDEA = re.compile(r"\b(?:satu|1)\s+ide\b", re.I)
_NUMBERED_ITEM = re.compile(r"(?m)^\s*\d+[.)]\s+\S")


def audit_social_turn(prompt: str, reply: str, *,
                      character_id: str) -> tuple[str, ...]:
    """Return fixed review flags; this is NOT a quality score."""
    flags = list(social_reply_review(
        prompt, reply, character_id=character_id,
    ))
    if type(prompt) is not str or type(reply) is not str:
        return tuple(dict.fromkeys(flags))
    kind = social_turn_type(prompt, character_id=character_id)
    if kind == "greeting" and _GREETING_SERVICE.search(reply):
        flags.append("generic_greeting_question")
    if (kind == "boredom" and "?" in reply
            and _BOREDOM_QUESTION.search(reply)):
        flags.append("generic_topic_question")
    if kind == "shared_news" and _UNSOLICITED_HELP.search(reply):
        flags.append("unsolicited_help_offer")
    if (_ONE_IDEA.search(prompt) and len(prompt) <= 220
            and len(_NUMBERED_ITEM.findall(reply)) >= 2):
        flags.append("multiple_ideas_for_single_request")
    return tuple(dict.fromkeys(flags))


def safe_quality_summary(counts: dict[str, int]) -> str:
    """Only fixed, supported flag IDs/counts; never model or user content."""
    allowed = {
        "generic_followup", "multiple_questions", "topic_menu",
        "missing_name_correction", "invalid_reply",
        "generic_greeting_question", "generic_topic_question",
        "unsolicited_help_offer", "multiple_ideas_for_single_request",
        "invented_self_activity", "idle_followup_question",
        "unreasoned_agreement",
    }
    if type(counts) is not dict:
        return "none"
    pairs = []
    for name in sorted(allowed):
        value = counts.get(name, 0)
        if type(value) is int and 0 < value <= 1000000:
            pairs.append(name + ":" + str(value))
    return ",".join(pairs) if pairs else "none"
