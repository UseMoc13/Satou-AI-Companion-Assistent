"""S10.5-D1: controlled, opt-in, offline-only Whisper profile comparison.

Input: privately recorded PCM16 mono WAVs and a manually checked manifest.
No microphone, screenshots, cloud, tool execution, audio saving or raw text
logging. Whisper models MUST already be cached: local_files_only=True.
No Satou runtime settings are modified.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import statistics
import time
import wave

from scripts.benchmark_stt_intents_s10_5 import _edit_distance, _tokens, _named_target
from satou.tools.structured_router_s10 import route_candidate
from satou.voice.intent_clarity_s10 import needs_screen_target_review

SCHEMA = "satou.stt_audio_profiles.s10.5-d.v1"
PROFILE_LANGUAGES = {"auto": None, "fixed-id": "id", "fixed-en": "en"}
ALLOWED_MODELS = {"tiny", "base", "small"}
LANGUAGES = {"id", "en", "mixed"}
MAX_SAMPLES = 60
MIN_SECONDS = 0.25
MAX_SECONDS = 20


def load_audio_manifest(path: Path) -> list[dict]:
    """Validate a manifest and its WAV metadata, without decoding audio."""
    path = Path(path).resolve()
    root = json.loads(path.read_text(encoding="utf-8-sig"))
    if (type(root) is not dict or set(root) != {"schema", "samples"}
            or root["schema"] != SCHEMA
            or type(root["samples"]) is not list
            or not 1 <= len(root["samples"]) <= MAX_SAMPLES):
        raise ValueError("Expected 1-60 audio samples in S10.5-D manifest")
    output = []
    seen = set()
    for row in root["samples"]:
        if (type(row) is not dict
                or set(row) != {"id", "language", "reference", "audio"}
                or type(row["id"]) is not str
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}", row["id"])
                or row["id"] in seen
                or type(row["language"]) is not str
                or row["language"] not in LANGUAGES
                or type(row["reference"]) is not str
                or not 1 <= len(row["reference"]) <= 300
                or type(row["audio"]) is not str
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\.wav",
                                    row["audio"], re.IGNORECASE)
                or row["audio"].startswith(".")):
            raise ValueError("Invalid sample metadata or WAV basename")
        wav_path = path.parent / row["audio"]
        if wav_path.is_symlink() or not wav_path.is_file():
            raise ValueError("WAV not found or symbolic links are not allowed")
        with wave.open(str(wav_path), "rb") as reader:
            if (reader.getnchannels() != 1
                    or reader.getsampwidth() != 2
                    or reader.getcomptype() != "NONE"
                    or reader.getframerate() not in (16000, 44100, 48000)):
                raise ValueError("WAV must be mono uncompressed PCM16 16/44.1/48kHz")
            duration = reader.getnframes() / reader.getframerate()
            if not MIN_SECONDS <= duration <= MAX_SECONDS:
                raise ValueError("Audio duration must be 0.25-20 seconds")
        if wav_path.stat().st_size > 2_100_000:
            raise ValueError("WAV exceeds 2.1 MB")
        output.append({**row, "_wav": wav_path, "_duration": duration})
        seen.add(row["id"])
    return output


def _percentile(numbers: list[float], fraction: float) -> float | None:
    if not numbers:
        return None
    values = sorted(numbers)
    return round(values[int((len(values) - 1) * fraction)], 3)


def evaluate_profiles(
    samples: list[dict], profiles: tuple[str, ...], model,
    *, beam_size: int = 5,
) -> dict:
    """Measure same samples under each profile; model is injected for tests."""
    if (not profiles or len(set(profiles)) != len(profiles)
            or any(p not in PROFILE_LANGUAGES for p in profiles)
            or not 1 <= beam_size <= 8):
        raise ValueError("Invalid profiles or beam size")
    results = {}
    for profile in profiles:
        word_errors = word_total = char_errors = char_total = 0
        times = []
        changed = drift = review_count = 0
        langs = defaultdict(lambda: {
            "samples": 0, "word_errors": 0, "word_total": 0,
            "duration_ms": [],
        })
        issues = []
        for sample in samples:
            start = time.perf_counter()
            # faster-whisper yields lazily: consume ALL segments before
            # stopping the clock. Do not expose transcription in output.
            segments, _ = model.transcribe(
                str(sample["_wav"]),
                language=PROFILE_LANGUAGES[profile],
                beam_size=beam_size,
                vad_filter=False,
                temperature=0,
                condition_on_previous_text=False,
            )
            hypothesis = " ".join(segment.text.strip() for segment in segments).strip()
            elapsed_ms = (time.perf_counter() - start) * 1000
            reference = sample["reference"]
            rw, hw = _tokens(reference), _tokens(hypothesis)
            errors = _edit_distance(rw, hw)
            rc, hc = " ".join(rw), " ".join(hw)
            cer_errors = _edit_distance(rc, hc)
            word_errors += errors
            word_total += len(rw)
            char_errors += cer_errors
            char_total += len(rc)
            times.append(elapsed_ms)
            group = langs[sample["language"]]
            group["samples"] += 1
            group["word_errors"] += errors
            group["word_total"] += len(rw)
            group["duration_ms"].append(elapsed_ms)
            ref_gate = route_candidate(reference)
            hyp_gate = route_candidate(hypothesis)
            gate_changed = ref_gate != hyp_gate
            rtarget = _named_target(reference) if ref_gate == "screen" else None
            htarget = _named_target(hypothesis) if hyp_gate == "screen" else None
            target_drift = rtarget is not None and (
                hyp_gate != "screen" or rtarget != htarget
            )
            requires_review = needs_screen_target_review(hypothesis)
            changed += int(gate_changed)
            drift += int(target_drift)
            review_count += int(requires_review)
            if gate_changed or target_drift or requires_review:
                issues.append({
                    "id": sample["id"],
                    "intent_changed": gate_changed,
                    "target_drift": target_drift,
                    "review_flagged": requires_review,
                })
        results[profile] = {
            "samples": len(samples),
            "wer": round(word_errors / word_total, 4) if word_total else None,
            "cer": round(char_errors / char_total, 4) if char_total else None,
            "intent_changes": changed,
            "named_target_drift": drift,
            "clarity_review_flagged": review_count,
            "median_stt_ms": round(statistics.median(times), 3) if times else None,
            "p95_stt_ms": _percentile(times, 0.95),
            "by_language": {
                key: {
                    "samples": group["samples"],
                    "wer": round(group["word_errors"] / group["word_total"], 4)
                           if group["word_total"] else None,
                    "median_stt_ms": round(statistics.median(group["duration_ms"]), 3),
                }
                for key, group in sorted(langs.items())
            },
            "issues": issues,  # sample IDs only, never audio/transcript text
        }
    return results


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="S10.5-D1 local Whisper audio profile comparison")
    parser.add_argument("--manifest", type=Path, required=True,
                        help="Private manifest outside Git, beside PCM16 mono WAV files")
    run = parser.add_mutually_exclusive_group(required=True)
    run.add_argument("--check", action="store_true",
                     help="Validate WAV/manifest metadata only; do not load Whisper")
    run.add_argument("--run", action="store_true",
                     help="Explicitly load cached Whisper and transcribe WAVs")
    parser.add_argument("--profiles", default="auto,fixed-id",
                        help="Comma-separated: auto,fixed-id,fixed-en")
    parser.add_argument("--model", choices=sorted(ALLOWED_MODELS), default="small")
    parser.add_argument("--beam-size", type=int, default=5)
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    parser.add_argument("--compute-type", choices=["int8", "float32", "float16"],
                        default="int8")
    args = parser.parse_args(argv)
    profiles = tuple(args.profiles.split(","))
    if (not profiles or len(profiles) != len(set(profiles))
            or any(p not in PROFILE_LANGUAGES for p in profiles)
            or not 1 <= args.beam_size <= 8):
        parser.error("Invalid --profiles or --beam-size")
    try:
        samples = load_audio_manifest(args.manifest)
    except (OSError, ValueError, EOFError, json.JSONDecodeError, wave.Error):
        parser.error("Invalid manifest/WAV. Use the private PCM16 template in "
                     "docs/STT_QUALITY_S10_5_D.md")
    if args.check:
        print(json.dumps({
            "mode": "metadata_only",
            "samples": len(samples),
            "languages": dict(sorted(Counter(x["language"] for x in samples).items())),
            "audio_seconds": round(sum(s["_duration"] for s in samples), 2),
            "profiles": profiles,
            "model": args.model,
            "offline": True,
        }, ensure_ascii=False, indent=2))
        return 0
    try:
        from faster_whisper import WhisperModel
        load_started = time.perf_counter()
        model = WhisperModel(
            args.model, device=args.device, compute_type=args.compute_type,
            local_files_only=True,  # refuse network downloads
        )
        load_seconds = round(time.perf_counter() - load_started, 3)
        data = evaluate_profiles(samples, profiles, model, beam_size=args.beam_size)
    except (OSError, ValueError, RuntimeError, ImportError, TypeError) as exc:
        parser.error(f"Local STT unavailable ({type(exc).__name__}). "
                     "Use a model already cached by faster-whisper; "
                     "no download or Satou setting change was attempted.")
    print(json.dumps({
        "mode": "local_whisper_profiles", "offline": True,
        "model": args.model, "device": args.device,
        "compute_type": args.compute_type, "beam_size": args.beam_size,
        "load_seconds": load_seconds, "profiles": data,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
