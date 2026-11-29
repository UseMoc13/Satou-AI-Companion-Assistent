"""C5.3 opt-in local Supertonic A/B WAV generator for owner listening.

Generate a baseline (8 ONNX steps) and an experimental candidate (7 or 6)
using a FIXED non-personal Indonesian phrase and the same local worker/voice.
No microphone, playback, Groq, chat history, memory or HTTP calls.
The regular Capri configuration remains unchanged until the owner explicitly
edits SATOU_CAPRI_SUPERTONIC_STEP_EXPERIMENT in .env.
"""
from __future__ import annotations

from array import array
import argparse
import json
import re
from pathlib import Path
import statistics
import sys
import tempfile
import threading
import time
import wave

from satou.settings import ROOT, Settings
from satou.voice.runtime_style import _VoiceSettings, preset_for, voice_settings

_FIXED_PUBLIC_PHRASE = "Halo, aku Capri. Senang bisa mengobrol denganmu hari ini."
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}\Z")


def _wav_summary(path: Path) -> dict:
    """Return WAV metadata/peak only; never return or print audio bytes."""
    with wave.open(str(path), "rb") as reader:
        channels = reader.getnchannels()
        sample_width = reader.getsampwidth()
        rate = reader.getframerate()
        frames = reader.getnframes()
        if (channels != 1 or sample_width != 2 or
                reader.getcomptype() != "NONE" or
                not 16000 <= rate <= 48000 or
                not 0 < frames <= rate * 46):
            raise ValueError("C5.3 generated WAV is invalid")
        pcm = reader.readframes(frames)
        if len(pcm) != frames * 2:
            raise ValueError("C5.3 WAV truncated")
    samples = array("h")
    samples.frombytes(pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    peak = max(abs(value) for value in samples)
    return {
        "duration_ms": round(frames * 1000.0 / rate, 3),
        "sample_rate_hz": rate,
        "peak_pcm16": peak,
    }


def run_ab(settings, run_id: str, *, candidate: int = 7, repeats: int = 3,
           worker_factory=None, clock=None) -> dict:
    """Owner-invoked one-shot trial; refuses overwritten WAV and odd settings.

    During repetitions the first WAV of each variant is kept for listening;
    all later samples use temporary files that are deleted automatically.
    Every trial calls the SAME warm persistent ONNX worker. Trial order
    alternates to reduce first-run bias; no speed or quality claim is made.
    """
    if type(candidate) is not int or candidate not in (6, 7):
        raise ValueError("C5.3 candidate must be 6 or 7")
    if type(repeats) is not int or not 2 <= repeats <= 6:
        raise ValueError("C5.3 repetitions must be 2..6")
    if type(run_id) is not str or not _ID.fullmatch(run_id):
        raise ValueError("C5.3 invalid run id")
    if type(getattr(settings, "supertonic_steps", None)) is not int or settings.supertonic_steps != 8:
        raise ValueError("C5.3 baseline requires exactly eight steps")

    parent = ROOT / "benchmarks" / "c5-3-local"
    folder = parent / run_id
    # Reject link/substitute targets and existing sessions before starting
    # synthesis. Never overwrite an existing voice sample.
    if folder.is_symlink() or folder.exists() or parent.is_symlink():
        raise ValueError("C5.3 output run already exists or is a link")

    if worker_factory is None:
        from satou.voice.supertonic_backend import _Worker
        worker_factory = _Worker
    if clock is None:
        clock = time.perf_counter

    # Reuse the effective Capri base voice identity if a saved Voice
    # Studio preset explicitly overrides F1..F5. Experiment WAVs remain
    # raw ONNX audio (without effects), not a claim of full DSP parity.
    capri = _VoiceSettings(settings, character_id="capri")
    capri = voice_settings(capri, preset_for(capri, "supertonic"))
    baseline_settings = _VoiceSettings(
        capri, supertonic_steps=8,
        capri_supertonic_step_experiment="off")
    candidate_settings = _VoiceSettings(
        capri, supertonic_steps=8,
        capri_supertonic_step_experiment=str(candidate))
    settings_by_name = {
        "baseline": baseline_settings, "candidate": candidate_settings
    }
    times = {"baseline": [], "candidate": []}
    specs = {}
    worker = worker_factory()
    stop = threading.Event()
    try:
        start = clock()
        worker._start(baseline_settings, stop,
                      int(getattr(settings, "supertonic_timeout", 90)))
        warmup_ms = round((clock() - start) * 1000, 3)

        # Only create the run folder after the worker is actually ready.
        parent.mkdir(parents=True, exist_ok=True)
        folder.mkdir(exist_ok=False)
        for round_index in range(repeats):
            order = ("baseline", "candidate") if round_index % 2 == 0 else (
                "candidate", "baseline")
            with tempfile.TemporaryDirectory(
                dir=str(folder), prefix="temp_trial_"
            ) as temp:
                for label in order:
                    output = (
                        folder / f"{label}-{8 if label == 'baseline' else candidate}.wav"
                        if round_index == 0
                        else Path(temp) / (label + ".wav")
                    )
                    start = clock()
                    success = worker.synthesize(
                        _FIXED_PUBLIC_PHRASE, "id", output,
                        settings_by_name[label], stop)
                    elapsed_ms = round((clock() - start) * 1000, 3)
                    if success is not True:
                        raise RuntimeError("C5.3 local Supertonic synthesis failed")
                    spec = _wav_summary(output)
                    times[label].append(elapsed_ms)
                    if label not in specs:
                        specs[label] = spec
        med_base = round(statistics.median(times["baseline"]), 3)
        med_candidate = round(statistics.median(times["candidate"]), 3)
        return {
            "schema": "capri_supertonic_steps_ab_c5_3_v1",
            "mode": "local_manual_audition_only",
            "baseline_steps": 8,
            "candidate_steps": candidate,
            "repetitions_per_variant": repeats,
            "worker_preload_ms": warmup_ms,
            "synthesis_ms": {
                "baseline_samples": times["baseline"],
                "candidate_samples": times["candidate"],
                "baseline_p50_ms": med_base,
                "candidate_p50_ms": med_candidate,
                "candidate_minus_baseline_p50_ms": round(
                    med_candidate - med_base, 3),
            },
            "wav": specs,
            "saved_wav_names": [
                "baseline-8.wav", f"candidate-{candidate}.wav"
            ],
            "quality_verified": False,
            "production_setting_changed": False,
            "notes": "A/B is descriptive. Listen to both WAVs before opt-in.",
        }
    finally:
        worker.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Explicit local Capri raw Supertonic 8-vs-7/6 step A/B. "
                    "No conversation text, voice playback or cloud calls.")
    parser.add_argument("--run-id", required=True,
                        help="short alphanumeric local run identifier")
    parser.add_argument("--candidate", type=int, choices=(7, 6), default=7)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args(argv)
    try:
        report = run_ab(Settings(), args.run_id,
                        candidate=args.candidate, repeats=args.repeats)
    except (ValueError, RuntimeError, OSError, wave.Error):
        # Do not reflect local source paths, model errors or env content.
        print("C5.3: uji WAV lokal gagal/ditolak. Pengaturan produksi "
              "tidak diubah.", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
