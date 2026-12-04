"""Explicit, local, single WAV recording for S10.5-D STT comparisons.

Run by hand only. Not connected to Satou voice hotkeys or tool router.
Only one mono PCM16 WAV is saved to the path explicitly chosen by user.
No automatic uploads, transcriptions, screen reads or overwrites.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import wave

SAMPLE_RATE = 16000


def record_sample(destination: Path, *, seconds: int = 5,
                  recorder=None, read_line=None) -> bool:
    if not 3 <= seconds <= 12:
        raise ValueError("Duration must be 3-12 seconds")
    path = Path(destination)
    if (not path.is_absolute() or path.name.startswith(".")
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\.wav",
                                path.name, flags=re.IGNORECASE)
            or not path.parent.is_dir() or path.exists() or path.is_symlink()):
        raise ValueError("Choose a new absolute .wav path in an existing directory")
    if read_line is None:
        read_line = input
    print("[Satou] Perekaman lokal hanya dilakukan setelah ketik REKAM.")
    print("[Satou] Audio disimpan lokal; hindari ucapan yang memuat data pribadi.")
    if read_line("Mulai rekam mikrofon? ketik REKAM > ") != "REKAM":
        print("[Satou] Dibatalkan; tidak ada audio direkam atau disimpan.")
        return False
    if recorder is None:
        import sounddevice as recorder
    print(f"[Satou] Merekam {seconds} detik, mono PCM16 16 kHz.")
    frames = int(seconds * SAMPLE_RATE)
    buffer = recorder.rec(frames, samplerate=SAMPLE_RATE, channels=1, dtype="int16")
    recorder.wait()
    raw = buffer.tobytes()
    if len(raw) != frames * 2:
        raise ValueError("Unexpected audio byte count; nothing saved")
    with path.open("xb") as out:
        with wave.open(out, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(SAMPLE_RATE)
            wav.writeframes(raw)
    print("[Satou] WAV tersimpan di folder pilihanmu. Jangan commit ke Git.")
    return True


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Record one local WAV for S10.5-D")
    parser.add_argument("--output", type=Path, required=True,
                        help="New absolute .wav filename in an existing private folder")
    parser.add_argument("--seconds", type=int, default=5)
    args = parser.parse_args(argv)
    try:
        record_sample(args.output, seconds=args.seconds)
    except (OSError, ValueError, ImportError, RuntimeError) as exc:
        parser.error(f"Rekaman gagal tanpa overwrite: {type(exc).__name__}")
    except Exception as exc:
        # PortAudioError inherits directly from Exception in some
        # sounddevice versions; do not expose a traceback after device
        # failures. Ctrl+C (KeyboardInterrupt) still propagates.
        parser.error(f"Perangkat mikrofon gagal: {type(exc).__name__}. "
                     "Periksa device/izin microphone di Windows.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
