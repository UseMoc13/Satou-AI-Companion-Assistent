"""S8.4-A — Explicit offline Supertonic -> RVC audition. NOT a live voice mode.

Example:
python -m scripts.rvc_offline_audition --rvc-python .venv-rvc/Scripts/python.exe \
  --rvc-source models/rvc-runtime --rvc-model models/rvc-voices/myvoice.pth \
  --output-dir workspace/rvc-audition
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path
import threading
import time

from satou.settings import ROOT, Settings
from satou.voice.rvc_offline import RvcOfflineConfig, convert_offline
from satou.voice.supertonic_backend import WORKER


def resolve_project_path(text: str) -> Path:
    path = Path(text).expanduser()
    return (path if path.is_absolute() else ROOT / path).resolve()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Local, offline Satou RVC audition (no live voice changes)")
    parser.add_argument("--rvc-python", required=True)
    parser.add_argument("--rvc-source", required=True)
    parser.add_argument("--rvc-model", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--input-wav", help="Reuse an existing trusted WAV for fair A/B comparisons")
    parser.add_argument("--rvc-index", help="Explicit .index file; required when index-rate > 0")
    parser.add_argument("--speaker-id", type=int, help="Explicit speaker ID; default uses RVC selection")
    parser.add_argument("--pitch", type=int, default=0)
    parser.add_argument("--f0-method", choices=("pm", "rmvpe"), default="pm")
    parser.add_argument("--index-rate", type=float, default=0)
    args = parser.parse_args(argv)

    destination = resolve_project_path(args.output_dir)
    original = destination / "satou-original.wav"
    converted = destination / "satou-rvc.wav"
    config = RvcOfflineConfig(
        python=resolve_project_path(args.rvc_python),
        source=resolve_project_path(args.rvc_source),
        model=resolve_project_path(args.rvc_model),
        pitch=args.pitch, f0_method=args.f0_method,
        index_rate=args.index_rate,
        index=resolve_project_path(args.rvc_index) if args.rvc_index else None,
        speaker_id=args.speaker_id,
    )
    config.validate()
    if original.exists() or converted.exists():
        parser.error("Audition output exists: choose a new --output-dir")
    destination.mkdir(parents=True, exist_ok=True)
    cancel = threading.Event()
    settings = Settings()
    try:
        if args.input_wav:
            existing = resolve_project_path(args.input_wav)
            if not existing.is_file() or existing.suffix.lower() != ".wav":
                parser.error("--input-wav must refer to an existing WAV file")
            if existing == original or existing == converted:
                parser.error("--input-wav cannot be inside the selected output filenames")
            shutil.copy2(existing, original)
            tts_duration = None
        else:
            started = time.perf_counter()
            if not WORKER.synthesize(
                "Halo, aku Satou. Senang bisa berbicara denganmu.",
                "id", original, settings, cancel
            ):
                raise RuntimeError("Supertonic audition cancelled")
            tts_duration = time.perf_counter() - started
        conversion_duration = convert_offline(original, converted, config, cancel)
        if tts_duration is None:
            print("Supertonic synthesis: reused existing WAV (not timed)")
        else:
            print(f"Supertonic synthesis: {tts_duration:.2f}s")
        print(f"RVC offline conversion: {conversion_duration:.2f}s")
        print(f"Original WAV: {original}")
        print(f"Converted WAV: {converted}")
        print("Compare these files by listening locally. Live voice mode was not changed.")
        return 0
    except KeyboardInterrupt:
        cancel.set()
        print("RVC audition interrupted. Live Satou configuration unchanged.")
        return 130
    finally:
        WORKER.close()


if __name__ == "__main__":
    raise SystemExit(main())
