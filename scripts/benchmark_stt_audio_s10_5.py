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
import math
import os
from pathlib import Path
import tempfile
import re
import statistics
import time
import wave

from scripts.benchmark_stt_intents_s10_5 import _edit_distance, _tokens, _named_target, same_named_target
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
    """Validate D1 manifest/WAV metadata without decoding or uploading audio."""
    path = Path(path).resolve()
    root = json.loads(path.read_text(encoding="utf-8-sig"))
    if type(root) is not dict or set(root) != {"schema", "samples"}:
        raise ValueError("Format manifest tidak dikenal; gunakan manifest audio S10.5-D1.")
    if root["schema"] != SCHEMA:
        raise ValueError("Skema salah: manifest S10.5-C tidak dapat dipakai untuk S10.5-D1.")
    if type(root["samples"]) is not list or not 1 <= len(root["samples"]) <= MAX_SAMPLES:
        raise ValueError("Manifest audio harus memuat 1–60 sampel; buat manifest untuk WAV yang ada.")
    return _validate_audio_samples(path, root["samples"])


def _validate_audio_samples(path: Path, rows: list[dict]) -> list[dict]:
    """Validate private WAV basenames and wave headers for already-loaded rows."""
    output = []
    seen = set()
    for row in rows:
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
    """Nearest-rank quantile; never report p95 below median for two clips.

    Small-sample p95 values are descriptive only and not stable latency
    estimates. Avoid floor((n-1)*q), which selected the minimum at n=2.
    """
    if not 0 <= fraction <= 1:
        raise ValueError("Percentile must be between 0 and 1")
    if not numbers:
        return None
    values = sorted(numbers)
    index = max(0, math.ceil(len(values) * fraction) - 1)
    return round(values[index], 3)


def evaluate_profiles(
    samples: list[dict], profiles: tuple[str, ...], model,
    *, beam_size: int = 5, inspect_id: str | None = None,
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
        changed = drift = review_count = screen_lost = screen_target_changed = screen_added = 0
        langs = defaultdict(lambda: {
            "samples": 0, "word_errors": 0, "word_total": 0,
            "duration_ms": [],
        })
        issues = []
        inspected = None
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
            if inspect_id is not None and sample["id"] == inspect_id:
                # Only on explicit opt-in; output may contain sensitive words.
                inspected = {"id": inspect_id,
                             "reference": reference, "hypothesis": hypothesis}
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
                hyp_gate != "screen" or not same_named_target(rtarget, htarget)
            )
            # Distinguish a missed screen request (fail-closed, not a scan)
            # from a wrong target in a still-routed screen request.
            lost = ref_gate == "screen" and hyp_gate != "screen"
            target_changed = (ref_gate == "screen" and hyp_gate == "screen"
                              and rtarget is not None
                              and not same_named_target(rtarget, htarget))
            added = ref_gate != "screen" and hyp_gate == "screen"
            requires_review = needs_screen_target_review(hypothesis)
            changed += int(gate_changed)
            drift += int(target_drift)
            screen_lost += int(lost)
            screen_target_changed += int(target_changed)
            screen_added += int(added)
            review_count += int(requires_review)
            if gate_changed or target_drift or requires_review:
                issues.append({
                    "id": sample["id"],
                    "intent_changed": gate_changed,
                    "target_drift": target_drift,
                    "screen_intent_lost": lost,
                    "screen_target_changed": target_changed,
                    "screen_intent_added": added,
                    "review_flagged": requires_review,
                })
        results[profile] = {
            "samples": len(samples),
            "wer": round(word_errors / word_total, 4) if word_total else None,
            "cer": round(char_errors / char_total, 4) if char_total else None,
            "intent_changes": changed,
            "named_target_drift": drift,
            "screen_intent_lost": screen_lost,
            "screen_target_changed": screen_target_changed,
            "screen_intent_added": screen_added,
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
            "issues": issues,  # sample IDs only by default
        }
        if inspect_id is not None:
            results[profile]["inspected"] = inspected
    return results


