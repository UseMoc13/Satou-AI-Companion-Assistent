"""Private, bounded on-disk cache of *fixed* Capri review templates.

Never cache microphone audio, Whisper transcripts, corrected/user text, AI
responses, or memory. Only the caller's built-in reviewed message is admitted.
Delete the directory any time; misses synthesize normally.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

CACHE_VERSION = 1
CACHE_LIMIT = 32


def template_cache_root() -> Path:
    # Never write into the tracked repository or a shared network location.
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        from satou.settings import ROOT
        base = str(ROOT / "workspace" / "cache")
    return Path(base) / "Satou" / "capri-review-tts-v1"


def template_cache_path(message: str, settings) -> Path | None:
    """Key by audible template and parameters that alter *raw* synthesis.

    Runtime Voice Studio effects are applied anew on each playback by the
    existing styled player; they are not stored in the raw WAV cache.
    """
    if not isinstance(message, str) or not message or len(message) > 180:
        return None
    if getattr(settings, "character_id", None) != "capri":
        return None
    if str(getattr(settings, "tts_backend", "")).lower() != "supertonic":
        return None
    values = {
        "version": CACHE_VERSION, "message": message,
        "voice": getattr(settings, "supertonic_voice", "F1"),
        "speed": getattr(settings, "supertonic_speed", 1.05),
        "steps": getattr(settings, "supertonic_steps", 8),
        "language": getattr(settings, "supertonic_language", "auto"),
        "default_language": getattr(settings, "language", "id"),
        "gain": getattr(settings, "supertonic_volume_gain", 1.0),
        # Assets can be updated independently of voice selection.
        "assets": str(getattr(settings, "supertonic_assets", "")),
    }
    digest = hashlib.sha256(json.dumps(values, ensure_ascii=False,
                                       sort_keys=True).encode("utf-8")).hexdigest()
    return template_cache_root() / (digest + ".wav")


def prune_template_cache(folder: Path, limit: int = CACHE_LIMIT) -> None:
    """Best-effort size bound; unrelated files are never inspected/deleted."""
    try:
        wavs = sorted((p for p in folder.glob("*.wav") if p.is_file()
                       and not p.is_symlink()),
                      key=lambda p: p.stat().st_mtime, reverse=True)
        for path in wavs[limit:]:
            path.unlink(missing_ok=True)
    except OSError:
        pass
