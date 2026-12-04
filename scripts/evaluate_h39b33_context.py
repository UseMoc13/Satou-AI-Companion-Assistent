"""H39-B3.3: local-only synthetic context isolation with voice-stream parity.

No user memory, real character profile, cloud, mic, avatar or TTS is accessed.
This is a diagnostic, not a quality score or a production-context change.
"""
from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from satou.evaluation.character_dialogue import ReviewOllama
from satou.evaluation.companion_quality_h39 import CHAT_SEQUENCE_OWNER, review_row
from satou.evaluation.natural_dialogue import create_synthetic_assistant, validate_loopback_url
from satou.providers.ollama import ProviderError


def seed_history(mode: str) -> list[dict[str, str]]:
    """Only hard-coded synthetic utterances; never read user's persisted data."""
    if mode not in {"fresh", "recent", "stale"}:
        raise ValueError("Unsupported diagnostic context mode")
    if mode == "fresh":
        return []
    if mode == "recent":
        pairs = [
            ("Lagi kepingin ngobrol santai.", "Boleh, kita ngobrol santai."),
            ("Tadi aku sedang melihat-lihat game.", "Ada game yang menarik perhatianmu?"),
        ]
    else:
        pairs = [
            ("Halo", "Halo! Apa yang membuatmu tersenyum hari ini?"),
            ("Kamu sedang apa?", "Aku lagi memproses percakapan tentang game."),
            ("Aku lagi bosan", "Wah, bosan itu memang nggak enak."),
            ("Apa sesuatu yang menarik?", "Ini pilihannya: resep baru, film, atau belajar bahasa."),
            ("Halo lagi", "Halo! Ada yang bisa aku bantu?"),
            ("Aku bosan lagi", "Wah, mau cari kegiatan seru?"),
        ]
    history = []
    for user, answer in pairs:
        history.extend((
            {"role": "user", "content": user},
            {"role": "assistant", "content": answer},
        ))
    return history


def run_mode(*, provider, model: str, mode: str, emit=print) -> dict:
    """Run four connected turns via the same assistant voice streaming API.

    Compare concatenated stream chunks to the assistant's committed answer.
    This tests Python stream -> committed text, NOT GUI/TTS audio parity.
    """
    with TemporaryDirectory(prefix="satou-h39b33-") as directory:
        assistant = create_synthetic_assistant(
            Path(directory), url=provider.base_url, model=model, character_id="capri",
        )
        assistant.settings = replace(
            assistant.settings, personality_runtime_mode="experiment",
        )
        assistant.local = provider
        assistant.history = seed_history(mode)
        results = []
        for turn in CHAT_SEQUENCE_OWNER:
            before = len(assistant.history)
            started = perf_counter()
            streamed = "".join(assistant.reply_stream(turn.message))
            latency_ms = (perf_counter() - started) * 1000
            # In a completed normal local chat, exactly one new user/assistant
            # pair is committed. Detect missing or modified streamed output.
            appended = assistant.history[before:]
            saved = (
                appended[-1].get("content", "")
                if len(appended) == 2
                and appended[0].get("role") == "user"
                and appended[1].get("role") == "assistant"
                else None
            )
            parity = saved is not None and saved == streamed
            flags = review_row(turn, streamed)["flags"]
            results.append({
                "case": turn.case,
                "latency_ms": round(latency_ms, 2),
                "words": review_row(turn, streamed)["words"],
                "questions": streamed.count("?"),
                "flags": flags,
                "parity": parity,
                "answer": streamed,
            })
            emit(f"[H39-B3.3] {mode}/{turn.case}: "
                 f"latency={latency_ms:.0f}ms, words={results[-1]['words']}, "
                 f"questions={results[-1]['questions']}, "
                 f"stream_equals_saved={parity}, flags={','.join(flags) or '-'}")
            emit("  Balasan: " + streamed.replace("\r", " ").replace("\n", " ")[:600])
        return {
            "mode": mode,
            "turns": len(results),
            "parity_ok": all(item["parity"] for item in results),
            "median_latency_ms": round(median(item["latency_ms"] for item in results), 2),
            "responses": results,
        }


def main(argv=None, *, emit=print) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-local", action="store_true",
                        help="Explicit opt-in to use installed loopback Ollama.")
    parser.add_argument("--model", default="gemma3:4b")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434",
                        type=validate_loopback_url)
    args = parser.parse_args(argv)
    emit("[H39-B3.3] Diagnostik sintetis; tanpa data memori pribadi, avatar atau TTS.")
    emit("[H39-B3.3] Modes: fresh (0), recent (2), stale (6) synthetic past turns.")
    if not args.live_local:
        emit("[H39-B3.3] Preview offline. Use --live-local for Ollama.")
        return 0
    try:
        provider = ReviewOllama(args.ollama_url)
        model = provider.installed_model(args.model)
        results = [
            run_mode(provider=provider, model=model, mode=mode, emit=emit)
            for mode in ("fresh", "recent", "stale")
        ]
    except (ValueError, ProviderError, OSError) as exc:
        emit(f"[H39-B3.3] Pengujian tidak selesai: {exc}")
        return 1
    for result in results:
        emit(f"[H39-B3.3] Summary {result['mode']}: "
             f"stream_equals_saved={result['parity_ok']}, "
             f"median_latency_ms={result['median_latency_ms']}, "
             f"total_questions={sum(row['questions'] for row in result['responses'])}")
    emit("[H39-B3.3] Penilaian kualitas harus manual dan diulang. "
         "Perbandingan ini tidak mencakup history nyata atau GUI/TTS.")
    return 0 if all(r["parity_ok"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
