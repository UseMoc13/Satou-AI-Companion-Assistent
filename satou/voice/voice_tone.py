"""Bounded CPU tone shaping for voice, not formant or identity conversion."""
from pathlib import Path
import math
import wave

import numpy as np

from satou.voice.voice_dsp import limit


def tone(samples, rate, warmth_db=0., brightness_db=0., output_db=0.):
    for db in (warmth_db, brightness_db, output_db):
        if type(db) not in (float, int) or not math.isfinite(db) or not -6 <= db <= 6:
            raise ValueError("Tone and gain must be -6..6 dB")
    if not 16000 <= rate <= 48000:
        raise ValueError("Unsupported sample rate")
    x = np.asarray(samples, dtype=np.float64)
    if x.ndim != 1 or not np.isfinite(x).all():
        raise ValueError("Invalid mono signal")
    if not len(x) or not (warmth_db or brightness_db or output_db):
        return x.copy()
    # Symmetric windowed-sinc FIR shelves, centered to preserve duration
    # without adding processing delay to the saved WAV. No phase rotation.
    def lowpass(signal, cutoff):
        offsets = np.arange(-64, 65, dtype=np.float64)
        w = 2 * cutoff / rate
        taps = w * np.sinc(w * offsets) * np.hamming(len(offsets))
        taps /= taps.sum()
        return np.convolve(np.pad(signal, (64, 64), mode="edge"), taps, mode="valid")
    y = x.copy()
    if warmth_db:
        y += (10 ** (warmth_db / 20) - 1) * lowpass(y, 500)
    if brightness_db:
        y += (10 ** (brightness_db / 20) - 1) * (y - lowpass(y, 2500))
    y *= 10 ** (output_db / 20)
    return limit(y, rate)


def tone_wav(source, output, warmth_db=0., brightness_db=0., output_db=0.):
    source, output = Path(source), Path(output)
    if not (warmth_db or brightness_db or output_db):
        return source
    if output.exists() or output.resolve() == source.resolve() or output.suffix.lower() != ".wav":
        raise ValueError("Choose an unused tone WAV")
    with wave.open(str(source), "rb") as f:
        rate, frames = f.getframerate(), f.getnframes()
        if (f.getnchannels() != 1 or f.getsampwidth() != 2 or f.getcomptype() != "NONE"
                or not 16000 <= rate <= 48000 or not 0 < frames <= 62 * rate):
            raise ValueError("Invalid tone WAV")
        data = f.readframes(frames)
        if len(data) != frames * 2:
            raise ValueError("Truncated tone WAV")
    y = tone(np.frombuffer(data, dtype="<i2") / 32768., rate,
             warmth_db, brightness_db, output_db)
    pcm = np.rint(np.clip(y, -1, 32767 / 32768.) * 32768).astype("<i2")
    with output.open("xb") as stream:
        with wave.open(stream, "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(rate)
            f.writeframes(pcm.tobytes())
    return output
