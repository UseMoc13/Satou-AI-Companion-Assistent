"""H39-B3.27e: explicit A/B/C persona comparison for opt-in Groq typed chat.

The variants change only public style prompts and bounded consented chat history.
They cannot change HTTP consent, privacy classification, tool permissions,
memory sources, character identity, model, or request parameters.
"""
from __future__ import annotations

import json

from satou.core.dialogue_tone_h39ne1c import CAPRI_VOICE

CURRENT = "current"
CHARACTER_FIRST = "character-first"
CONTEXT_AWARE = "context-aware"
VARIANTS = (CURRENT, CHARACTER_FIRST, CONTEXT_AWARE)
_LABELS = {
    "a": CURRENT, "current": CURRENT,
    "b": CHARACTER_FIRST, "character-first": CHARACTER_FIRST,
    "c": CONTEXT_AWARE, "context-aware": CONTEXT_AWARE,
}

# Strictly fixed public styles for the alternative variants.
_SATOU_BASE = (
    "Kamu Satou, companion desktop Indonesia; tenang, hangat, "
    "peka pada detail, tidak terlalu formal. "
    "Balas secara relevan, jangan mengarang informasi atau akses alat. "
)
_CONTINUITY = (
    " Perhatikan alur pesan terakhir yang tersedia. "
    "Lanjutkan topik relevan tanpa mengarang latar pengguna."
)


def normalize_variant(value: str) -> str:
    if type(value) is not str:
        raise ValueError("Unknown Groq persona A/B/C variant")
    variant = _LABELS.get(value.strip().lower())
    if variant is None:
        raise ValueError("Unknown Groq persona A/B/C variant")
    return variant


def persona_for(variant: str, character_id: str, *,
                latest_text: str = "", previous_assistant: str = "",
                previous_user: str = "", dialogue_tone: str = "normal") -> str:
    variant = normalize_variant(variant)
    if character_id not in ("satou", "capri"):
        raise ValueError("Unknown managed character")
    from satou.core.dialogue_tone_h39ne1c import normalize_tone, public_tone_policy
    if variant == CURRENT:
        from satou.core.groq_dialogue_grounding_h39 import public_chat_persona
        return public_chat_persona(
            character_id, latest_text=latest_text,
            previous_assistant=previous_assistant,
            previous_user=previous_user,
            dialogue_tone=dialogue_tone,
        )
    if character_id == "capri":
        tone = normalize_tone(dialogue_tone)
        tone_hint = {
            "formal": "Sopan dan profesional.",
            "normal": "Akrab, natural, dan lugas.",
            "santai": "Kasual; slang ringan bila cocok.",
            "tegas": "Tegas tanpa merendahkan.",
            "playful": "Jahil dan ceria tanpa menghina.",
            "sarkastis": "Humor kering secukupnya, jangan kasar.",
        }[tone]
        base = "Kamu Capri, companion Indonesia: jahil, lugas, hangat, sedikit nakal. "
        text = (base + tone_hint + " Jangan asal setuju; kritik dengan alasan, "
                "akui bila benar. Jangan mengarang akses atau aktivitas.")
    else:
        text = _SATOU_BASE + public_tone_policy(dialogue_tone)
    pacing = ""
    if character_id == "capri":
        from satou.core.capri_conversation_pacing_h39ne1f4 import public_compact_hint
        from satou.core.social_turn_policy_h39 import (
            capri_review_hint, capri_reply_variation_hint,
        )
        pacing = (public_compact_hint(latest_text, previous_user=previous_user,
                                      dialogue_tone=dialogue_tone)
                  or capri_review_hint(latest_text))
        variation = capri_reply_variation_hint(previous_assistant)
        if (pacing and variation
                and len(text) + len(pacing) + len(variation) + 2 > 550):
            from satou.core.social_turn_policy_h39 import CAPRI_CLAIM_COMPACT_HINT
            if "Jangan menganggap klaim benar" in pacing:
                pacing = CAPRI_CLAIM_COMPACT_HINT
    else:
        variation = ""
    if variant == CONTEXT_AWARE:
        # A shortened public continuity rule leaves enough budget for a
        # more relevant one-turn Capri cue. No history text enters this rule.
        text += (" Ingat alur chat sebelumnya." if pacing else _CONTINUITY)
    if pacing:
        text += " " + pacing
    if variation and len(text) + len(variation) + 1 <= 550:
        text += " " + variation
    if not 0 < len(text) <= 550:
        raise ValueError("Public Groq persona too long")
    return text


