"""H39-B3.27: explicit-consent typed-chat boundary, isolated from PC tools.

Balanced preview: only user-typed, bounded chat; no screen/camera/file,
memory retrieval, session logs or arbitrary model/tool output may be uploaded.
The heuristic privacy guard is *not* a guarantee against all personal data.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import re
from time import monotonic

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
    local_only: bool = False
    history: list[dict] = field(default_factory=list)
    cooldown_until: float = 0.0
    last_failure: str = ""
    last_social_flags: tuple[str, ...] = ()


def state(ai) -> GroqChatState:
    existing = getattr(ai, "_groq_chat_h39", None)
    if isinstance(existing, GroqChatState):
        return existing
    new = GroqChatState()
    ai._groq_chat_h39 = new
    return new


def _persona(ai, *, latest_text: str = "",
             previous_assistant: str = "") -> str:
    # Only public, predefined style hints. No custom profile or user memory.
    from satou.core.groq_dialogue_grounding_h39 import public_chat_persona
    return public_chat_persona(
        getattr(ai.settings, "character_id", ""),
        latest_text=latest_text,
        previous_assistant=previous_assistant,
    )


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
    active.active = True
    active.local_only = False
    active.history.clear()
    active.cooldown_until = 0.0
    active.last_failure = ""
    active.last_social_flags = ()
    return "Groq chat aktif untuk teks yang kamu ketik; tidak mengirim memori/layar/file."


def stop(ai) -> str:
    current = state(ai)
    # After an opt-in Groq session, turning cloud off means Qwen-only for
    # this process, not silently falling back to legacy gemma3:4b.
    current.local_only = current.active or current.local_only
    current.active = False
    current.history.clear()
    current.cooldown_until = 0.0
    current.last_failure = ""
    current.last_social_flags = ()
    return ("Groq nonaktif; Qwen3.5 4B lokal aktif untuk sesi ini."
            if current.local_only else "Groq nonaktif; jalur lama tetap aktif.")


def reset(ai) -> str:
    """Explicitly restore legacy routing; no cloud data survives."""
    current = state(ai)
    current.active = False
    current.local_only = False
    current.history.clear()
    current.cooldown_until = 0.0
    current.last_failure = ""
    current.last_social_flags = ()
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
    # Only prior cloud-consented user messages and remote model responses
    # are eligible for reuse; never import Assistant.history/SQLite memory.
    history = session.history[-4:]
    approved = []
    for message in history:
        if (type(message) is not dict or
                message.get("role") not in ("user", "assistant") or
                type(message.get("content")) is not str or
                len(message["content"]) > 550):
            raise ValueError("Unsafe in-memory cloud history")
        approved.append(dict(message))
    recent = (approved[-1]["content"] if approved
              and approved[-1]["role"] == "assistant" else "")
    # Reduce repeated questions using a local boolean-style hint only.
    # The previous assistant output is NEVER copied into the system prompt.
    return ([{"role": "system", "content": _persona(
                ai, latest_text=text, previous_assistant=recent,
            )}]
            + approved + [{"role": "user", "content": text}])


def _local_fallback(ai, text: str) -> str:
    from urllib.parse import urlsplit
    from satou.evaluation.natural_dialogue import validate_loopback_url
    actual = urlsplit(validate_loopback_url(ai.local.base_url))
    if actual.scheme != "http" or actual.hostname != "127.0.0.1" or actual.port != 11434:
        raise ValueError("Qwen fallback requires local Ollama at 127.0.0.1:11434")
    return ai.local.chat(
        _LOCAL_MODEL,
        [{"role": "system", "content": _persona(ai, latest_text=text)},
         {"role": "user", "content": text}],
        num_ctx=2048, max_tokens=160, keep_alive="10m",
    )


def process_local_only_turn(ai, text: str) -> tuple[str, str]:
    """Manual Groq-off local route: never contacts Groq or reads memory."""
    if not state(ai).local_only or state(ai).active:
        raise ValueError("Qwen-only session belum aktif")
    from satou.core.groq_dialogue_grounding_h39 import locally_grounded_model_reply
    direct = locally_grounded_model_reply(
        text, character_id=getattr(ai.settings, "character_id", ""),
        route="qwen-only",
    )
    if direct is not None:
        return direct, "local-runtime-status"
    return _local_fallback(ai, text), "qwen-local-manual"


def process_typed_turn(ai, text: str, *, cloud=None, now=None) -> tuple[str, str]:
    """Return (answer, backend); no automatic retries or permission changes."""
    current = state(ai)
    if not current.active:
        raise ValueError("Groq chat belum aktif")
    current.last_social_flags = ()
    from satou.core.groq_dialogue_grounding_h39 import locally_grounded_model_reply
    direct = locally_grounded_model_reply(
        text, character_id=getattr(ai.settings, "character_id", ""),
        route="groq",
    )
    if direct is not None:
        return direct, "local-runtime-status"
    if not cloud_text_allowed(text):
        # Never transmit even to the provider; local execution has no tool call.
        return _local_fallback(ai, text), "qwen-local-privacy"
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
        return _local_fallback(ai, text), "qwen-local-cooldown"
    if cloud is None:
        from satou.providers.groq_chat_h39 import groq_chat
        cloud = groq_chat
    messages = _bounded_messages(ai, text)
    try:
        result = cloud(messages)
        reply = result["answer"]
        if type(reply) is not str or not reply.strip():
            raise GroqPreviewError("invalid_response")
    except GroqPreviewError as exc:
        current.last_failure = exc.category
        # Mark cooldown and discard remote-only context to avoid stale
        # continuity and accidental re-upload of local fallback answers.
        current.history.clear()
        current.cooldown_until = clock + (
            60 if exc.category == "rate_limited" else 30
        )
        return _local_fallback(ai, text), "qwen-local-" + exc.category
    from satou.core.social_turn_policy_h39 import social_reply_review
    current.last_social_flags = social_reply_review(
        text, reply, character_id=getattr(ai.settings, "character_id", ""),
    )
    current.history.extend([{"role": "user", "content": text},
                            {"role": "assistant", "content": reply[:550]}])
    current.history = current.history[-4:]
    current.last_failure = ""
    return reply, "groq"


def handle_groq_command(command: str, ai, *, emit=print) -> bool:
    if not (command == "/groq-mode" or command.startswith("/groq-mode ")):
        return False
    parts = command.split()
    if len(parts) == 1 or parts == ["/groq-mode", "status"]:
        current = state(ai)
        route = "groq" if current.active else ("qwen-only" if current.local_only else "legacy")
        from satou.core.groq_dialogue_grounding_h39 import GROQ_MODEL, QWEN_MODEL
        model = (GROQ_MODEL if current.active else
                 QWEN_MODEL if current.local_only else "legacy-config")
        emit(f"[Satou] Groq chat {'aktif' if current.active else 'nonaktif'}; "
             f"route={route}; model={model}; cloud_history_turns={len(current.history)//2}; "
             f"last_failure={current.last_failure or 'none'}; "
             f"social_flags={','.join(current.last_social_flags) or 'none'}; "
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
