"""S8.1: deterministic offline Piper voice profiles.

Both profiles share the existing TTS pipeline; the selected model is loaded
on demand by the existing PiperEngine. No online voice cloning or network use.
"""
from __future__ import annotations

from pathlib import Path


PROFILES = ("default", "custom")


def selected_piper_model(settings, *, profile: str | None = None) -> str | Path:
    """Resolve one configured Piper model; never silently fall back from custom."""
    chosen = profile if profile is not None else getattr(settings, "voice_profile", "default")
    if not isinstance(chosen, str) or chosen not in PROFILES:
        raise ValueError("SATOU_VOICE_PROFILE harus 'default' atau 'custom'")
    if chosen == "custom":
        candidate = getattr(settings, "piper_custom_model", "")
        if not isinstance(candidate, (str, Path)) or not str(candidate).strip():
            raise ValueError("SATOU_PIPER_CUSTOM_MODEL wajib diatur untuk profil custom")
        return candidate
    return getattr(settings, "piper_model", "")


def validate_selected_voice(settings, *, profile: str | None = None) -> Path:
    """Validate the ONNX model and its JSON config before audition/warmup."""
    from satou.voice.piper_backend import PiperEngine

    return PiperEngine.validate_model(selected_piper_model(settings, profile=profile))