def initialize_single_manifest(path: Path, *, audio: str, language: str,
                               reference: str) -> None:
    """Create one validated D1 entry; never overwrite existing user files."""
    path = Path(path).resolve()
    if path.exists() or path.is_symlink():
        raise FileExistsError("Manifest sudah ada. Jangan timpa data benchmark lama.")
    rows = [{
        "id": "mic-01", "language": language,
        "reference": reference, "audio": audio,
    }]
    _validate_audio_samples(path, rows)
    with path.open("x", encoding="utf-8") as handle:
        json.dump({"schema": SCHEMA, "samples": rows},
                  handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def append_audio_sample(path: Path, *, sample_id: str, audio: str,
                        language: str, reference: str) -> int:
    """Atomically append one explicitly specified local WAV to existing D1 manifest.

    Existing rows and the new WAV must validate before modifying the
    manifest. Duplicate sample IDs/audio names are refused. No audio is
    copied, transcribed, or uploaded. Outputs report counts only.
    """
    path = Path(path).resolve()
    rows = load_audio_manifest(path)
    if len(rows) >= MAX_SAMPLES:
        raise ValueError("Manifest sudah berisi maksimal 60 sampel.")
    row = {"id": sample_id, "audio": audio,
           "language": language, "reference": reference}
    if any(existing["audio"].casefold() == audio.casefold()
           for existing in rows):
        raise ValueError("Nama audio sudah digunakan dalam manifest.")
    original_rows = [
        {k: item[k] for k in ("id", "language", "reference", "audio")}
        for item in rows
    ]
    _validate_audio_samples(path, original_rows + [row])
    # New file is fully validated before the original is replaced.
    tmp_path = None
    try:
        fd, name = tempfile.mkstemp(
            prefix=".satou-stt-audio-", suffix=".json", dir=str(path.parent)
        )
        tmp_path = Path(name)
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            json.dump({"schema": SCHEMA, "samples": original_rows + [row]},
                      output, ensure_ascii=False, indent=2)
            output.write("\n")
        load_audio_manifest(tmp_path)
        os.replace(tmp_path, path)
    finally:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink()
    return len(original_rows) + 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="S10.5-D1 local Whisper audio profile comparison")
    parser.add_argument("--manifest", type=Path, required=True,
                        help="Private manifest outside Git, beside PCM16 mono WAV files")
    run = parser.add_mutually_exclusive_group(required=True)
    run.add_argument("--check", action="store_true",
                     help="Validate WAV/manifest metadata only; do not load Whisper")
    run.add_argument("--run", action="store_true",
                     help="Explicitly load cached Whisper and transcribe WAVs")
    run.add_argument("--init-manifest", action="store_true",
                     help="Create one audio D1 manifest for an existing private WAV")
    run.add_argument("--add-sample", action="store_true",
                     help="Atomically add one existing WAV to the private D1 manifest")
    parser.add_argument("--id", dest="sample_id", type=str,
                        help="Unique identifier for --add-sample")
    parser.add_argument("--audio", type=str,
                        help="WAV basename in same directory as manifest (init only)")
    parser.add_argument("--language", choices=sorted(LANGUAGES),
                        help="Real spoken language (init only)")
    parser.add_argument("--reference", type=str,
                        help="Exact words spoken during recording (init only)")
    parser.add_argument("--profiles", default="auto,fixed-id",
                        help="Comma-separated: auto,fixed-id,fixed-en")
    parser.add_argument("--model", choices=sorted(ALLOWED_MODELS), default="small")
    parser.add_argument("--beam-size", type=int, default=5)
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    parser.add_argument("--compute-type", choices=["int8", "float32", "float16"],
                        default="int8")
    parser.add_argument("--inspect-id",
                        help="EXPLICIT opt-in: print reference and Whisper transcript "
                             "for one sample ID to local terminal; do not share output")
    args = parser.parse_args(argv)
    profiles = tuple(args.profiles.split(","))
    if (not profiles or len(profiles) != len(set(profiles))
            or any(p not in PROFILE_LANGUAGES for p in profiles)
            or not 1 <= args.beam_size <= 8):
        parser.error("Invalid --profiles or --beam-size")
    if args.init_manifest:
        if not (args.audio and args.language and args.reference):
            parser.error("--init-manifest membutuhkan --audio, --language dan "
                         "--reference sesuai rekaman asli.")
        try:
            initialize_single_manifest(
                args.manifest, audio=args.audio,
                language=args.language, reference=args.reference,
            )
        except FileExistsError:
            parser.error("Manifest sudah ada; tidak akan ditimpa. "
                         "Gunakan --check atau buat nama manifest lain.")
        except (OSError, ValueError, wave.Error) as exc:
            if isinstance(exc, ValueError):
                parser.error(f"Manifest/WAV tidak valid: {exc}")
            parser.error("WAV tidak dapat dibaca. Pastikan file WAV mono PCM16 "
                         "berada di folder yang sama dengan manifest.")
        print("[Satou] Manifest S10.5-D1 dibuat untuk 1 WAV. "
              "Referensi disimpan lokal; gunakan --check untuk validasi.")
        return 0
    if args.add_sample:
        if not (args.sample_id and args.audio and args.language and args.reference):
            parser.error("--add-sample membutuhkan --id, --audio, "
                         "--language dan --reference dari rekaman sebenarnya.")
        try:
            count = append_audio_sample(
                args.manifest, sample_id=args.sample_id, audio=args.audio,
                language=args.language, reference=args.reference,
            )
        except (OSError, ValueError, EOFError, json.JSONDecodeError, wave.Error):
            parser.error("Sampel tidak bisa ditambahkan. Periksa WAV mono PCM16, "
                         "manifest D1 yang ada, ID unik dan nama WAV yang belum dipakai. "
                         "Manifest lama tidak ditimpa.")
        print(f"[Satou] Sampel WAV ditambahkan secara lokal. Total: {count}. "
              "Isi rekaman/transkrip tidak ditampilkan.")
        return 0
    if args.sample_id or args.audio or args.language or args.reference:
        parser.error("--id/--audio/--language/--reference hanya untuk "
                     "--init-manifest (tanpa --id) atau --add-sample.")
    if not args.manifest.is_file():
        parser.error("Manifest audio S10.5-D1 belum ditemukan. Tentukan "
                     "$manifest = Join-Path $audioDir 'manifest.json', "
                     "lalu jalankan --init-manifest terlebih dahulu.")
    try:
        samples = load_audio_manifest(args.manifest)
    except (OSError, EOFError, json.JSONDecodeError, wave.Error):
        parser.error("File manifest atau WAV tidak bisa dibaca. "
                     "Lihat docs/STT_QUALITY_S10_5_D.md.")
    except ValueError as exc:
        parser.error(f"Manifest S10.5-D1 tidak valid: {exc}")
    if args.inspect_id and not args.run:
        parser.error("--inspect-id hanya bisa digunakan bersama --run.")
    if args.inspect_id and args.inspect_id not in {x["id"] for x in samples}:
        parser.error("ID sampel tidak ditemukan dalam manifest.")
    if args.inspect_id:
        print("[Satou] PRIVASI: --inspect-id akan menampilkan teks transkrip "
              "sampel terpilih di terminal lokal. Jangan bagikan mentahnya.")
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
        data = evaluate_profiles(
            samples, profiles, model, beam_size=args.beam_size,
            inspect_id=args.inspect_id,
        )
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
