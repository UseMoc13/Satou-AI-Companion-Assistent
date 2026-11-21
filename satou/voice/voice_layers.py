"""Independent CPU audio styling inspired by Capri's layering concept.

Only explicit PCM WAV processing; no neural voice conversion or network.
FFmpeg is supplied by the owner, never downloaded or run through a shell.
"""
from dataclasses import dataclass
import math
from pathlib import Path
import shutil
import subprocess
import wave


@dataclass(frozen=True)
class Layer:
    pitch: float
    delay_ms: int
    gain: float

    def validate(self):
        if (not math.isfinite(self.pitch) or not -12 <= self.pitch <= 12
                or type(self.delay_ms) is not int or not 0 <= self.delay_ms <= 250
                or not math.isfinite(self.gain) or not 0 <= self.gain <= 1):
            raise ValueError("Layer: pitch -12..12, delay 0..250 ms, gain 0..1")


@dataclass(frozen=True)
class VoiceLayers:
    enabled: bool = False
    first: Layer = Layer(2, 18, 0.40)
    second: Layer = Layer(-2.5, 35, 0.40)
    pitch_engine: str = "builtin"

    def validate(self):
        self.first.validate()
        self.second.validate()
        if self.pitch_engine not in {"builtin", "rubberband", "native"}:
            raise ValueError("Invalid pitch engine")


def wav_info(path):
    with wave.open(str(path), "rb") as wav:
        rate, frames = wav.getframerate(), wav.getnframes()
        if (wav.getnchannels() != 1 or wav.getsampwidth() != 2
                or wav.getcomptype() != "NONE" or not 16000 <= rate <= 48000
                or not 0 < frames <= 46 * rate):
            raise ValueError("Expected mono PCM16 WAV, 16-48 kHz, <=46 seconds")
        if len(wav.readframes(frames)) != frames * 2:
            raise ValueError("Truncated WAV")
    return rate, frames


def layer_filter(settings, rate):
    settings.validate()
    if not settings.enabled:
        return None
    if settings.pitch_engine == "native":
        raise ValueError("Native DSP does not use an FFmpeg filter")
    parts = []
    for i, layer in enumerate((settings.first, settings.second), 1):
        ratio = 2 ** (layer.pitch / 12)
        if settings.pitch_engine == "rubberband":
            shift = f"rubberband=tempo=1:pitch={ratio:.9f}:formant=preserved"
        else:
            # Resample changes pitch and time; atempo restores approximate
            # duration without reversing the pitch change.
            shifted_rate = round(rate * ratio)
            shift = f"asetrate={shifted_rate},aresample={rate},atempo={rate/shifted_rate:.9f}"
        parts.append(f"[copy{i}]{shift},adelay={layer.delay_ms},volume={layer.gain:.6f}[layer{i}]")
    # Static headroom: no sudden normalization jump when delayed tails end.
    headroom = 1 / (1 + settings.first.gain + settings.second.gain)
    return ("[0:a]asplit=3[main][copy1][copy2];" + ";".join(parts)
            + f";[main][layer1][layer2]amix=inputs=3:duration=longest:normalize=0,"
              f"volume={headroom:.9f}[out]")


def apply_layers(source, output, settings, *, ffmpeg=None):
    """Return source unchanged when off; otherwise produce a new styled WAV."""
    source, output = Path(source), Path(output)
    settings.validate()
    if not settings.enabled:
        return source
    if settings.pitch_engine == "native":
        from satou.voice.voice_dsp import style_wav
        return style_wav(source, output, settings)
    rate, _ = wav_info(source)
    if source.resolve() == output.resolve() or output.exists():
        raise ValueError("Choose an unused output file")
    if output.suffix.lower() != ".wav":
        raise ValueError("Output must be WAV")
    exe = str(Path(ffmpeg).resolve()) if ffmpeg else shutil.which("ffmpeg")
    if not exe or not Path(exe).is_file():
        raise FileNotFoundError("FFmpeg missing; install it or use --ffmpeg with an absolute path")
    command = [exe, "-hide_banner", "-loglevel", "error", "-nostdin", "-n",
               "-protocol_whitelist", "file,pipe", "-f", "wav", "-i", str(source.resolve()),
               "-filter_complex", layer_filter(settings, rate), "-map", "[out]",
               "-ac", "1", "-ar", str(rate), "-c:a", "pcm_s16le", str(output.resolve())]
    succeeded = False
    try:
        result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.PIPE, timeout=30, check=False, shell=False)
        if result.returncode:
            raise RuntimeError("Voice layering failed; check FFmpeg filters and selected pitch engine")
        wav_info(output)
        succeeded = True
        return output
    finally:
        if not succeeded:
            output.unlink(missing_ok=True)
