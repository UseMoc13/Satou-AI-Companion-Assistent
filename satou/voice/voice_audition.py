"""Audition a licensed, local Piper voice without starting Ollama or microphone.

Usage:
    python -m satou.voice.voice_audition --profile default
    python -m satou.voice.voice_audition --profile custom --text "Halo, aku Satou."
"""
from __future__ import annotations

import argparse
from dataclasses import replace
import threading
import time

DEFAULT_SAMPLE = "Halo! Aku Satou. Senang bisa menemanimu hari ini."


def audition(settings, *, profile: str | None = None, text: str = DEFAULT_SAMPLE) -> float:
    from satou.voice.voice_profiles import validate_selected_voice
    from satou.voice.tts import speak

    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 240:
        raise ValueError("Contoh teks harus 1 sampai 240 karakter.")
    choice = profile or getattr(settings, "voice_profile", "default")
    model = validate_selected_voice(settings, profile=choice)
    sample = replace(
        settings, voice_profile=choice, tts_backend="piper",
        piper_model=str(model) if choice == "default" else getattr(settings, "piper_model", ""),
        piper_custom_model=str(model) if choice == "custom" else getattr(settings, "piper_custom_model", ""),
    )
    started = time.perf_counter()
    actual = speak(text, sample, threading.Event())
    if actual != "piper":
        raise RuntimeError("Audisi harus menggunakan Piper lokal.")
    return time.perf_counter() - started


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="S8.1 audisi suara Piper lokal")
    parser.add_argument("--profile", choices=("default", "custom"), default=None)
    parser.add_argument("--text", default=DEFAULT_SAMPLE)
    args = parser.parse_args(argv)
    from satou.settings import Settings
    try:
        seconds = audition(Settings(), profile=args.profile, text=args.text)
    except (ValueError, FileNotFoundError, RuntimeError, OSError) as exc:
        print(f"[Satou] Audisi gagal: {exc}")
        return 1
    print(f"[Satou] Audisi Piper selesai ({seconds:.2f}s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
