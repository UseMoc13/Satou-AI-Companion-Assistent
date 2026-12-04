"""H39-B3.24 guarded dual-model selection for *ordinary local chat only*.

Manual CLI selection is the sole authorized mode-change entry. This module
does not parse model-generated instructions, authorize tools, switch character,
or modify memory/knowledge. Opt-out keeps all old behavior.
"""
from __future__ import annotations

from satou.core.dual_model_readiness_h39 import TARGETS
from satou.core.interaction_mode_state_h39 import (
    InteractionEvent, InteractionState, apply_interaction_event,
)
from satou.providers.ollama import Ollama

_TARGETS = {target.role: target for target in TARGETS}


def enabled(ai) -> bool:
    return (getattr(ai.settings, "dual_model_chat_enabled", False) is True
            and getattr(ai, "_dual_model_session_active", False) is True)


def session_state(ai) -> InteractionState:
    state = getattr(ai, "_dual_model_chat_state", None)
    return state if isinstance(state, InteractionState) else InteractionState()


def choose_mode(ai, target: str) -> str:
    """Only explicit local command caller may invoke this function.

    The command layer authenticates origin by direct slash command dispatch;
    user input and LLM output must NOT be promoted to this function elsewhere.
    """
    if not getattr(ai.settings, "dual_model_chat_enabled", False):
        raise ValueError("Dual-model chat belum diaktifkan di konfigurasi")
    # H39-B3.27: two different manual routes cannot both own ordinary chat.
    if target != "off" and getattr(getattr(ai, "_groq_chat_h39", None), "active", False):
        raise ValueError("Matikan /groq-mode off sebelum memilih dual-mode lokal")
    if target == "off":
        ai._dual_model_session_active = False
        ai._dual_model_temporary_help = False
        return "off"
    if target not in _TARGETS:
        raise ValueError("Mode harus assistant, companion, atau off")
    current = session_state(ai)
    outcome = apply_interaction_event(
        current, InteractionEvent("select_mode", "user_ui", target_mode=target)
    )
    if outcome.status not in ("changed", "unchanged"):
        raise ValueError("Perubahan mode ditolak: " + outcome.reason)
    # A new trusted manual dual-mode selection supersedes Qwen-only mode.
    # Reset only AFTER the new mode event is accepted.
    if getattr(getattr(ai, "_groq_chat_h39", None), "local_only", False):
        from satou.core.groq_chat_gateway_h39 import reset
        reset(ai)
    ai._dual_model_chat_state = outcome.state
    ai._dual_model_session_active = True
    return outcome.state.active_mode


def select_chat_backend(ai, *, backend: str, runtime_backend: str,
                        ordinary_turn: bool = True):
    """(client, model) only for an ordinary chat turn, never tool/cloud/fast.

    Callers pass their EXISTING backend and original backend to ensure explicit
    !cloud and !fast requests do not silently change to the dual-mode route.
    """
    if (backend != "chat" or runtime_backend != "chat"
            or ordinary_turn is not True or not enabled(ai)):
        return None
    role = ("assistant" if getattr(ai, "_dual_model_temporary_help", False)
            else session_state(ai).active_mode)
    target = _TARGETS[role]
    if role == "assistant":
        # Reuse existing client; keep tool / embedding / web provider intact.
        from urllib.parse import urlsplit
        from satou.evaluation.natural_dialogue import validate_loopback_url
        actual = urlsplit(validate_loopback_url(ai.local.base_url))
        if actual.port != 11434:
            raise ValueError("Assistant Ollama endpoint tidak cocok dengan profil H39")
        return ai.local, target.model
    provider = getattr(ai, "_dual_model_companion_client", None)
    if provider is None:
        provider = Ollama(target.url, ai.settings.timeout)
        ai._dual_model_companion_client = provider
    if provider.base_url.rstrip("/") != target.url:
        raise ValueError("Companion Ollama endpoint tidak cocok dengan profil H39")
    return provider, target.model


def handle_dual_model_command(command: str, ai, *, emit=print) -> bool:
    """Exact explicit CLI family; never triggered by spoken/LLM prose."""
    prefix = "/dual-mode"
    help_prefix = "/dual-help"
    if not isinstance(command, str):
        return False
    mode_command = command == prefix or command.startswith(prefix + " ")
    help_command = command == help_prefix or command.startswith(help_prefix + " ")
    if not (mode_command or help_command):
        return False
    if not getattr(ai.settings, "dual_model_chat_enabled", False):
        emit("[Satou] Dual chat nonaktif. Set SATOU_DUAL_MODEL_CHAT_ENABLED=true "
             "untuk menguji dua Ollama lokal.")
        return True
    if mode_command:
        parts = command[len(prefix):].strip().lower().split()
        if len(parts) > 1 or (parts and parts[0] not in
                              {"status", "off", "assistant", "companion"}):
            emit("[Satou] Format: /dual-mode [status|assistant|companion|off]")
            return True
        if not parts or parts[0] == "status":
            mode = session_state(ai).active_mode
            active = enabled(ai)
            emit(f"[Satou] Dual chat {'aktif' if active else 'nonaktif'}; "
                 f"mode={mode}; Ollama terpisah; tidak mengubah izin tool.")
            return True
        try:
            mode = choose_mode(ai, parts[0])
            emit(f"[Satou] Dual chat {'dimatikan' if mode == 'off' else 'mode=' + mode}. "
                 "Hanya chat biasa, bukan izin tool / mode otomatis.")
        except ValueError as exc:
            emit("[Satou] " + str(exc))
        return True
    request = command[len(help_prefix):].strip()
    if not enabled(ai):
        emit("[Satou] Aktifkan dulu /dual-mode companion atau assistant.")
        return True
    if not getattr(ai.settings, "assistant_enabled", True):
        emit("[Satou] Bantuan Assistant nonaktif dalam konfigurasi.")
        return True
    if (not request or len(request) > 500
            or request.startswith(("/", "!cloud ", "!fast ", "!local "))):
        emit("[Satou] Format: /dual-help PERTANYAAN_TEKNIS (maks. 500 karakter, tanpa override)")
        return True
    if getattr(ai, "_dual_model_temporary_help", False):
        emit("[Satou] Bantuan sementara sedang aktif.")
        return True
    # Explicit human slash command only. The existing reply() path does NOT
    # execute tools, and the model gets no new permission. Always restore.
    ai._dual_model_temporary_help = True
    try:
        answer, backend = ai.reply(request)
        emit(f"[Satou] Bantuan sementara [{backend}]: {answer}")
    finally:
        ai._dual_model_temporary_help = False
    return True
