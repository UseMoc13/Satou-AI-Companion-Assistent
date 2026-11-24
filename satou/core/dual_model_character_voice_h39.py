"""H39-B3.25: explicit startup dual-model selection for text and voice.

This adapter never infers mode from speech or model text. It does not access
microphone, GUI, tool permissions, memory, or change personality settings.
"""
from __future__ import annotations

from satou.core.dual_model_chat_runtime_h39 import choose_mode, enabled, session_state


def start_dual_model_session(ai, initial_mode: str) -> str:
    """Called ONLY by validated CLI startup options, before voice starts."""
    if initial_mode not in ("assistant", "companion"):
        raise ValueError("Startup mode must be assistant or companion")
    if not getattr(ai.settings, "dual_model_chat_enabled", False):
        raise ValueError(
            "--dual-start-mode memerlukan SATOU_DUAL_MODEL_CHAT_ENABLED=true"
        )
    if initial_mode == "assistant" and not getattr(ai.settings, "assistant_enabled", True):
        raise ValueError("Assistant mode tidak aktif")
    if initial_mode == "companion" and not getattr(ai.settings, "companion_enabled", True):
        raise ValueError("Companion mode tidak aktif")
    return choose_mode(ai, initial_mode)


def dual_session_snapshot(ai) -> dict:
    """No prompts, memory or personal profile data; in-memory diagnostics."""
    identity = getattr(ai.settings, "character_id", "")
    # Distinguish a managed character from an unconfigured legacy character.
    identity = identity if identity in ("satou", "capri") else "unmanaged"
    current = session_state(ai)
    active = enabled(ai)
    role = current.active_mode if active else "legacy"
    return {
        "enabled": active,
        "role": role,
        "character": identity,
        "personality_runtime": getattr(ai.settings, "personality_runtime_mode", "legacy"),
        "voice_streaming": getattr(ai.settings, "llm_streaming", False) is True,
        "temporary_help": bool(getattr(ai, "_dual_model_temporary_help", False)),
        "tool_permission_changed": False,
    }


def dual_session_label(ai) -> str:
    data = dual_session_snapshot(ai)
    return ("dual=" + ("on" if data["enabled"] else "off")
            + " role=" + data["role"]
            + " character=" + data["character"]
            + " personality=" + data["personality_runtime"]
            + " streaming=" + ("on" if data["voice_streaming"] else "off"))
