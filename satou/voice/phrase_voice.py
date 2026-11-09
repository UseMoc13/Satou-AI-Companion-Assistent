"""E5g-b: opt-in second *local* Piper voice for clear English phrases.

Preserve the original Indonesian Piper engine for ambiguous or mixed-language
chunks. Piper-English loads lazily only after a clearly English phrase arrives.
No model downloading, new LLM, web call, voice interruption change or audio
output from this adapter; normal streamer still owns WAV playback and ESC.
"""
from __future__ import annotations

from pathlib import Path

from satou.voice.phrase_language import speech_phrase_language
from satou.voice.piper_backend import PiperEngine


def english_model_ready(settings) -> bool:
    """Check explicitly provided local files; no network/download/voice load."""
    if getattr(settings, "piper_english_enabled", False) is not True:
        return False
    candidate = getattr(settings, "piper_english_model", "")
    if type(candidate) is not str or not candidate.strip():
        return False
    try:
        PiperEngine.validate_model(candidate)
    except (FileNotFoundError, OSError, ValueError):
        return False
    return True


class PhrasePiperVoice:
    """Single-producer adapter choosing a local voice for each *full phrase*."""

    def __init__(self, primary, english_model: str | Path, *, secondary=None):
        self._primary = primary
        self._english_model = english_model
        self._secondary = secondary if secondary is not None else PiperEngine()
        self._english_load_failed = False

    def synthesize(self, text, output, cancel, speed=1.0):
        if cancel.is_set() or not text or not text.strip():
            return 0.0
        if speech_phrase_language(text) == "en" and not self._english_load_failed:
            try:
                # Normal PiperEngine caches an already-loaded voice.
                # A distinct engine avoids unloading the Indonesian voice
                # when a phrase is routed to an English model.
                self._secondary.load(self._english_model)
            except Exception:
                # Local opt-in may point to an unusable ONNX file. Never
                # disclose its path or break otherwise functional Indonesian
                # speech. Permanently fall back for the current session.
                self._english_load_failed = True
            else:
                return self._secondary.synthesize(
                    text, output, cancel, speed=speed
                )
        return self._primary.synthesize(text, output, cancel, speed=speed)


def routed_piper_engine(settings, *, primary=None):
    """Default is exactly the existing primary instance.

    When opted in, only file existence is checked here; loading the
    English ONNX voice is still deferred until a clear English phrase.
    """
    from satou.voice.piper_backend import PIPER_ENGINE

    base = primary if primary is not None else PIPER_ENGINE
    if not english_model_ready(settings):
        return base
    return PhrasePiperVoice(
        base, PiperEngine.validate_model(settings.piper_english_model)
    )
