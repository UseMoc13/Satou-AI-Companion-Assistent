"""H39-B3.27: explicit-consent typed-chat boundary, isolated from PC tools.

Balanced preview: bounded chat explicitly typed or accepted managed Capri
Mic transcripts under separate owner consent; no raw audio, screen/camera/file,
session logs or arbitrary model/tool output may be uploaded.
The heuristic privacy guard is *not* a guarantee against all personal data.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
import re
from time import monotonic
from threading import RLock

# Owner control and worker completion must not interleave session-history writes.
_GROQ_SESSION_LOCK = RLock()

from satou.providers.groq_preview_h39 import GroqPreviewError

# Block obvious sensitive content and attempts to ask the cloud to ingest
# device state. This is deliberately conservative, not a general PII detector.
_CLOUD_DENY = re.compile(
    r"(?i)(?:"
    r"\b(?:password|passwd|passphrase|api[\s_-]?key|bearer|secret|token|otp|"
    r"nik|nim|ktp|rekening|kartu\s+kredit|nomor\s+(?:telepon|hp)|"
    r"alamat\s+rumah|dokumen|screenshot|screen|layar|kamera|camera|"
    r"folder|berkas|file|lampiran|attachment|unggah|upload|"
    r"download|database|rahasia|privat|pribadi)\b"
    r"|gsk_[a-z0-9]+|sk-[a-z0-9_-]+"
    r"|[a-z]:[\\/]|\\\\|/(?:home|users|mnt|etc)/"
    r"|\.env\b|[\w.+-]+@[\w.-]+\.[a-z]{2,}"
    r"|\b\d{8,}\b"
    r")"
)
_LOCAL_URL = "http://127.0.0.1:11434"
_LOCAL_MODEL = "qwen3.5:4b-q4_K_M"


@dataclass
class GroqChatState:
    active: bool = False
    # Every activate/revoke/reset invalidates an in-flight cloud result.
    session_epoch: int = 0
    local_only: bool = False
    history: list[dict] = field(default_factory=list)
    # One complete local-only pair, never passed to cloud composition.
    local_pair: tuple[str, str] | None = field(default=None, repr=False)
    # SHA-256 of last approved memory context; never retains factual text.
    last_memory_consent_digest: str = ""
    cooldown_until: float = 0.0
    last_failure: str = ""
    last_social_flags: tuple[str, ...] = ()
    personality_variant: str = "current"
    last_total_tokens: int | None = None
    qa_reviewed_turns: int = 0
    qa_flag_counts: dict[str, int] = field(default_factory=dict)
    qa_known_token_turns: int = 0
    qa_token_sum: int = 0
    intent_shadow_counts: dict[str, int] = field(default_factory=dict)
    intent_shadow_overblocked_concepts: int = 0
    public_concept_active: bool = False
    public_concept_successes: int = 0
    public_paraphrase_active: bool = False
    public_paraphrase_successes: int = 0
    last_qwen_grounding_flags: tuple[str, ...] = ()
    qwen_grounding_reviews: int = 0


def state(ai) -> GroqChatState:
    existing = getattr(ai, "_groq_chat_h39", None)
    if isinstance(existing, GroqChatState):
        return existing
    new = GroqChatState()
    ai._groq_chat_h39 = new
    return new


def _persona(ai, *, latest_text: str = "",
             previous_assistant: str = "") -> str:
    # Public-only prompt; explicit A/B/C selection does not read local memory.
    from satou.core.groq_personality_ab_h39 import persona_for
    from satou.core.dialogue_tone_h39ne1c import tone_from_settings
    character_id = getattr(ai.settings, "character_id", "")
    return persona_for(
        state(ai).personality_variant, character_id,
        latest_text=latest_text,
        previous_assistant=previous_assistant,
        dialogue_tone=tone_from_settings(ai.settings, character_id),
    )


def _clear_qwen_grounding_qa(current: GroqChatState) -> None:
    current.last_qwen_grounding_flags = ()
    current.qwen_grounding_reviews = 0


def _clear_session_qa(current: GroqChatState) -> None:
    """All QA aggregates are anonymous in-memory counters only."""
    current.qa_reviewed_turns = 0
    current.qa_flag_counts.clear()
    current.qa_known_token_turns = 0
    current.qa_token_sum = 0


def _clear_public_concept(current: GroqChatState) -> None:
    current.public_concept_active = False
    current.public_concept_successes = 0
    current.public_paraphrase_active = False
    current.public_paraphrase_successes = 0


def _clear_intent_shadow(current: GroqChatState) -> None:
    current.intent_shadow_counts.clear()
    current.intent_shadow_overblocked_concepts = 0


def _record_intent_shadow(ai, current: GroqChatState, text: str) -> None:
    # H39-B3.28a never grants cloud access. Purely diagnostic labels;
    # no raw user text, secrets or tool outputs are retained or printed.
    if getattr(ai.settings, "groq_intent_shadow_enabled", False) is not True:
        return
    from satou.core.privacy_intent_shadow_h39 import classify_typed_intent
    category = classify_typed_intent(text, origin="typed_terminal").category
    current.intent_shadow_counts[category] = (
        current.intent_shadow_counts.get(category, 0) + 1
    )
    if category == "conceptual_device_question" and not cloud_text_allowed(text):
        current.intent_shadow_overblocked_concepts += 1


def start(ai) -> str:
    if getattr(ai.settings, "groq_chat_enabled", False) is not True:
        raise ValueError("Set SATOU_GROQ_CHAT_ENABLED=true untuk mengaktifkan preview.")
    if getattr(ai.settings, "character_id", "") not in ("satou", "capri"):
        raise ValueError("Pilih --character satou atau --character capri.")
    from satou.core.dual_model_chat_runtime_h39 import enabled
    if enabled(ai):
        raise ValueError("Matikan /dual-mode off dahulu agar jalur model tidak ambigu.")
    # Do not log keys or send a validation request at session startup.
    import os
    key = os.environ.get("GROQ_API_KEY", "")
    if not key.startswith("gsk_") or len(key) < 16:
        raise ValueError("GROQ_API_KEY belum tersedia atau formatnya tidak sesuai.")
    active = state(ai)
    with _GROQ_SESSION_LOCK:
        active.session_epoch += 1
        active.active = True
        active.local_only = False
        active.history.clear()
        active.local_pair = None
        active.last_memory_consent_digest = ""
        active.cooldown_until = 0.0
        active.last_failure = ""
        active.last_social_flags = ()
        active.personality_variant = "current"
        active.last_total_tokens = None
        _clear_session_qa(active)
        _clear_intent_shadow(active)
        _clear_public_concept(active)
        _clear_qwen_grounding_qa(active)
    return ("Groq chat aktif untuk teks yang kamu ketik. Layar, kamera, file "
            "dan tool tidak dikirim; hanya memori Capri dengan izin per-fakta "
            "dan izin global dapat ditambahkan ke konteks Groq.")


def stop(ai) -> str:
    current = state(ai)
    # After an opt-in Groq session, turning cloud off means Qwen-only for
    # this process, not silently falling back to legacy gemma3:4b.
    with _GROQ_SESSION_LOCK:
        current.local_only = current.active or current.local_only
        current.session_epoch += 1
        current.active = False
        current.history.clear()
        current.local_pair = None
        current.last_memory_consent_digest = ""
        current.cooldown_until = 0.0
        current.last_failure = ""
        current.last_social_flags = ()
        current.personality_variant = "current"
        current.last_total_tokens = None
        _clear_session_qa(current)
        _clear_intent_shadow(current)
        _clear_public_concept(current)
        _clear_qwen_grounding_qa(current)
    return ("Groq nonaktif; Qwen3.5 4B lokal aktif untuk sesi ini."
            if current.local_only else "Groq nonaktif; jalur lama tetap aktif.")


def select_desktop_local(ai) -> str:
    """Owner-clicked Settings Local always selects Qwen, never legacy Gemma.

    Separate from terminal `stop`, whose existing off-without-on semantics
    intentionally preserve the historical legacy route.
    """
    stop(ai)
    with _GROQ_SESSION_LOCK:
        current = state(ai)
        current.local_only = True
    return "Desktop Capri menggunakan Qwen lokal (Ollama)."


def clear_history_after_external_answer(ai) -> None:
    """Clear obsolete Groq-only dialogue after a separately routed tool answer.

    Preserve opt-in, provider/model selection, cooldown, audit counters and
    approved local memory consent. Never import tool data into Groq.
    """
    current = state(ai)
    with _GROQ_SESSION_LOCK:
        if current.history or current.local_pair is not None:
            current.session_epoch += 1  # cancel any overlapping stale worker
            current.history.clear()
            current.local_pair = None


def reset(ai) -> str:
    """Explicitly restore legacy routing; no cloud data survives."""
    current = state(ai)
    with _GROQ_SESSION_LOCK:
        current.session_epoch += 1
        current.active = False
        current.local_only = False
        current.history.clear()
        current.local_pair = None
        current.last_memory_consent_digest = ""
        current.cooldown_until = 0.0
        current.last_failure = ""
        current.last_social_flags = ()
        current.personality_variant = "current"
        current.last_total_tokens = None
        _clear_session_qa(current)
        _clear_intent_shadow(current)
        _clear_public_concept(current)
        _clear_qwen_grounding_qa(current)
    return "Routing kembali ke konfigurasi lama; riwayat cloud dibersihkan."


def cloud_text_allowed(text: str) -> bool:
    if type(text) is not str or not 1 <= len(text) <= 450:
        return False
    if text != text.strip() or text.startswith(("/", "!")):
        return False
    if any(ord(c) < 32 for c in text):
        return False
    return _CLOUD_DENY.search(text) is None


def _bounded_messages(ai, text: str) -> list[dict]:
    session = state(ai)
    from satou.core.groq_personality_ab_h39 import compose_cloud_messages
    # Only this opt-in Groq session is visible, never local Assistant.history
    # or saved SQLite memory. C may retain up to 3 same-consent cloud pairs.
    from satou.core.dialogue_tone_h39ne1c import tone_from_settings
    character_id = getattr(ai.settings, "character_id", "")
    return compose_cloud_messages(
        session.personality_variant, character_id, text, session.history,
        dialogue_tone=tone_from_settings(ai.settings, character_id),
    )


def _local_fallback(ai, text: str, *, cancel=None) -> str:
    from urllib.parse import urlsplit
    from satou.evaluation.natural_dialogue import validate_loopback_url
    actual = urlsplit(validate_loopback_url(ai.local.base_url))
    if actual.scheme != "http" or actual.hostname != "127.0.0.1" or actual.port != 11434:
        raise ValueError("Qwen fallback requires local Ollama at 127.0.0.1:11434")
    # Capri's small local model gets its own instructions independently of
    # the cloud A/B/C selection.
    from satou.core.groq_personality_ab_h39 import persona_for, CURRENT
    from satou.core.qwen_device_grounding_h39 import (
        fixed_device_grounding_hint, needs_device_grounding,
        review_qwen_device_claims,
    )
    from satou.core.dialogue_tone_h39ne1c import qwen_capri_persona, tone_from_settings
    character_id = getattr(ai.settings, "character_id", "")
    local_capri = character_id == "capri"
    tone = tone_from_settings(ai.settings, character_id)
    local_persona = (qwen_capri_persona(text, dialogue_tone=tone) if local_capri else
                     persona_for(CURRENT, character_id, latest_text=text, dialogue_tone=tone))
    current = state(ai)
    from satou.core.capri_dialogue_focus_c2 import is_ambiguous_followup, orphan_followup_reply
    with _GROQ_SESSION_LOCK:
        previous = current.local_pair if local_capri and is_ambiguous_followup(text) else None
        if local_capri:
            if current.history:
                current.session_epoch += 1
            current.history.clear()
            current.local_pair = None
        local_epoch = current.session_epoch
    if cancel is not None and cancel.is_set():
        return ""
    if local_capri:
        orphan = orphan_followup_reply(text, has_history=previous is not None)
        if orphan is not None:
            return orphan
        if previous is not None:
            local_persona += "\nLanjutan: gunakan dialog lokal terakhir; jawaban sebelumnya bukan fakta terverifikasi."
    current.last_qwen_grounding_flags = ()
    active = getattr(ai.settings, "qwen_device_grounding_enabled", False) is True
    hint = fixed_device_grounding_hint(text) if active else ""
    if hint:
        local_persona += " " + hint
    from satou.core.capri_technical_style_h39ne1f5 import (
        technical_delivery, technical_response_flags, safe_technical_flags,
    )
    technical_hint, technical_kind, token_budget = technical_delivery(
        ai.settings, text)
    if technical_hint:
        # Local Ollama ONLY, after strict 127.0.0.1 check. This never
        # touches opt-in Groq messages, history or desktop/tool context.
        local_persona += "\n" + technical_hint
    local_messages = [{"role": "system", "content": local_persona}]
    if previous is not None:
        local_messages.extend(({"role": "user", "content": previous[0]},
                               {"role": "assistant", "content": previous[1]}))
    local_messages.append({"role": "user", "content": text})
    if local_capri and getattr(ai.settings, "supertonic_cuda_python", ""):
        from satou.voice.supertonic_backend import WORKER
        WORKER.release_cuda()
        if cancel is not None and cancel.is_set():
            return ""
    reply = ai.local.chat(_LOCAL_MODEL, local_messages,
        num_ctx=2048, max_tokens=token_budget, keep_alive="10m")
    if technical_hint and getattr(ai.settings, "profile", False) is True:
        # Fixed allowlisted labels, never echo either text or model answer.
        print("[H39-NE1F5] Capri local technical style=" + technical_kind
              + "; qa=" + safe_technical_flags(
                  technical_response_flags(text, reply)))
    if active and needs_device_grounding(text):
        current.qwen_grounding_reviews += 1
        current.last_qwen_grounding_flags = review_qwen_device_claims(
            text, reply,
        )
    if local_capri:
        from satou.core.capri_technical_prose_h39ne1f12 import prose_for_capri_technical_answer
        from satou.core.capri_companion_compact_c1 import compact_companion_reply
        visible = compact_companion_reply(text, prose_for_capri_technical_answer(ai.settings, text, reply))
        with _GROQ_SESSION_LOCK:
            if (current.session_epoch == local_epoch and (current.active or current.local_only)
                    and (cancel is None or not cancel.is_set())
                    and type(text) is str and 1 <= len(text) <= 450
                    and type(visible) is str and 1 <= len(visible.strip()) <= 600):
                current.local_pair = (text, visible)
    return reply


def _local_result(ai, text, backend, cancel=None):
    if backend == "qwen-local-cooldown" and getattr(ai.settings, "profile", False):
        reason = state(ai).last_failure
        if reason not in (
                "rate_limited", "authentication_failed", "model_or_account_forbidden",
                "service_unavailable", "request_failed", "missing_api_key",
                "network_unavailable", "unexpected_status", "response_too_large",
                "invalid_response"):
            reason = "unknown"
        print(f"[Groq] Qwen cooldown; preceding failure={reason}")
    reply = _local_fallback(ai, text) if cancel is None else _local_fallback(ai, text, cancel=cancel)
    return ("", "cancelled") if cancel is not None and cancel.is_set() else (reply, backend)


def managed_mic_route(ai, settings, *, managed: bool) -> str:
    """Routing decision only; existing cloud gateway still validates text."""
    if (managed is not True or getattr(settings, "character_id", "") != "capri"
            or getattr(settings, "companion_enabled", False) is not True):
        return "legacy"
    current = state(ai)
    if current.active:
        return ("groq" if getattr(settings, "groq_voice_transcript_enabled", False) is True
                else "voice_consent_required")
    return "local" if current.local_only else "legacy"


def process_local_only_turn(ai, text: str, *, cancel=None) -> tuple[str, str]:
    """Manual Groq-off route; explicit local recall is handled without a model."""
    if not state(ai).local_only or state(ai).active:
        raise ValueError("Qwen-only session belum aktif")
    if cancel is not None and cancel.is_set():
        return "", "cancelled"
    from satou.memory.capri_memory_recall_mi01 import recall_reply
    recalled=recall_reply(ai,text)
    if recalled is not None:
        clear_history_after_external_answer(ai)
        return recalled,"local-capri-memory"
    from satou.core.groq_dialogue_grounding_h39 import locally_grounded_model_reply
    direct = locally_grounded_model_reply(
        text, character_id=getattr(ai.settings, "character_id", ""),
        route="qwen-only",
    )
    if direct is not None:
        if getattr(ai.settings, "character_id", "") == "capri":
            clear_history_after_external_answer(ai)
        return direct, "local-runtime-status"
    return _local_result(ai, text, "qwen-local-manual", cancel)


def _process_public_concept_turn(ai, current: GroqChatState, text: str,
                                 *, canonical: str | None = None,
                                 concept_cloud=None, now=None) -> tuple[str, str]:
    """One separately approved canonical question, no history or tools."""
    from satou.core.groq_public_concept_h39 import build_public_concept_messages
    messages = build_public_concept_messages(
        getattr(ai.settings, "character_id", ""), canonical or text,
    )
    # Public-only requests must never carry earlier general chat context.
    current.history.clear()
    clock = monotonic() if now is None else now
    if clock < current.cooldown_until:
        return _local_fallback(ai, text), "qwen-local-cooldown"
    try:
        if concept_cloud is None:
            from satou.providers.groq_chat_h39 import groq_chat
            result = groq_chat(messages, public_concept=True)
        else:
            result = concept_cloud(messages)
        if type(result) is not dict:
            raise GroqPreviewError("invalid_response")
        answer = result.get("answer")
        if type(answer) is not str or not answer.strip():
            raise GroqPreviewError("invalid_response")
    except GroqPreviewError as exc:
        current.last_failure = exc.category
        current.history.clear()
        current.last_memory_consent_digest = ""
        current.cooldown_until = clock + (
            60 if exc.category == "rate_limited" else 30
        )
        return _local_fallback(ai, text), "qwen-local-" + exc.category
    # Deliberately do not append canonical question or answer to general
    # Groq history. Keep QA social counters separate from concept usage.
    current.history.clear()
    current.public_concept_successes += 1
    if canonical is not None:
        current.public_paraphrase_successes += 1
    value = result.get("total_tokens")
    current.last_total_tokens = (
        value if type(value) is int and value >= 0 else None
    )
    current.last_failure = ""
    return answer, "groq-public-concept"


def process_typed_turn(ai, text: str, *, cloud=None, now=None,
                       concept_cloud=None, cancel=None,
                       unavailable_reply=None) -> tuple[str, str]:
    """Return (answer, backend). An optional local reply replaces provider-error Qwen fallback."""
    current = state(ai)
    if not current.active:
        if unavailable_reply is not None:
            return "", "cancelled"
        raise ValueError("Groq chat belum aktif")
    epoch = current.session_epoch
    if cancel is not None and cancel.is_set():
        return "", "cancelled"
    from satou.memory.capri_memory_recall_mi01 import recall_reply
    recalled=recall_reply(ai,text)
    if recalled is not None:
        clear_history_after_external_answer(ai)
        return recalled,"local-capri-memory"
    _record_intent_shadow(ai, current, text)
    current.last_social_flags = ()
    current.last_total_tokens = None
    from satou.core.groq_dialogue_grounding_h39 import locally_grounded_model_reply
    direct = locally_grounded_model_reply(
        text, character_id=getattr(ai.settings, "character_id", ""),
        route="groq",
    )
    if direct is not None:
        if getattr(ai.settings, "character_id", "") == "capri":
            clear_history_after_external_answer(ai)
        return direct, "local-runtime-status"
    if getattr(ai.settings, "character_id", "") == "capri":
        from satou.core.capri_dialogue_focus_c2 import is_ambiguous_followup
        with _GROQ_SESSION_LOCK:
            private_followup = current.local_pair is not None and is_ambiguous_followup(text)
            if not private_followup:
                current.local_pair = None
        if private_followup:
            return _local_result(ai, text, "qwen-local-context", cancel)
    if not cloud_text_allowed(text):
        # Only fixed public templates have a narrowly reviewed exception.
        # An ordinary fake transport must not accidentally trigger LIVE HTTP.
        from satou.core.groq_public_concept_h39 import canonical_public_concept
        exact = canonical_public_concept(text)
        flexible = None
        from satou.core.groq_terminal_scope_h39 import in_trusted_groq_terminal_turn
        if (exact is None and in_trusted_groq_terminal_turn()
                and current.public_concept_active
                and current.public_paraphrase_active
                and getattr(ai.settings, "groq_public_concept_enabled", False) is True
                and getattr(ai.settings, "groq_concept_paraphrase_enabled", False) is True):
            from satou.core.groq_public_paraphrase_h39 import resolve_public_paraphrase
            flexible = resolve_public_paraphrase(text)
        eligible = (
            current.public_concept_active
            and getattr(ai.settings, "groq_public_concept_enabled", False) is True
            and (exact is not None or flexible is not None)
        )
        if eligible and (cloud is None or concept_cloud is not None):
            return _process_public_concept_turn(
                ai, current, text, canonical=flexible,
                concept_cloud=concept_cloud, now=now,
            )
        # All other device mentions and personal data stay on local Qwen.
        return _local_result(ai, text, "qwen-local-privacy", cancel)
    # A contextless "jelaskan lagi" does not license Groq to hallucinate
    # an unrelated subject from model weights or invisible local history.
    # Prior consented Groq turns are the only permitted follow-up context.
    if getattr(ai.settings, "character_id", "") == "capri":
        from satou.core.capri_dialogue_focus_c2 import orphan_followup_reply
        orphan = orphan_followup_reply(
            text, has_history=bool(current.history))
        if orphan is not None:
            return orphan, "local-context-clarification"
    # Exact wrong-name greetings are corrected locally, never entered into
    # Groq history as a misleading user-name signal. Not a general reply bot.
    from satou.core.social_turn_policy_h39 import local_character_identity_reply
    character_reply = local_character_identity_reply(
        text, character_id=getattr(ai.settings, "character_id", ""),
    )
    if character_reply is not None:
        return character_reply, "local-character-identity"
    clock = monotonic() if now is None else now
    if clock < current.cooldown_until:
        if unavailable_reply is not None:
            return unavailable_reply, "local-avatar"
        return _local_result(ai, text, "qwen-local-cooldown", cancel)
    native_provider = cloud is None
    if cloud is None:
        from satou.providers.groq_chat_h39 import groq_chat
        cloud = groq_chat
    # Before assembling conversation history, check the current local consent.
    # Earlier cloud replies can contain a now-revoked fact. A change in the
    # effective memory permission therefore invalidates all prior Groq turns,
    # not just the current system prompt. Only a digest stays in RAM.
    from satou.core.capri_approved_context_h39ne1e7k import approved_capri_context
    memory_note = approved_capri_context(ai)
    consent_digest = (
        sha256(memory_note.encode("utf-8")).hexdigest() if memory_note else ""
    )
    with _GROQ_SESSION_LOCK:
        if current.last_memory_consent_digest != consent_digest:
            current.history.clear()
            current.last_memory_consent_digest = consent_digest
    if getattr(ai.settings, "character_id", "") == "capri":
        orphan = orphan_followup_reply(text, has_history=bool(current.history))
        if orphan is not None:
            return orphan, "local-context-clarification"
    messages = _bounded_messages(ai, text)
    # Per-fact user-confirmed Capri manual memory + globally OFF-by-default
    # scope only. Never query Satou tools, files or private conversations.
    if memory_note and (
        len(memory_note) > 220 or len(messages[0]["content"]) + 1 +
        len(memory_note) > 550
    ):
        memory_note = ""  # preserve persona and bounded provider contract
    if memory_note:
        messages[0]["content"] += "\n" + memory_note
    # Recheck immediately before transport: an OFF/ESC during message
    # composition must not initiate a new cloud request.
    if (not current.active or current.session_epoch != epoch
            or (cancel is not None and cancel.is_set())):
        return "", "cancelled"
    # A user could revoke a fact while the model request was prepared.
    # Do not forward a stale share flag. Already-sent requests cannot be
    # recalled; this is a second local permission check before transport.
    if memory_note and approved_capri_context(ai) != memory_note:
        with _GROQ_SESSION_LOCK:
            current.history.clear()  # prior replies may echo revoked facts
            current.last_memory_consent_digest = ""
        if getattr(ai.settings, "character_id", "") == "capri":
            orphan = orphan_followup_reply(text, has_history=False)
            if orphan is not None:
                return orphan, "local-context-clarification"
        messages = _bounded_messages(ai, text)
    if (not current.active or current.session_epoch != epoch
            or (cancel is not None and cancel.is_set())):
        return "", "cancelled"
    # The previous user utterance is already in this isolated, approved
    # Groq-only payload. Convert it to a fixed public category (never expose
    # the raw text in instructions or use local Satou conversation history).
    from satou.core.capri_conversation_pacing_h39ne1f4 import cloud_completion_budget
    last_cloud_user = (
        messages[-3]["content"] if len(messages) >= 4
        and messages[-3]["role"] == "user" else ""
    )
    budget = cloud_completion_budget(
        text, previous_user=last_cloud_user,
        character_id=getattr(ai.settings, "character_id", ""),
    )
    try:
        # Keep mocked clients / existing non-native transports unchanged.
        # Real provider receives a bounded, enumerated per-turn token cap.
        if native_provider and budget != 256:
            result = cloud(messages, max_completion_tokens=budget)
        else:
            result = cloud(messages)
        reply = result["answer"]
        if type(reply) is not str or not reply.strip():
            raise GroqPreviewError("invalid_response")
        # Use the same short text for the visible answer AND the consented
        # Groq-only history. Never let a later reply reference a long hidden
        # section that was compacted away in the desktop view.
        if getattr(ai.settings, "character_id", "") == "capri":
            from satou.core.capri_companion_compact_c1 import (
                compact_companion_reply,
            )
            reply = compact_companion_reply(
                text, reply, character_id="capri")
    except GroqPreviewError as exc:
        with _GROQ_SESSION_LOCK:
            if (not current.active or current.session_epoch != epoch
                    or (cancel is not None and cancel.is_set())):
                return "", "cancelled"
            current.last_failure = exc.category
            # Revocation and cooldown/history updates are serialized.
            current.history.clear()
            current.cooldown_until = clock + (
                60 if exc.category == "rate_limited" else 30
            )
        if unavailable_reply is not None:
            return unavailable_reply, "local-avatar"
        return _local_result(ai, text, "qwen-local-" + exc.category, cancel)
    # OFF and worker completion serialize all cloud history updates.
    # A request already sent cannot be revoked from Groq.
    with _GROQ_SESSION_LOCK:
        if (not current.active or current.session_epoch != epoch
                or (cancel is not None and cancel.is_set())):
            return "", "cancelled"
        if unavailable_reply is not None:
            from satou.core.capri_avatar_presence_h39ne1f2 import activity_reply_is_grounded
            previous_reply = current.history[-1]["content"] if current.history else ""
            if (not activity_reply_is_grounded(reply)
                    or " ".join(reply.casefold().split()) == " ".join(previous_reply.casefold().split())):
                current.history.clear()
                current.local_pair = None
                return unavailable_reply, "local-avatar"
        from satou.evaluation.groq_conversation_quality_h39 import audit_social_turn
        current.last_social_flags = audit_social_turn(
            text, reply, character_id=getattr(ai.settings, "character_id", ""),
        )
        current.qa_reviewed_turns += 1
        for flag in current.last_social_flags:
            current.qa_flag_counts[flag] = current.qa_flag_counts.get(flag, 0) + 1
        current.local_pair = None
        if getattr(ai.settings, "character_id", "") == "capri" and len(reply) > 550:
            current.history.clear()  # don't keep a misleading truncated answer
        else:
            current.history.extend([{"role": "user", "content": text},
                                    {"role": "assistant", "content": reply[:550]}])
            from satou.core.groq_personality_ab_h39 import history_message_cap
            current.history = current.history[-history_message_cap(
                current.personality_variant
            ):]
        token_value = result.get("total_tokens")
        current.last_total_tokens = (
            token_value if type(token_value) is int and token_value >= 0 else None
        )
        if current.last_total_tokens is not None:
            current.qa_known_token_turns += 1
            current.qa_token_sum += current.last_total_tokens
        current.last_failure = ""
    return reply, "groq"


def handle_groq_command(command: str, ai, *, emit=print) -> bool:
    if command == "/groq-concept" or command.startswith("/groq-concept "):
        return handle_groq_concept_command(command, ai, emit=emit)
    if command == "/groq-intent" or command.startswith("/groq-intent "):
        return handle_groq_intent_command(command, ai, emit=emit)
    if command == "/groq-style" or command.startswith("/groq-style "):
        return handle_groq_style_command(command, ai, emit=emit)
    if not (command == "/groq-mode" or command.startswith("/groq-mode ")):
        return False
    parts = command.split()
    if len(parts) == 1 or parts == ["/groq-mode", "status"]:
        current = state(ai)
        route = "groq" if current.active else ("qwen-only" if current.local_only else "legacy")
        from satou.core.groq_dialogue_grounding_h39 import GROQ_MODEL, QWEN_MODEL
        model = (GROQ_MODEL if current.active else
                 QWEN_MODEL if current.local_only else "legacy-config")
        from satou.evaluation.groq_conversation_quality_h39 import safe_quality_summary
        from satou.core.qwen_device_grounding_h39 import safe_device_grounding_status
        emit(f"[Satou] Groq chat {'aktif' if current.active else 'nonaktif'}; "
             f"route={route}; model={model}; cloud_history_turns={len(current.history)//2}; "
             f"last_failure={current.last_failure or 'none'}; "
             f"social_flags={','.join(current.last_social_flags) or 'none'}; "
             f"persona_variant={current.personality_variant}; "
             f"last_tokens={current.last_total_tokens if current.last_total_tokens is not None else 'unknown'}; "
             f"qa_reviewed={current.qa_reviewed_turns}; "
             f"qa_flags={safe_quality_summary(current.qa_flag_counts)}; "
             f"qa_token_sum={current.qa_token_sum}; "
             f"qa_token_turns={current.qa_known_token_turns}; "
             f"public_concepts={'on' if current.public_concept_active else 'off'}; "
             f"concept_successes={current.public_concept_successes}; "
             f"paraphrases={'on' if current.public_paraphrase_active else 'off'}; "
             f"paraphrase_successes={current.public_paraphrase_successes}; "
             f"qwen_device_grounding={'on' if getattr(ai.settings, 'qwen_device_grounding_enabled', False) is True else 'off'}; "
             f"qwen_grounding_reviews={current.qwen_grounding_reviews}; "
             f"qwen_grounding_flags={safe_device_grounding_status(current.last_qwen_grounding_flags)}; "
             "tidak mengubah izin tool.")
        return True
    if len(parts) != 2 or parts[1] not in ("on", "off", "reset"):
        emit("[Satou] Format: /groq-mode [on|off|reset|status]")
        return True
    try:
        action = {"on": start, "off": stop, "reset": reset}[parts[1]]
        emit("[Satou] " + action(ai))
        if parts[1] == "on":
            emit("[Satou] PENTING: pesan teks umum dalam sesi ini akan "
                 "dikirim ke Groq. Jangan ketik rahasia atau data sensitif; "
                 "penyaring otomatis tidak sempurna. "
                 "Gunakan /groq-mode off untuk menghentikan.")
    except ValueError as exc:
        emit("[Satou] " + str(exc))
    return True



def handle_groq_style_command(command: str, ai, *, emit=print) -> bool:
    """Trusted terminal-only opt-in. Model text cannot invoke slash routing."""
    if not (command == "/groq-style" or command.startswith("/groq-style ")):
        return False
    from satou.core.groq_personality_ab_h39 import normalize_variant
    parts = command.split()
    current = state(ai)
    if len(parts) == 1 or parts == ["/groq-style", "status"]:
        emit("[Satou] A/B/C Groq persona=" + current.personality_variant
             + "; cloud_history_turns=" + str(len(current.history) // 2)
             + "; enabled=" + str(bool(getattr(
                 ai.settings, "groq_personality_ab_enabled", False))).lower()
             + "; mode=" + ("groq" if current.active else "inactive"))
        return True
    if len(parts) != 2:
        emit("[Satou] Format: /groq-style [A|B|C|status]")
        return True
    if not getattr(ai.settings, "groq_personality_ab_enabled", False):
        emit("[Satou] A/B/C tidak aktif. Set SATOU_GROQ_PERSONA_AB_ENABLED=true.")
        return True
    if not current.active:
        emit("[Satou] Aktifkan /groq-mode on terlebih dahulu.")
        return True
    try:
        variant = normalize_variant(parts[1])
    except ValueError:
        emit("[Satou] Format: /groq-style [A|B|C|status]")
        return True
    with _GROQ_SESSION_LOCK:
        current.personality_variant = variant
        current.session_epoch += 1
        current.history.clear()
        current.local_pair = None
    current.last_total_tokens = None
    current.last_social_flags = ()
    _clear_session_qa(current)
    # Separate consent is dropped when comparing persona modes.
    _clear_public_concept(current)
    # Preserve last_failure and cooldown; a style switch is not a retry grant.
    # A/B selection must never bypass rate-limit or network-failure cooldown.
    emit("[Satou] Groq A/B/C persona=" + variant
         + "; riwayat cloud sementara dibersihkan untuk perbandingan adil. "
         "Semua pesan teks yang lolos Privacy Gateway tetap dikirim ke Groq.")
    return True



def handle_groq_intent_command(command: str, ai, *, emit=print) -> bool:
    """Read-only status: no user text, device data or cloud calls."""
    if not (command == "/groq-intent" or command.startswith("/groq-intent ")):
        return False
    parts = command.split()
    if parts not in (["/groq-intent"], ["/groq-intent", "status"]):
        emit("[Satou] Format: /groq-intent status")
        return True
    current = state(ai)
    enabled = getattr(ai.settings, "groq_intent_shadow_enabled", False) is True
    from satou.core.privacy_intent_shadow_h39 import safe_shadow_summary
    emit(
        "[Satou] Privacy Intent SHADOW ONLY; "
        + "enabled=" + str(enabled).lower()
        + "; observed=" + str(sum(current.intent_shadow_counts.values()))
        + "; categories=" + safe_shadow_summary(current.intent_shadow_counts)
        + "; legacy_conceptual_denials="
        + str(current.intent_shadow_overblocked_concepts)
        + "; no change to cloud/tool permissions."
    )
    return True



def handle_groq_concept_command(command: str, ai, *, emit=print) -> bool:
    """Explicit terminal permission for fixed public education templates.

    Does not change tool permissions, camera/screen/file access, or the
    generic cloud text/privacy policy. No model-generated command routing.
    """
    if not (command == "/groq-concept"
            or command.startswith("/groq-concept ")):
        return False
    parts = command.split()
    current = state(ai)
    from satou.core.groq_public_concept_h39 import public_concept_count
    if len(parts) == 1 or parts == ["/groq-concept", "status"]:
        emit("[Satou] Public concepts "
             + ("aktif" if current.public_concept_active else "nonaktif")
             + "; allowlist=" + str(public_concept_count())
             + "; successes=" + str(current.public_concept_successes)
             + "; paraphrases=" + ("on" if current.public_paraphrase_active else "off")
             + "; paraphrase_successes=" + str(current.public_paraphrase_successes)
             + "; fixed canonical prompts only; no device permissions.")
        return True
    if len(parts) == 3 and parts[1] == "flex":
        if parts[2] == "off":
            current.public_paraphrase_active = False
            emit("[Satou] Public concept paraphrase dinonaktifkan.")
            return True
        if parts[2] == "status":
            emit("[Satou] Public concept paraphrase "
                 + ("aktif" if current.public_paraphrase_active else "nonaktif")
                 + "; successes=" + str(current.public_paraphrase_successes)
                 + "; never uploads free-text or device data.")
            return True
        if parts[2] != "on":
            emit("[Satou] Format: /groq-concept flex [on|off|status]")
            return True
        if not (current.active and current.public_concept_active):
            emit("[Satou] Aktifkan /groq-mode on dan /groq-concept on dahulu.")
            return True
        if getattr(ai.settings, "groq_concept_paraphrase_enabled", False) is not True:
            emit("[Satou] Set SATOU_GROQ_CONCEPT_PARAPHRASE_ENABLED=true dahulu.")
            return True
        current.public_paraphrase_active = True
        emit("[Satou] Parafrase konsep publik aktif untuk chat terminal ini. "
             "Hanya pertanyaan kanonis publik yang dikirim ke Groq.")
        return True
    if len(parts) != 2 or parts[1] not in ("on", "off"):
        emit("[Satou] Format: /groq-concept [on|off|status] atau "
             "/groq-concept flex [on|off|status]")
        return True
    if parts[1] == "off":
        current.public_concept_active = False
        current.public_paraphrase_active = False
        emit("[Satou] Public concept cloud routing dinonaktifkan.")
        return True
    if getattr(ai.settings, "groq_public_concept_enabled", False) is not True:
        emit("[Satou] Set SATOU_GROQ_PUBLIC_CONCEPT_ENABLED=true dahulu.")
        return True
    if not current.active:
        emit("[Satou] Aktifkan /groq-mode on dahulu.")
        return True
    current.public_concept_active = True
    current.public_paraphrase_active = False
    emit("[Satou] Public concept routing aktif. Hanya empat pertanyaan "
         "template publik yang cocok persis dapat dikirim ke Groq. "
         "Tidak mengirim kamera, screenshot nyata, isi file, atau memori. "
         "Gunakan /groq-concept off untuk menghentikan.")
    return True
