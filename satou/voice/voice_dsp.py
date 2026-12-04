"""CPU, whole-WAV voice DSP. Independent WSOLA/sinc/limiter implementation.

Inspired by Capri Desktop's documented signal chain, not a source port.
This is not sample-equivalent to Capri's streaming implementation.
"""
import math
from functools import lru_cache
from pathlib import Path
import wave

import numpy as np


def stretch(samples, rate, ratio):
    """Pitch-preserving overlap-add with local waveform alignment."""
    x = np.asarray(samples, dtype=np.float64)
    size = max(1, round(len(x) * ratio))
    if ratio == 1:
        return x.copy()
    frame = max(32, round(rate * .020)) // 2 * 2
    hop = frame // 2
    radius = max(1, round(rate * .005))
    if len(x) < frame:
        # Short transient: preserve source samples, silence-pad or crop.
        return np.pad(x, (0, max(0, size - len(x))))[:size]
    window = np.hanning(frame + 1)[:-1]
    out = np.zeros(size + frame)
    weight = np.zeros_like(out)
    padded = np.pad(x, (0, frame + radius))
    previous = 0
    last = len(x) - frame
    for dest in range(0, size, hop):
        nominal = min(last, round(dest / ratio))
        start = max(0, nominal - radius)
        end = min(last, nominal + radius)
        chosen = nominal
        if dest:
            reference = padded[previous + hop:previous + frame]
            # Vectorized normalized overlap correlation. Downsample the
            # comparison only; all synthesis samples retain full rate.
            ref = reference[::4]
            candidates = np.lib.stride_tricks.sliding_window_view(
                padded[start:end + hop], hop)[:, ::4]
            energy = np.einsum("ij,ij->i", candidates, candidates)
            if np.dot(ref, ref) > 1e-10:
                scores = np.einsum("ij,j->i", candidates, ref) / np.sqrt(energy + 1e-12)
                # Prefer nominal alignment on near-ties.
                scores -= 1e-5 * np.abs(np.arange(start, end + 1) - nominal)
                chosen = start + int(np.argmax(scores))
        out[dest:dest + frame] += padded[chosen:chosen + frame] * window
        weight[dest:dest + frame] += window
        previous = chosen
    result = np.divide(out[:size], weight[:size], out=np.zeros(size), where=weight[:size] > 1e-8)
    result[0] = x[0]
    return result


_PHASES = 4096


@lru_cache(maxsize=16)
def _sinc_table(factor):
    """Immutable bounded kernel cache. Same cutoff/window, quantized phase."""
    cutoff = min(1., 1. / factor)
    radius = math.ceil(16 / cutoff)
    offsets = np.arange(-radius + 1, radius + 1)
    distance = offsets[None, :] - np.arange(_PHASES + 1)[:, None] / _PHASES
    kernel = np.sinc(distance * cutoff) * np.where(
        np.abs(distance) < radius, .5 + .5 * np.cos(np.pi * distance / radius), 0.)
    kernel /= kernel.sum(axis=1, keepdims=True)
    offsets.setflags(write=False)
    kernel.setflags(write=False)
    return offsets, kernel


def sinc_resample(samples, factor, length):
    """Reuse band-limited kernels; phase error <= 1/8192 source sample."""
    x = np.asarray(samples, dtype=np.float64)
    if factor == 1. and length == len(x):
        return x.copy()
    offsets, table = _sinc_table(float(factor))
    # Padding removes per-tap validity masking in every batch. Clip outside
    # the padded range to zeros, retaining original out-of-range behavior.
    guard = len(offsets)
    padded = np.pad(x, (guard, guard))
    result = np.empty(length)
    for start in range(0, length, 4096):
        stop = min(length, start + 4096)
        centers = np.arange(start, stop) * factor
        base = np.floor(centers).astype(np.int64)
        phase = np.rint((centers - base) * _PHASES).astype(np.int64)
        indices = base[:, None] + offsets + guard
        values = np.take(padded, indices.clip(0, len(padded) - 1))
        result[start:stop] = np.einsum("ij,ij->i", table[phase], values)
    return result


