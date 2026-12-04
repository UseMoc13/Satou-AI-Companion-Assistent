"""Basic microphone diagnostics and conservative amplitude normalization.

The default i7 CPU / Faster-Whisper settings remain unchanged.
Normalization cannot repair misheard words, clipping, or environmental noise.
"""
from __future__ import annotations

import numpy as np


def prepare_pcm(pcm: bytes, enabled: bool = True) -> tuple[bytes, dict]:
    """Return int16 mono PCM and signal statistics without altering duration."""
    if len(pcm) % 2:
        raise ValueError("PCM16 buffer length must be even")
    audio = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0
    if not audio.size:
        return pcm, {"rms": 0.0, "peak": 0.0, "gain": 1.0}
    rms = float(np.sqrt(np.mean(np.square(audio), dtype=np.float64)))
    peak = float(np.max(np.abs(audio)))
    gain = 1.0
    # Only boost genuinely quiet recordings; cap gain to avoid amplifying
    # room noise excessively and prevent introducing additional clipping.
    if enabled and 0.003 <= rms < 0.065 and peak < 0.98:
        gain = min(2.0, 0.075 / rms, 0.98 / max(peak, 0.00001))
    if gain > 1.001:
        audio = np.clip(audio * gain, -1.0, 32767 / 32768)
        pcm = (audio * 32768).astype("<i2").tobytes()
    return pcm, {"rms": rms, "peak": peak, "gain": gain}


def confidence_score(segments) -> float | None:
    """Weighted mean log probability; absent on some mocked engines."""
    scores = [
        (float(segment.avg_logprob), max(1, len(segment.text.strip())))
        for segment in segments
        if hasattr(segment, "avg_logprob") and segment.text.strip()
    ]
    if not scores:
        return None
    return sum(score * weight for score, weight in scores) / sum(weight for _, weight in scores)
