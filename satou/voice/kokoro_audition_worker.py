"""One-shot isolated CPU Kokoro audition, never imports the main AI runtime.

Run only with a trusted, licensed local English voice pack, such as the
official Capri pack. No downloads, network, pickle or RVC.
"""
import argparse
from array import array
import math
from pathlib import Path
import sys
import wave


ROW_BYTES = 510 * 256 * 4
REQUIRED = ("model.onnx", "voices.bin", "tokens.txt", "lexicon-us-en.txt",
            "espeak-ng-data/phontab")


def validate_pack(folder, speaker):
    folder = Path(folder).resolve()
    for name in REQUIRED:
        if not (folder / name).is_file() or (folder / name).stat().st_size == 0:
            raise ValueError("Missing voice pack file: " + name)
    if type(speaker) is not int or not 0 <= speaker <= 255:
        raise ValueError("Invalid speaker ID")
    table = folder / "voices.bin"
    if table.stat().st_size % ROW_BYTES or table.stat().st_size < (speaker + 1) * ROW_BYTES:
        raise ValueError("Invalid voice table or missing speaker")
    with table.open("rb") as f:
        f.seek(speaker * ROW_BYTES)
        if not any(f.read(ROW_BYTES)):
            raise ValueError("Speaker row is empty")
    return folder


def synthesize(folder, speaker, speed, text, output, threads=4):
    folder = validate_pack(folder, speaker)
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 240:
        raise ValueError("Text must contain 1..240 characters")
    if not math.isfinite(speed) or not 0.7 <= speed <= 1.5:
        raise ValueError("Speed must be 0.7..1.5")
    if type(threads) is not int or not 1 <= threads <= 6:
        raise ValueError("Threads must be 1..6")
    output = Path(output)
    if output.exists() or output.suffix.lower() != ".wav":
        raise ValueError("Choose an unused WAV output")
    import sherpa_onnx
    config = sherpa_onnx.OfflineTtsConfig(
        model=sherpa_onnx.OfflineTtsModelConfig(
            kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(
                model=str(folder / "model.onnx"),
                voices=str(folder / "voices.bin"),
                tokens=str(folder / "tokens.txt"),
                data_dir=str(folder / "espeak-ng-data"),
                lexicon=str(folder / "lexicon-us-en.txt"), lang="en-us"),
            num_threads=threads, provider="cpu", debug=False),
        max_num_sentences=1)
    if not config.validate():
        raise ValueError("Invalid Kokoro configuration")
    tts = sherpa_onnx.OfflineTts(config)
    options = sherpa_onnx.GenerationConfig()
    options.sid, options.speed = speaker, speed
    audio = tts.generate(text.strip(), options)
    rate = audio.sample_rate
    samples = audio.samples
    if rate != 24000 or not 0 < len(samples) <= rate * 45:
        raise ValueError("Unexpected Kokoro audio format or duration")
    pcm = array("h")
    for value in samples:
        if not math.isfinite(value):
            raise ValueError("Nonfinite audio")
        pcm.append(round(max(-1.0, min(1.0, value)) * 32767))
    if sys.byteorder != "little":
        pcm.byteswap()
    with output.open("xb") as f:
        with wave.open(f, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(rate)
            wav.writeframes(pcm.tobytes())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model-dir", required=True)
    p.add_argument("--speaker", type=int, default=53)
    p.add_argument("--speed", type=float, default=1.1)
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--output", required=True)
    args = p.parse_args()
    # Text via stdin rather than command-line process listing.
    text = sys.stdin.read(1024)
    try:
        synthesize(args.model_dir, args.speaker, args.speed, text, args.output, args.threads)
    except (ImportError, ValueError, OSError, RuntimeError) as exc:
        print("Kokoro audition failed:", type(exc).__name__, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
