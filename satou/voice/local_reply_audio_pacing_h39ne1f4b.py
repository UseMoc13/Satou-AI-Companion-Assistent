"""H39-NE1F.4B: optional local-only Supertonic chunk coalescing.

A long technical answer that stayed on privacy-preserving local Qwen can
produce many short ONNX synthesis segments. Adjacent tiny segments increase
overhead and queue underrun risk. Only the pre-existing Supertonic
CoalescingAccumulator's minimum chunk size is adjusted, without touching
text, timestamps, voice style, GPU policy, model/provider choice, or memory.
This is an experimental continuity tweak, NOT a latency guarantee.
"""
from __future__ import annotations

from satou.voice.runtime_style import voice_settings


def smooth_local_capri_audio(settings, backend: str, answer: str):
    """Read-only per-turn overlay; no effect on Groq, Satou, or short replies."""
    if (type(backend) is not str or
        not backend.startswith("qwen-local-") or
        type(answer) is not str or len(answer) < 400 or
        getattr(settings, "character_id", None) != "capri" or
        getattr(settings, "tts_backend", None) != "supertonic" or
        getattr(settings, "capri_local_tts_smooth", False) is not True or
        getattr(settings, "llm_streaming", False) is not True or
        getattr(settings, "supertonic_live_stream", False) is not True):
        return settings
    try:
        chunk = int(getattr(settings, "tts_chunk_chars", 145))
        minimum = int(getattr(settings, "supertonic_min_chunk_chars", 0))
    except (ValueError, TypeError, OverflowError):
        return settings
    # The production streaming worker clamps effective chunks to [30, 280].
    if not 30 <= chunk <= 280 or not 0 <= minimum <= chunk:
        return settings
    # Keep first chunks around the usual 60+ chars for prompt playback.
    # Coalesce only truly short adjacent segments without lengthening
    # already-normal chunks or changing text spoken by Supertonic.
    new_minimum = max(minimum, min(60, chunk))
    if new_minimum == minimum:
        return settings
    return voice_settings(
        settings, None, supertonic_min_chunk_chars=new_minimum)
