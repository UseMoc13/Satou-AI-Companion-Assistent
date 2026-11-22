"""Optional original digital effects, deterministic and CPU-only.

Not RVC, not Capri's vocoder or exact glitcher. Both controls default to zero.
Duration is preserved; glitches occur only over voiced/non-silent regions.
"""
from pathlib import Path
import wave
import numpy as np


def effects(samples, rate, robot=0, glitch=0):
    for amount in (robot, glitch):
        if type(amount) is not int or not 0 <= amount <= 100:
            raise ValueError("Effects must be integer percentages 0..100")
    x = np.asarray(samples, dtype=np.float64)
    if not np.isfinite(x).all():
        raise ValueError("Invalid audio")
    if not robot and not glitch:
        return x.copy()
    y = x.copy()
    if robot:
        # Ring modulation with dry/wet mix. Preserve speech envelope.
        t = np.arange(len(x), dtype=np.float64) / rate
        wet = x * np.cos(2 * np.pi * 65 * t)
        a = robot / 100
        y = (1 - .65 * a) * x + .65 * a * wet
    if glitch:
        rng = np.random.default_rng(13)
        step = max(1, round(rate * .20))
        span = max(4, round(rate * .04))
        fade = max(1, round(rate * .005))
        for start in range(step, len(y) - span + 1, step):
            if rng.random() >= glitch / 100 * .8:
                continue
            part = y[start:start + span].copy()
            if np.max(np.abs(part)) < .025:
                continue
            period = max(1, round(rate * .01))
            repeated = np.resize(part[:period], span)
            bits = max(4, round(12 - glitch * .08))
            scale = 2 ** (bits - 1)
            crushed = np.round(repeated * scale) / scale
            envelope = np.ones(span)
            n = min(fade, span // 2)
            envelope[:n] = np.linspace(0, 1, n)
            envelope[-n:] = np.linspace(1, 0, n)
            blend = envelope * (glitch / 100)
            y[start:start + span] = part * (1 - blend) + crushed * blend
    from satou.voice.voice_dsp import limit
    return limit(y, rate)


def effect_wav(source, output, robot, glitch):
    if not robot and not glitch:
        return Path(source)
    source, output = Path(source), Path(output)
    if source.resolve() == output.resolve() or output.exists():
        raise ValueError("Choose a new effect WAV")
    if output.suffix.lower() != ".wav":
        raise ValueError("Output must be WAV")
    with wave.open(str(source), "rb") as f:
        rate, frames = f.getframerate(), f.getnframes()
        if (f.getnchannels() != 1 or f.getsampwidth() != 2 or f.getcomptype() != "NONE"
                or not 16000 <= rate <= 48000 or not 0 < frames <= 62 * rate):
            raise ValueError("Invalid effect WAV")
        data = f.readframes(frames)
        if len(data) != frames * 2:
            raise ValueError("Truncated effect WAV")
    audio = effects(np.frombuffer(data, dtype="<i2") / 32768., rate, robot, glitch)
    pcm = np.rint(np.clip(audio, -1, 32767 / 32768) * 32768).astype("<i2")
    with output.open("xb") as stream:
        with wave.open(stream, "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(rate)
            f.writeframes(pcm.tobytes())
    return output
