"""Inspect and optionally shorten excessive PCM16 silence at TTS chunk edges.

No model dependencies, no persistent audio data. This only changes Supertonic
stream chunks when explicitly enabled. Preserve quiet speech by retaining
a substantial margin around first and last detected non-silent samples.
"""
from __future__ import annotations

from array import array
from pathlib import Path
import sys
import wave

_PEAK_FLOOR = 160
_MAX_INSPECT_MS = 700


def _load_pcm16(path: Path):
    with wave.open(str(path), "rb") as wav:
        params = wav.getparams()
        if params.sampwidth != 2 or params.nchannels != 1 or params.comptype != "NONE":
            raise ValueError("Supertonic edge inspection requires mono PCM16 WAV")
        samples = array("h")
        samples.frombytes(wav.readframes(params.nframes))
    if sys.byteorder != "little":
        samples.byteswap()
    return params, samples


def _edges(samples, sample_rate: int, threshold=_PEAK_FLOOR):
    """Return (leading_frames, trailing_frames), scanning max 700ms per edge."""
    length = len(samples)
    if length == 0:
        return 0, 0
    window = min(length, round(sample_rate * _MAX_INSPECT_MS / 1000))
    lead = 0
    while lead < window and abs(samples[lead]) <= threshold:
        lead += 1
    tail = 0
    while tail < window and abs(samples[length - 1 - tail]) <= threshold:
        tail += 1
    if lead == window == length and tail == length:
        return length, length
    return lead, tail


def wav_edge_metrics(path: Path) -> dict:
    """Report only timing aggregates; no transcribed text or audio is stored."""
    params, samples = _load_pcm16(path)
    lead, tail = _edges(samples, params.framerate)
    rate = params.framerate
    return {
        "duration_ms": round(len(samples) * 1000 / rate),
        "lead_ms": round(lead * 1000 / rate),
        "tail_ms": round(tail * 1000 / rate),
    }


def trim_excess_wav_silence(path: Path, keep_ms: int = 0, *, conservative=False) -> dict:
    """Trim edge silence to keep_ms, preserving voiced PCM and 80ms guard.

    A maximum 400ms per side can be removed. When disabled, inspect only.
    Conservative mode removes only exact digital silence, never nonzero PCM.
    """
    if not 0 <= keep_ms <= 250:
        raise ValueError("Supertonic edge silence target must be 0..250 ms")
    before = wav_edge_metrics(path)
    if keep_ms == 0:
        return {**before, "removed_lead_ms": 0, "removed_tail_ms": 0}
    params, samples = _load_pcm16(path)
    threshold = 0 if conservative else _PEAK_FLOOR
    lead, tail = _edges(samples, params.framerate, threshold)
    if not samples or not any(abs(value) > threshold for value in samples):
        return {**before, "removed_lead_ms": 0, "removed_tail_ms": 0}
    rate = params.framerate
    # At least 80ms before and after the first/last reliably audible sample.
    preserve = round(rate * max(150 if conservative else 80, keep_ms) / 1000)
    limit = round(rate * 400 / 1000)
    cut_start = min(max(0, lead - preserve), limit)
    cut_end = min(max(0, tail - preserve), limit)
    if cut_start == 0 and cut_end == 0:
        return {**before, "removed_lead_ms": 0, "removed_tail_ms": 0}
    remaining = samples[cut_start: len(samples) - cut_end]
    if sys.byteorder != "little":
        remaining.byteswap()
    with wave.open(str(path), "wb") as output:
        output.setparams(params)
        output.writeframes(remaining.tobytes())
    return {
        **before,
        "removed_lead_ms": round(cut_start * 1000 / rate),
        "removed_tail_ms": round(cut_end * 1000 / rate),
    }
