"""Test Piper independently of Ollama, microphone and global hotkeys.

Run: python -m scripts.test_piper --play
Requires SATOU_PIPER_MODEL in .env and pip install -r requirements-piper.txt.
Output stays under workspace/ which is excluded by Git.
"""
import argparse
import threading
import time
import wave
from pathlib import Path

from satou.settings import Settings
from satou.voice.piper_backend import PIPER_ENGINE
from satou.voice.tts import _play_file


def main():
    parser = argparse.ArgumentParser(description="Satou offline Piper TTS test")
    parser.add_argument("--text", default="Halo, aku Satou. Senang bisa berbicara denganmu.")
    parser.add_argument("--play", action="store_true", help="Play synthesized WAV on default speakers")
    args = parser.parse_args()
    settings = Settings()
    if not settings.piper_model:
        raise SystemExit("SATOU_PIPER_MODEL belum diisi pada .env. Lihat docs/PIPER_SETUP.md")

    output_dir = settings.workspace
    output_dir.mkdir(parents=True, exist_ok=True)
    output = Path(output_dir) / "piper_test.wav"

    start = time.perf_counter()
    print("[Piper] Memuat model di CPU...")
    load = PIPER_ENGINE.load(settings.piper_model)
    print(f"[Profile] Piper model load: {load:.2f}s")

    print("[Piper] Membuat audio lokal...")
    synth = PIPER_ENGINE.synthesize(args.text, output, threading.Event(), settings.piper_speed)
    with wave.open(str(output), "rb") as audio:
        duration = audio.getnframes() / audio.getframerate() if audio.getframerate() else 0
    if duration <= 0:
        raise RuntimeError("Piper tidak menghasilkan audio (WAV kosong).")
    print(f"[Profile] Piper synthesis: {synth:.2f}s")
    print(f"[Profile] WAV duration: {duration:.2f}s")
    print(f"[Piper] Audio: {output}")

    if args.play:
        played = _play_file(output, threading.Event())
        print(f"[Profile] Playback: {played:.2f}s")
    print(f"[Piper] Selesai ({time.perf_counter()-start:.2f}s total).")


if __name__ == "__main__":
    main()
