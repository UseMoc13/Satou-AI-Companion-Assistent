"""H39-B3.27b: local, deterministic model identity and public style hints.

Only for explicit Groq opt-in CLI chat. Never reads settings secrets,
conversation memory, user profile, screens, camera, files or tool metadata.
"""
from __future__ import annotations

import re

GROQ_MODEL = "openai/gpt-oss-20b"
QWEN_MODEL = "qwen3.5:4b-q4_K_M"

# Keep this intentionally narrow. Generic discussion about AI models should
# still reach the LLM; only requests about the active Satou runtime are local.
_DIRECT_MODEL = (
    re.compile(
        r"^(?:(?:sekarang|saat ini)\s+)?"
        r"(?:kamu|kau|satou|capri)\s+"
        r"(?:(?:sekarang|saat ini|sedang)\s+)?"
        r"(?:menggunakan|memakai|pakai)\s+"
        r"(?:model|llm|backend)\s+(?:apa|yang mana)$",
        re.I,
    ),
    re.compile(
        r"^(?:model|llm|backend)\s+(?:apa|yang mana)\s+"
        r"(?:yang\s+)?(?:kamu|kau|satou|capri)\s+"
        r"(?:gunakan|gunakan sekarang|menggunakan|pakai|memakai)"
        r"(?:\s+sekarang)?$",
        re.I,
    ),
    re.compile(
        r"^(?:(?:sekarang|saat ini)\s+)?"
        r"(?:model|llm|backend)\s+"
        r"(?:yang\s+)?(?:kamu|kau|satou|capri)\s+"
        r"(?:pakai|gunakan|memakai|menggunakan)\s*(?:apa)?$",
        re.I,
    ),
    re.compile(
        r"^(?:model|llm|backend)\s+(?:kamu|kau)\s+(?:apa|yang mana)$", re.I
    ),
    re.compile(
        r"^apa\s+(?:model|llm|backend)\s+(?:yang\s+)?(?:kamu|kau)\s+"
        r"(?:pakai|gunakan|memakai|menggunakan)(?:\s+sekarang)?$", re.I
    ),
)


def asks_current_model(text: str) -> bool:
    if not isinstance(text, str) or not 1 <= len(text) <= 120:
        return False
    normalized = re.sub(r"\s+", " ", text.strip().lower())
    normalized = re.sub(r"[\s?!.,]+$", "", normalized)
    normalized = re.sub(r"^(?:halo|hai|hei)[,!]?\s+", "", normalized)
    return any(pattern.fullmatch(normalized) for pattern in _DIRECT_MODEL)


def locally_grounded_model_reply(text: str, *, character_id: str,
                                 route: str) -> str | None:
    """No network or LLM. Returns none for non-identity requests."""
    if not asks_current_model(text):
        return None
    if character_id not in ("satou", "capri"):
        return None
    if route == "groq":
        return (f"Mode utama chat teksku adalah Groq {GROQ_MODEL}. "
                f"Kalau cloud tidak bisa dipakai atau pesannya perlu tetap lokal, "
                f"aku beralih ke Qwen3.5 4B ({QWEN_MODEL}) melalui Ollama. "
                "Status ini berasal dari aplikasi, bukan tebakan model.")
    if route == "qwen-only":
        return (f"Saat ini chat teksku memakai Qwen3.5 4B ({QWEN_MODEL}) "
                "melalui Ollama lokal. Groq sedang nonaktif. "
                "Status ini berasal dari aplikasi, bukan tebakan model.")
    return None


def public_chat_persona(character_id: str, *, latest_text: str = "",
                        previous_assistant: str = "", previous_user: str = "",
                        dialogue_tone: str = "normal") -> str:
    """Only fixed public instructions. Never concatenate private user text."""
    if character_id not in ("satou", "capri"):
        raise ValueError("Unknown managed character")
    from satou.core.social_turn_policy_h39 import (
        CAPRI_CLAIM_HINT, CAPRI_CLAIM_COMPACT_HINT, capri_review_hint,
        capri_reply_variation_hint, public_turn_hint,
    )
    from satou.core.dialogue_tone_h39ne1c import CAPRI_VOICE, public_tone_policy

    name = "Satou" if character_id == "satou" else "Capri"
    style = (
        "Kalem, hangat, empatik, sederhana; jangan terlalu formal."
        if character_id == "satou" else
        CAPRI_VOICE + " Biasanya jawab fokus 1-3 kalimat."
    )
    base = (
        f"Kamu {name}, AI companion Indonesia. {style} "
        + public_tone_policy(dialogue_tone)
    )
    review = capri_review_hint(latest_text) if character_id == "capri" else ""
    hint = review or public_turn_hint(
        latest_text, character_id=character_id,
        previous_assistant=previous_assistant,
    )
    result = base + (" " + hint if hint else "")
    if character_id == "capri":
        variation = capri_reply_variation_hint(previous_assistant)
        if variation and len(result) + len(variation) + 1 <= 550:
            result += " " + variation
    # Preserve the fixed identity/tone/critical policy. A verbose social
    # cue plus its anti-repetition suffix can overflow before pacing runs.
    if len(result) > 550:
        if review == CAPRI_CLAIM_HINT:
            hint = CAPRI_CLAIM_COMPACT_HINT
        else:
            hint = public_turn_hint(
                latest_text, character_id=character_id,
                previous_assistant=previous_assistant, compact=True,
            )
        result = base + (" " + hint if hint else "")
    if character_id == "capri" and not review:
        from satou.core.capri_conversation_pacing_h39ne1f4 import (
            public_conversation_hint, conversation_mode,
        )
        pacing = public_conversation_hint(
            latest_text, previous_user=previous_user, dialogue_tone=dialogue_tone)
        if pacing:
            candidate = result + " " + pacing
            if len(candidate) <= 550:
                result = candidate
            elif conversation_mode(latest_text, previous_user=previous_user) in (
                    "evaluate_target", "dock_ambiguous",
                    "suggest_after_boredom", "comfort", "celebration",
                    "avatar_activity", "repeat_activity", "more_activity",
                    "dock_enjoyment", "activity_enjoyment", "skeptical"):
                # Never silently lose a high-priority dock/evaluation cue
                # because the six-tone public persona reached 550 chars.
                # Use an independently authored SHORT public instruction.
                from satou.core.capri_conversation_pacing_h39ne1f4 import (
                    public_compact_hint,
                )
                compact = public_compact_hint(
                    latest_text, previous_user=previous_user, dialogue_tone=dialogue_tone)
                if compact and len(result) + len(compact) + 1 <= 550:
                    result += " " + compact
                elif compact and len(base) + len(compact) + 1 <= 550:
                    # The compact cue is more relevant than a generic
                    # social hint, while fixed tone and critical policy stay.
                    result = base + " " + compact
            # For greeting/boredom, the prior specific social instructions
            # already demand 1-2 sentences; don't drop them to save space.
    if len(result) > 550:
        raise ValueError("Public persona exceeds bounded Groq system prompt")
    return result