def history_message_cap(variant: str) -> int:
    """A/B retain 2 consented pairs; C retains at most 3 consented pairs."""
    return 6 if normalize_variant(variant) == CONTEXT_AWARE else 4


def compose_cloud_messages(variant: str, character_id: str,
                           text: str, history: list[dict], *,
                           dialogue_tone: str = "normal") -> list[dict]:
    """One role-separated payload, without access to local Assistant history.

    A 'context-aware' does not summarize unseen user context: it passes only
    previous messages previously consented to Groq, bounded by 3 pairs.
    Trim complete oldest pairs if the UTF-8 request would exceed budget.
    """
    variant = normalize_variant(variant)
    if type(text) is not str:
        raise ValueError("Invalid typed prompt")
    if type(history) is not list:
        raise ValueError("Invalid isolated chat history")
    # Validate at this boundary as well as at the final HTTP provider.
    from satou.core.groq_chat_gateway_h39 import cloud_text_allowed
    if not cloud_text_allowed(text):
        raise ValueError("Unsafe current cloud message")
    # Avoid evaluating any user-configured/saved character profile or memory.
    selected = history[-history_message_cap(variant):]
    approved = []
    for i, message in enumerate(selected):
        if (type(message) is not dict
                or set(message) != {"role", "content"}
                or message["role"] != ("user" if i % 2 == 0 else "assistant")
                or type(message["content"]) is not str
                or not 0 < len(message["content"]) <= 550):
            raise ValueError("Untrusted Groq-only dialogue history")
        if (message["role"] == "user"
                and not cloud_text_allowed(message["content"])):
            raise ValueError("Unsafe previous cloud user message")
        approved.append(dict(message))
    previous_assistant = (
        approved[-1]["content"] if approved
        and approved[-1]["role"] == "assistant" else ""
    )
    # Previous USER text comes only from the previously consented Groq-only
    # conversation, never local assistant, device or persistent memory.
    previous_user = (
        approved[-2]["content"] if len(approved) >= 2
        and approved[-2]["role"] == "user" else ""
    )
    prompt = persona_for(
        variant, character_id, latest_text=text,
        previous_assistant=previous_assistant,
        previous_user=previous_user,
        dialogue_tone=dialogue_tone,
    )
    # Retain only complete history pairs and never modify state.history.
    # Re-evaluate whether a previous reply actually survives input trimming;
    # never tell the model to refer to context that was omitted.
    from satou.core.capri_dialogue_focus_c2 import dialogue_focus_hint
    while True:
        focused_prompt = prompt
        if character_id == "capri":
            cue = dialogue_focus_hint(text, has_history=bool(approved))
            if cue:
                short = (
                    "Definisi: topik baru ini saja, 1-2 kalimat."
                    if cue.startswith("Definisi:")
                    else "Tetap pada topik jawaban terakhir; jangan mengarang."
                    if approved else "Rujukan tidak ada: tanya topiknya, jangan menebak."
                )
                for fixed in (cue, short):
                    if len(prompt) + 1 + len(fixed) <= 550:
                        focused_prompt = prompt + " " + fixed
                        break
        messages = ([{"role": "system", "content": focused_prompt}]
                    + approved + [{"role": "user", "content": text}])
        # Provider's complete body adds model/options. Keep conservative
        # headroom below the fixed 5000-byte provider boundary.
        if len(json.dumps(
            messages, ensure_ascii=False, separators=(",", ":"),
        ).encode("utf-8")) <= 4200:
            return messages
        if len(approved) < 2:
            raise ValueError("Cloud input exceeds fixed privacy-safe limit")
        approved = approved[2:]
