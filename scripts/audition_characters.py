"""Listen to Satou or Capri locally without LLM, microphone, or tool access."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import wave

from satou.core.characters import character_profile
from satou.voice.voice_layers import Layer, VoiceLayers, apply_layers, wav_info
from satou.voice.kokoro_audition_worker import validate_pack


def audition_kokoro(profile, text, folder, python, output, *, speaker=None, speed=None):
    speaker = profile.speaker_id if speaker is None else speaker
    speed = profile.speed if speed is None else speed
    folder = validate_pack(folder, speaker)
    if not 1 <= len(text.strip()) <= 240 or not 0.7 <= speed <= 1.5:
        raise ValueError("Invalid sample length or speed")
    exe = Path(python).resolve() if python else Path(sys.executable)
    if not exe.is_file():
        raise FileNotFoundError("Kokoro Python executable missing")
    worker = Path(__file__).resolve().parents[1] / "satou/voice/kokoro_audition_worker.py"
    result = subprocess.run([str(exe), str(worker), "--model-dir", str(folder),
                             "--speaker", str(speaker), "--speed", str(speed),
                             "--output", str(output)],
                            input=text, text=True, encoding="utf-8",
                            stdout=subprocess.DEVNULL, timeout=90, shell=False, check=False,
                            env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
    if result.returncode:
        raise RuntimeError("Kokoro process failed; check model files and sherpa-onnx installation")
    wav_info(output)
    return output


def main():
    p = argparse.ArgumentParser(description="S13-A dual-character voice audition")
    p.add_argument("--character", choices=("satou", "capri"), default="satou")
    p.add_argument("--text")
    p.add_argument("--backend", choices=("supertonic", "kokoro"), default="supertonic")
    p.add_argument("--model-dir", type=Path)
    p.add_argument("--kokoro-python", type=Path)
    p.add_argument("--speaker", type=int)
    p.add_argument("--speed", type=float)
    p.add_argument("--input-wav", type=Path, help="Apply effects to an existing mono PCM16 WAV")
    p.add_argument("--layers", action="store_true")
    p.add_argument("--pitch1", type=float, default=2)
    p.add_argument("--pitch2", type=float, default=-2.5)
    p.add_argument("--delay1", type=int, default=18)
    p.add_argument("--delay2", type=int, default=35)
    p.add_argument("--gain1", type=float, default=.40)
    p.add_argument("--gain2", type=float, default=.40)
    p.add_argument("--pitch-engine", choices=("builtin", "rubberband"), default="builtin")
    p.add_argument("--ffmpeg", type=Path)
    args = p.parse_args()
    profile = character_profile(args.character)
    if args.backend == "kokoro" and profile.id != "capri":
        p.error("Legacy Kokoro audition is Capri-only")
    text = args.text if args.text is not None else (
        "Hey, I am Capri. How are you today?" if args.backend == "kokoro" else profile.sample)
    layers = VoiceLayers(args.layers, Layer(args.pitch1, args.delay1, args.gain1),
                         Layer(args.pitch2, args.delay2, args.gain2), args.pitch_engine)
    cancel = threading.Event()
    try:
        layers.validate()
        if not 1 <= len(text.strip()) <= 240:
            raise ValueError("Sample must have 1..240 characters")
        from satou.voice.tts import _play_file
        with tempfile.TemporaryDirectory(prefix="satou-character-voice-") as temp:
            root = Path(temp)
            played = 0

            def player(path, event, on_speaking=None):
                nonlocal played
                if event.is_set():
                    return 0.0
                wav_info(path)
                styled = apply_layers(path, root / f"styled-{played}.wav", layers,
                                      ffmpeg=args.ffmpeg)
                played += 1
                return _play_file(styled, event, on_speaking)

            if args.input_wav:
                player(args.input_wav, cancel)
            elif args.backend == "kokoro":
                if not args.model_dir:
                    raise ValueError("Capri requires --model-dir pointing to a licensed local voice pack")
                output = audition_kokoro(profile, text, args.model_dir, args.kokoro_python,
                                         root / "kokoro.wav", speaker=args.speaker, speed=args.speed)
                player(output, cancel)
            else:
                from satou.settings import Settings
                from satou.voice.supertonic_backend import speak_supertonic, WORKER
                try:
                    speak_supertonic(text, Settings(), cancel, player=player)
                finally:
                    WORKER.close()
        print(f"{profile.display_name}: audition complete; layers={'on' if args.layers else 'off'}")
        return 0
    except KeyboardInterrupt:
        print("Audition cancelled")
        return 130
    except (ValueError, FileNotFoundError, OSError, RuntimeError,
            subprocess.SubprocessError, wave.Error) as exc:
        print("Audition failed:", str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
