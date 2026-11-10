"""E5g-d3: explicit, local, same-audio Whisper prompt comparison.

Run with: python -m satou.voice.stt_benchmark --record-seconds 5
This script is a MANUAL evaluation tool, never used by voice mode.
It does not save audio, transcripts, benchmarks, user terms or vocabulary.
It cannot automatically download a Whisper model (local_files_only=True).
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import re
import sys
import time
import wave

from satou.voice.contextual_stt import (
    MAX_PROMPT_CHARS, append_topic_hints,
)
from satou.voice.engine import SAMPLE_RATE, join_segments
from satou.voice.audio_quality import confidence_score, prepare_pcm

MAX_SECONDS = 15
MAX_TERMS = 6
BASE_PROMPT = "Satou, Ollama, Python, Windows."
TERM_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .+_-]{0,39}\Z")


@dataclass(frozen=True)
class BenchmarkArm:
    label: str
    prompt: str


@dataclass(frozen=True)
class BenchmarkResult:
    label: str
    text: str
    elapsed_seconds: float
    avg_logprob: float | None
    wer: float | None
    entity_present: bool | None


def parse_candidate_terms(raw: str) -> tuple[str, ...]:
    """No implicit new term learning; only explicit short public eval hints."""
    if type(raw) is not str or not raw:
        return ()
    parts = tuple(term.strip() for term in raw.split(","))
    if (len(parts) > MAX_TERMS or
            any(not TERM_PATTERN.fullmatch(term) for term in parts)):
        raise ValueError("Terms: maximum 6, each 1-40 basic letters/digits/punctuation")
    if len(set(term.casefold() for term in parts)) != len(parts):
        raise ValueError("Duplicate candidate terms")
    return parts


def candidate_prompt(base: str, terms: tuple[str, ...]) -> str:
    """Preserve base prompt; refuse overflow instead of truncating user terms."""
    if not terms:
        return base
    result = base.rstrip().rstrip(".") + ". " + ", ".join(terms) + "."
    if len(result) > MAX_PROMPT_CHARS:
        raise ValueError("Candidate prompt exceeds 240 characters")
    return result


def make_arms(base_prompt: str, topic: str, terms: tuple[str, ...]) -> tuple[BenchmarkArm, ...]:
    """Prevalidate prompts before touching the microphone/model."""
    if not isinstance(base_prompt, str) or not base_prompt.strip() or len(base_prompt) > MAX_PROMPT_CHARS:
        raise ValueError("Base prompt must be 1-240 characters")
    if topic not in {"none", "games", "programming"}:
        raise ValueError("Topic must be none, games or programming")
    arms = [BenchmarkArm("baseline", base_prompt)]
    if topic != "none":
        topic_prompt = append_topic_hints(base_prompt, topic)
        if topic_prompt == base_prompt:
            raise ValueError("Topic hint arm is identical to baseline; shorten base prompt")
        arms.append(BenchmarkArm("topic", topic_prompt))
    if terms:
        candidate = candidate_prompt(base_prompt, terms)
        if candidate == base_prompt:
            raise ValueError("Candidate arm is identical to baseline")
        arms.append(BenchmarkArm("candidate", candidate))
    if len(arms) < 2:
        raise ValueError("Need at least two distinct arms: topic or explicit terms")
    if len({a.prompt for a in arms}) != len(arms):
        raise ValueError("Benchmark arms must have distinct prompts")
    return tuple(arms)


def load_pcm_wav(audio_path: Path) -> bytes:
    """Read one expressly selected, bounded, local PCM 16kHz mono WAV."""
    if audio_path.is_symlink() or not audio_path.is_file() or audio_path.suffix.casefold() != ".wav":
        raise ValueError("Audio must be a regular, non-symlink .wav file")
    if audio_path.stat().st_size > MAX_SECONDS * SAMPLE_RATE * 2 + 4096:
        raise ValueError("WAV too large (max 15s of 16kHz mono PCM)")
    try:
        with wave.open(str(audio_path), "rb") as wav:
            if (wav.getnchannels() != 1 or wav.getsampwidth() != 2 or
                    wav.getframerate() != SAMPLE_RATE or
                    wav.getcomptype() != "NONE"):
                raise ValueError("WAV must be 16kHz mono 16-bit uncompressed PCM")
            frames = wav.getnframes()
            if not (SAMPLE_RATE // 3 <= frames <= MAX_SECONDS * SAMPLE_RATE):
                raise ValueError("Audio duration must be 0.33-15 seconds")
            payload = wav.readframes(frames)
        if len(payload) != frames * 2:
            raise ValueError("Truncated WAV")
        return payload
    except (EOFError, wave.Error, OSError) as exc:
        raise ValueError("Unreadable or invalid WAV") from exc


def record_pcm(seconds: int, mic_device: str = "") -> bytes:
    """One explicit foreground capture. Match SATOU_MIC_DEVICE if supplied."""
    if type(seconds) is not int or not (1 <= seconds <= MAX_SECONDS):
        raise ValueError("Recording seconds must be 1-15")
    if type(mic_device) is not str or len(mic_device) > 128 or any(
            ord(ch) < 32 or ord(ch) == 127 for ch in mic_device):
        raise ValueError("Invalid microphone device selection")
    selected = mic_device.strip()
    device = int(selected) if selected.isdecimal() else (selected or None)
    import sounddevice as sd
    print(f"[Benchmark] Mulai rekam {seconds} detik SEKARANG (hanya RAM)...", flush=True)
    if device is None:
        print("[Benchmark] Mikrofon: input default sounddevice. "
              "Pastikan sama dengan mikrofon voice Satou.")
    else:
        print("[Benchmark] Mikrofon: SATOU_MIC_DEVICE / --mic-device (dipilih eksplisit).")
    kwargs = dict(samplerate=SAMPLE_RATE, channels=1, dtype="int16")
    if device is not None:
        kwargs["device"] = device
    samples = sd.rec(seconds * SAMPLE_RATE, **kwargs)
    sd.wait()
    return samples.tobytes()


def tokenize_words(text: str) -> tuple[str, ...]:
    return tuple(re.findall(r"[^\W_]+", text.casefold(), re.UNICODE))


def word_error_rate(reference: str, hypothesis: str) -> float:
    """Ordinary word edit distance, not a semantic or truth metric."""
    target, actual = tokenize_words(reference), tokenize_words(hypothesis)
    if not target:
        raise ValueError("Reference needs at least one word")
    previous = list(range(len(actual) + 1))
    for i, token in enumerate(target, start=1):
        current = [i]
        for j, word in enumerate(actual, start=1):
            current.append(min(
                previous[j] + 1,
                current[j - 1] + 1,
                previous[j - 1] + (token != word)
            ))
        previous = current
    return previous[-1] / len(target)


def contains_entity(text: str, entity: str) -> bool:
    """Lexical exact phrase check, not evidence that it was *spoken*."""
    return bool(re.search(
        r"(?<!\w)" + re.escape(entity.casefold()) + r"(?!\w)",
        text.casefold()
    ))


def run_arms(model, waveform, arms: tuple[BenchmarkArm, ...], *,
             language: str = "id", beam: int = 5,
             reference: str | None = None, entity: str | None = None,
             vad_filter: bool = True
             ) -> tuple[BenchmarkResult, ...]:
    """Same audio object and decoder settings for every comparison arm."""
    results: list[BenchmarkResult] = []
    for arm in arms:
        started = time.perf_counter()
        segments, _ = model.transcribe(
            waveform,
            language=language, vad_filter=vad_filter, beam_size=beam,
            condition_on_previous_text=False, initial_prompt=arm.prompt,
        )
        segments = list(segments)
        elapsed = time.perf_counter() - started
        transcript = join_segments(segments)
        results.append(BenchmarkResult(
            label=arm.label,
            text=transcript,
            elapsed_seconds=elapsed,
            avg_logprob=confidence_score(segments),
            wer=(word_error_rate(reference, transcript) if reference is not None else None),
            entity_present=(contains_entity(transcript, entity) if entity is not None else None),
        ))
    return tuple(results)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Manual read-only local Whisper comparison; no automatic audio saving."
    )
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--audio", type=Path, help="Existing 16kHz mono PCM16 .wav")
    src.add_argument("--record-seconds", type=int, metavar="1..15",
                     help="Record explicitly once to RAM; never saved")
    parser.add_argument("--topic", choices=("none", "games", "programming"), default="games")
    parser.add_argument("--terms", default="",
                        help="Comma-separated, explicit optional terms (not learned)")
    parser.add_argument("--reference", default=None,
                        help="Intended spoken sentence; may remain in shell history")
    parser.add_argument("--entity", default=None,
                        help="Exact lexical entity string to check; not truth verification")
    parser.add_argument("--base-prompt", default=BASE_PROMPT)
    parser.add_argument("--model", default=os.getenv("SATOU_STT_MODEL", "base"),
                        choices=("tiny", "base", "small", "medium"))
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--compute", choices=("int8", "float16", "float32"), default="int8")
    parser.add_argument("--beam", type=int, default=5)
    parser.add_argument("--language", choices=("id", "en"), default="id")
    parser.add_argument("--mic-device", default=os.getenv("SATOU_MIC_DEVICE", ""),
                        help="Same input device as voice mode (SATOU_MIC_DEVICE). "
                             "Index or sounddevice device name.")
    parser.add_argument("--disable-vad", action="store_true",
                        help="DIAGNOSTIC ONLY: retry manually with VAD disabled; "
                             "may hallucinate on silence, not comparable to live voice.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.record_seconds is not None and not 1 <= args.record_seconds <= MAX_SECONDS:
            raise ValueError("Record duration must be 1-15 seconds")
        if not 1 <= args.beam <= 8:
            raise ValueError("Beam must be 1-8")
        if args.reference is not None and (
                len(args.reference) > 500 or not tokenize_words(args.reference)):
            raise ValueError("Reference must contain 1-500 chars and words")
        if args.entity is not None and (
                not 1 <= len(args.entity) <= 80 or
                any(ord(ch) < 32 for ch in args.entity)):
            raise ValueError("Entity must be a short one-line string")
        terms = parse_candidate_terms(args.terms)
        arms = make_arms(args.base_prompt, args.topic, terms)

        if args.audio is not None:
            pcm = load_pcm_wav(args.audio)
        else:
            if args.mic_device:
                pcm = record_pcm(args.record_seconds, args.mic_device)
            else:
                pcm = record_pcm(args.record_seconds)
        # Match ordinary voice preprocessing ONCE before comparing arms.
        # All prompts still receive the same bounded, prepared waveform.
        pcm, quality = prepare_pcm(pcm, enabled=True)
        if quality["rms"] < 0.003:
            raise ValueError("Mikrofon terlalu pelan / rekaman hening")
        print(f"[Benchmark] Audio RMS={quality['rms']:.3f}, "
              f"peak={quality['peak']:.3f}, gain={quality['gain']:.2f}x")
        import numpy as np
        waveform = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0
        # Import only AFTER explicit manual invocation; cached files only.
        from faster_whisper import WhisperModel
        print("[Benchmark] Memuat model yang SUDAH tersedia lokal; tidak mengunduh...", flush=True)
        model = WhisperModel(
            args.model, device=args.device, compute_type=args.compute,
            local_files_only=True,
        )
        results = run_arms(
            model, waveform, arms, language=args.language, beam=args.beam,
            reference=args.reference, entity=args.entity,
            vad_filter=not args.disable_vad,
        )
        print("[Benchmark] Audio sama, model dan parameter decode sama untuk setiap arm.")
        print(f"[Benchmark] VAD: {'nonaktif (diagnostik)' if args.disable_vad else 'aktif (seperti voice)'}")
        for arm, result in zip(arms, results):
            print(f"\n[{result.label}] prompt: {arm.prompt}")
            print(f"  Teks STT: {result.text or '(tidak terdeteksi)'}")
            print(f"  Waktu decode: {result.elapsed_seconds:.2f}s")
            if result.avg_logprob is not None:
                print(f"  Avg logprob (bukan confidence terkalibrasi): {result.avg_logprob:.2f}")
            if result.wer is not None:
                print(f"  WER leksikal (0 lebih baik; bukan ukuran fakta): {result.wer:.2f}")
            if result.entity_present is not None:
                print(f"  Entitas cocok persis: {'ya' if result.entity_present else 'tidak'}")
        if not any(result.text.strip() for result in results):
            print("\n[Benchmark] TIDAK VALID untuk membandingkan akurasi: "
                  "semua transkripsi kosong. RMS hanya menunjukkan energi, "
                  "bukan bahwa suara manusia terdeteksi. Periksa input mic, "
                  "ucapkan kalimat ketika rekaman dimulai, atau ulangi "
                  "dengan --disable-vad untuk diagnosis VAD (waspadai "
                  "halusinasi pada suara non-ucapan).")
            return 3
        print("\n[Benchmark] Hanya hasil di terminal. Tidak menyimpan audio, transkrip, atau istilah.")
        print("[Benchmark] Urutan arm tetap; waktu pertama bisa dipengaruhi warmup. "
              "Satu sampel belum cukup untuk menyatakan peningkatan.")
        return 0
    except Exception as exc:
        # Avoid leaking sensitive path, microphone device metadata or model
        # internals in an exception that might be copied into a shared log.
        if isinstance(exc, ValueError):
            print(f"[Benchmark] Input tidak valid: {exc}", file=sys.stderr)
        else:
            print("[Benchmark] Model lokal/audio tidak tersedia atau gagal berjalan. "
                  "Periksa model sudah di-cache, perangkat mikrofon, dan dependensi.",
                  file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
