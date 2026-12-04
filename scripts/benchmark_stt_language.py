"""Offline S5 benchmark: fixed-id, fixed-en, and Whisper auto language detection.

Usage:
    python -m scripts.benchmark_stt_language --manifest tests/audio_manifest.local.json

Manifest is a JSON list of {"audio": "path/to/recording.wav",
"reference": "what was spoken", "category": "id|en|mixed"}.
Audio/transcripts remain on the local machine; the script prints only
aggregate statistics unless --show-examples is explicitly requested.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import statistics
import time

from satou.settings import Settings
from satou.voice.stt_language import language_plan
from satou.voice.vocabulary import load_vocabulary, whisper_hotwords


def edit_distance(a: list[str], b: list[str]) -> int:
    """Memory-bounded Levenshtein distance; pure standard library."""
    if len(a) < len(b):
        a, b = b, a
    row = list(range(len(b) + 1))
    for i, va in enumerate(a, 1):
        next_row = [i]
        for j, vb in enumerate(b, 1):
            next_row.append(min(
                next_row[-1] + 1,
                row[j] + 1,
                row[j - 1] + (va != vb),
            ))
        row = next_row
    return row[-1]


def normalize_words(text: str) -> list[str]:
    import re
    return re.findall(r"[^\W_]+(?:['’-][^\W_]+)*", text.casefold(), flags=re.UNICODE)


def counts(reference: str, hypothesis: str) -> dict[str, int]:
    ref_words = normalize_words(reference)
    hyp_words = normalize_words(hypothesis)
    ref_chars = list("".join(ref_words))
    hyp_chars = list("".join(hyp_words))
    return {
        "word_errors": edit_distance(ref_words, hyp_words),
        "word_reference": len(ref_words),
        "char_errors": edit_distance(ref_chars, hyp_chars),
        "char_reference": len(ref_chars),
    }


def load_manifest(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        raise ValueError(
            f"Manifest belum ditemukan: {path}. "
            "Buat file JSON dan rekaman audio lokal terlebih dahulu. "
            "Gunakan --init-manifest untuk membuat contoh, "
            "lalu ikuti docs/SPEECH_MULTILINGUAL_S5.md."
        )
    try:
        content = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Manifest tidak dapat dibaca atau JSON tidak valid: {path}") from exc
    if not isinstance(content, list) or not content or len(content) > 100:
        raise ValueError("Manifest must contain 1–100 examples.")
    samples = []
    for obj in content:
        if not isinstance(obj, dict):
            raise ValueError("Each manifest item must be an object.")
        audio, reference, category = obj.get("audio"), obj.get("reference"), obj.get("category")
        if not isinstance(audio, str) or not isinstance(reference, str) or not reference.strip():
            raise ValueError("Each example requires 'audio' and nonempty 'reference' strings.")
        if category not in ("id", "en", "mixed"):
            raise ValueError("Category must be id, en, or mixed.")
        target = (path.parent / audio).resolve()
        if target.suffix.lower() not in (".wav", ".mp3", ".flac", ".m4a") or not target.is_file():
            raise ValueError(f"Audio file must exist with supported extension: {audio}")
        samples.append({"audio": str(target), "reference": reference, "category": category})
    return samples


def benchmark(samples: list[dict[str, str]], *, settings: Settings, model) -> dict:
    hotwords = whisper_hotwords(load_vocabulary()) if settings.stt_vocabulary_enabled else ""
    results = {}
    for mode, forced_language in (("fixed_id", "id"), ("fixed_en", "en"), ("auto", None)):
        plan = language_plan("auto" if forced_language is None else "fixed", forced_language or "id")
        entries = []
        for sample in samples:
            start = time.perf_counter()
            segments, info = model.transcribe(
                sample["audio"], language=plan.whisper_language, beam_size=settings.stt_beam,
                vad_filter=True, condition_on_previous_text=False,
                initial_prompt=settings.stt_prompt or None, hotwords=hotwords or None,
            )
            hypothesis = " ".join(segment.text.strip() for segment in segments).strip()
            duration = time.perf_counter() - start
            scores = counts(sample["reference"], hypothesis)
            entries.append({
                **scores, "seconds": duration, "category": sample["category"],
                "hypothesis": hypothesis, "detected_language": getattr(info, "language", None),
                "detected_probability": getattr(info, "language_probability", None),
            })
        results[mode] = entries
    return results


def aggregate(entries: list[dict]) -> dict[str, float]:
    word_total = sum(row["word_reference"] for row in entries)
    char_total = sum(row["char_reference"] for row in entries)
    return {
        "wer": sum(row["word_errors"] for row in entries) / word_total if word_total else 0.0,
        "cer": sum(row["char_errors"] for row in entries) / char_total if char_total else 0.0,
        "median_seconds": statistics.median(row["seconds"] for row in entries),
    }



def auto_language_diagnostics(entries: list[dict]) -> dict[str, int]:
    """Descriptive Whisper detection counts, not a transcript correctness metric.

    The mixed category has no single correct language label, so do not
    count it as language-detection mismatch. WER/CER use reference text.
    """
    result = {
        "total": len(entries),
        "unsupported": 0,
        "missing": 0,
        "low_score": 0,
        "id_en_mismatch": 0,
        "id_en_evaluated": 0,
        "mixed": 0,
    }
    for row in entries:
        detected = row.get("detected_language")
        category = row.get("category")
        probability = row.get("detected_probability")
        if not isinstance(detected, str) or not detected:
            result["missing"] += 1
        elif detected.lower() not in {"id", "en"}:
            result["unsupported"] += 1
        if (not isinstance(probability, bool) and isinstance(probability, (int, float))
                and 0 <= probability < 0.45):
            result["low_score"] += 1
        if category == "mixed":
            result["mixed"] += 1
        elif category in ("id", "en"):
            result["id_en_evaluated"] += 1
            if isinstance(detected, str) and detected.lower() in ("id", "en"):
                if detected.lower() != category:
                    result["id_en_mismatch"] += 1
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare fixed ID, fixed EN and auto STT on identical local recordings.")
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--init-manifest", action="store_true",
                        help="Create a JSON example (does not create audio)")
    parser.add_argument("--show-examples", action="store_true", help="Print potentially private transcripts")
    args = parser.parse_args()
    manifest_path = args.manifest.resolve()
    if args.init_manifest:
        if manifest_path.exists():
            parser.error("Manifest sudah ada; tidak akan ditimpa.")
        try:
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            template = [
                {"audio": "id_01.wav", "reference": "Satou, buka Visual Studio Code.", "category": "id"},
                {"audio": "en_01.wav", "reference": "Can you explain how PostgreSQL works?", "category": "en"},
                {"audio": "mixed_01.wav", "reference": "Aku ingin deploy Laravel ke Railway.", "category": "mixed"},
            ]
            with manifest_path.open("x", encoding="utf-8") as out:
                json.dump(template, out, ensure_ascii=False, indent=2)
                out.write("\n")
        except OSError as exc:
            parser.error(f"Tidak dapat membuat manifest: {exc}")
        print(f"Contoh manifest dibuat: {manifest_path}")
        print("Rekam audio .wav yang sesuai, lalu sesuaikan transkrip acuan dengan ucapan aktual.")
        print("File audio TIDAK dibuat secara otomatis. Jalankan lagi tanpa --init-manifest.")
        return
    try:
        samples = load_manifest(manifest_path)
    except ValueError as exc:
        parser.error(str(exc))
    settings = Settings()
    from faster_whisper import WhisperModel
    model = WhisperModel(settings.stt_model, device=settings.stt_device, compute_type=settings.stt_compute)
    results = benchmark(samples, settings=settings, model=model)
    for mode, entries in results.items():
        print(f"Mode: {mode} | Samples: {len(entries)}")
        for category in ("id", "en", "mixed"):
            subset = [row for row in entries if row["category"] == category]
            if not subset:
                continue
            score = aggregate(subset)
            print(f"  {category}: n={len(subset)} WER={score['wer']:.1%} CER={score['cer']:.1%} "
                  f"median={score['median_seconds']:.2f}s")
        overall = aggregate(entries)
        print(f"  OVERALL: WER={overall['wer']:.1%} CER={overall['cer']:.1%} "
              f"median={overall['median_seconds']:.2f}s")
        if mode == "auto":
            diag = auto_language_diagnostics(entries)
            print(f"  Auto detection diagnostics: unsupported={diag['unsupported']}, "
                  f"missing={diag['missing']}, low-score(<0.45)={diag['low_score']}, "
                  f"id/en mismatch={diag['id_en_mismatch']}/{diag['id_en_evaluated']}, "
                  f"mixed/unscored={diag['mixed']}")
            print("  Detection labels and scores are diagnostics, NOT transcription correctness.")
        if args.show_examples:
            for index, entry in enumerate(entries, 1):
                print(f"  {index}. {entry['category']} detected={entry['detected_language']} "
                      f"transcript={entry['hypothesis']!r}")
    print("Numbers describe only this labeled local sample, not general STT accuracy.")
    print("Timing is order-dependent; rerun with more samples before selecting a voice default.")


if __name__ == "__main__":
    main()