def pitch_shift(samples, rate, semitones, speed=1.0):
    if not math.isfinite(semitones) or not -12 <= semitones <= 12:
        raise ValueError("Pitch out of range")
    if not math.isfinite(speed) or not .7 <= speed <= 1.5:
        raise ValueError("Speed out of range")
    x = np.asarray(samples, dtype=np.float64)
    if not len(x) or not np.isfinite(x).all():
        raise ValueError("Empty or invalid samples")
    if semitones == 0 and speed == 1:
        return x.copy()
    factor = 2 ** (semitones / 12)
    stretched = stretch(x, rate, factor / speed)
    return sinc_resample(stretched, factor, max(1, round(len(x) / speed)))


def limit(samples, rate, ceiling=.945):
    """Same lookahead/instant attack/exponential release, vectorized blocks."""
    x = np.asarray(samples, dtype=np.float64)
    if not np.isfinite(x).all():
        raise ValueError("Nonfinite mix")
    if not len(x) or np.max(np.abs(x)) <= ceiling:
        return x.copy()
    width = max(1, round(rate * .0025)) + 1
    # A window of width W spans at most two aligned W-sample blocks.
    # Suffix and prefix maxima recover the exact lookahead peak in O(n).
    peaks = np.abs(x)
    pad = (-len(x)) % width + width
    blocks = np.pad(peaks, (0, pad)).reshape(-1, width)
    prefix = np.maximum.accumulate(blocks, axis=1).ravel()
    suffix = np.maximum.accumulate(blocks[:, ::-1], axis=1)[:, ::-1].ravel()
    peak = np.maximum(suffix[:len(x)], prefix[width-1:width-1+len(x)])
    target = np.minimum(1., ceiling / np.maximum(peak, 1e-12))
    # Deficit d = 1-gain obeys d[i] = max(1-target[i], release*d[i-1]).
    # Transform to a cumulative max; reset exponent every block so it cannot
    # overflow even for an extended utterance.
    result = np.empty_like(x)
    prior = 0.
    period = 4096
    decay = np.exp(-np.arange(1, period + 1) / (.06 * rate))
    for start in range(0, len(x), period):
        stop = min(len(x), start + period)
        scale = decay[:stop-start]
        deficit = np.maximum.accumulate(np.maximum((1-target[start:stop]) / scale, prior)) * scale
        result[start:stop] = x[start:stop] * (1-deficit)
        prior = deficit[-1]
    return result


def mix(samples, rate, layers, *, main_pitch=0., speed=1.):
    layers.validate()
    main = pitch_shift(samples, rate, main_pitch, speed)
    active = [layer for layer in layers.all_layers()
              if layers.enabled and layer.gain > 0]
    delays = [round(rate * layer.delay_ms / 1000) for layer in active]
    output = np.pad(main, (0, max(delays, default=0)))
    shifted_by_pitch = {0.: main}
    for layer, delay in zip(active, delays):
        if layer.pitch not in shifted_by_pitch:
            shifted_by_pitch[layer.pitch] = pitch_shift(main, rate, layer.pitch)
        shifted = shifted_by_pitch[layer.pitch]
        output[delay:delay + len(main)] += layer.gain * shifted
    if not active and main_pitch == 0 and speed == 1:
        return main
    return limit(output, rate)


def style_wav(source, output, layers, *, main_pitch=0., speed=1.):
    from satou.voice.voice_layers import wav_info
    source, output = Path(source), Path(output)
    rate, _ = wav_info(source)
    if output.exists() or source.resolve() == output.resolve():
        raise ValueError("Choose an unused output WAV")
    if output.suffix.lower() != ".wav":
        raise ValueError("Output must be WAV")
    if not layers.enabled and main_pitch == 0 and speed == 1:
        return source
    with wave.open(str(source), "rb") as f:
        samples = np.frombuffer(f.readframes(f.getnframes()), dtype="<i2") / 32768.
    # Bound expanded audio to a minute. Existing S13-A inputs are <=46s.
    if not .7 <= speed <= 1.5 or len(samples) / speed > rate * 60:
        raise ValueError("Styled audio too long")
    styled = mix(samples, rate, layers, main_pitch=main_pitch, speed=speed)
    pcm = np.rint(np.clip(styled, -1., 32767 / 32768.) * 32768).astype("<i2")
    with output.open("xb") as stream:
        with wave.open(stream, "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(rate)
            f.writeframes(pcm.tobytes())
    return output
