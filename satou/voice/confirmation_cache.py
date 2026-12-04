"""C6.12: cache only bounded *fixed* Capri review phrases, never user audio.

The fingerprint includes every known Supertonic synthesis and post-effect
setting. Files contain WAV bytes and opaque hashes; no transcript, memory,
screen content or cloud request is written.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def cache_path_for(message: str, settings, preset, *, root: Path | None = None) -> Path | None:
    if (getattr(settings, "character_id", None) != "capri"
            or getattr(settings, "tts_backend", "") != "supertonic"
            or not isinstance(message, str)
            or not 8 <= len(message) <= 160
            or any(not ch.isprintable() for ch in message)):
        return None
    # IMPORTANT: call only for a selected hardcoded review_message template.
    # Never call on review_spoken_text (which may contain a user's transcript).
    knobs = {
        "version": 1,
        "message": message,
        "backend": "supertonic",
        "voice": str(getattr(settings, "supertonic_voice", "F1")),
        "source": str(getattr(settings, "supertonic_source", "")),
        "assets": str(getattr(settings, "supertonic_assets", "")),
        "lang": str(getattr(settings, "supertonic_language", "auto")),
        "default_lang": str(getattr(settings, "language", "id")),
        "steps": getattr(settings, "supertonic_steps", 8),
        "speed": getattr(settings, "supertonic_speed", 1.05),
        "gain": getattr(settings, "supertonic_volume_gain", 1),
        "symbols": getattr(settings, "supertonic_speak_code_symbols", False),
        "trim": getattr(settings, "supertonic_trim_edge_silence_ms", 0),
        "lead": getattr(settings, "supertonic_lead_pad_ms", 0),
        "tail": getattr(settings, "supertonic_tail_pad_ms", 0),
        "studio": repr(preset),
        "studio_enabled": getattr(settings, "voice_studio_enabled", False),
        "studio_ffmpeg": str(getattr(settings, "voice_studio_ffmpeg", "")),
    }
    digest = hashlib.sha256(json.dumps(
        knobs, sort_keys=True, ensure_ascii=False, default=str,
        separators=(",", ":")).encode("utf-8")).hexdigest()
    if root is None:
        from satou.settings import ROOT
        root = ROOT / "workspace" / "audio_cache" / "confirmation" / "capri"
    return Path(root) / (digest + ".wav")


def spoken_parts(message: str, transcript: str) -> tuple[str, str]:
    """Separate reusable natural words from sensitive, per-request words."""
    from satou.voice.confirmation_style import review_spoken_text
    combined = review_spoken_text(message, transcript)
    if combined == message:
        return message, ""
    if combined.startswith(message + " "):
        return message, combined[len(message):].strip()
    return combined, ""


def speak_capri_review(message: str, transcript: str, settings, cancel) -> None:
    """Speak cached static part then uncached, ephemeral transcript segment.

    Only the fixed phrase is eligible for persistent storage. A cache I/O
    failure must never block the original local TTS path.
    """
    from satou.voice.tts import speak
    from satou.voice.runtime_style import preset_for
    if cancel.is_set():
        return
    fixed, dynamic = spoken_parts(message, transcript)
    preset = preset_for(settings, "supertonic")
    path = cache_path_for(fixed, settings, preset)
    if path is None:
        speak(fixed, settings, cancel, sfx_event="confirmation")
    else:
        speak(fixed, settings, cancel, cache_path=path, sfx_event="confirmation")
    if dynamic and not cancel.is_set():
        speak(dynamic, settings, cancel, sfx_event=None)
