"""H23 — review a fixed Satou/Capri dialogue with optional live local Ollama."""
from __future__ import annotations

import argparse

from satou.evaluation.character_dialogue import TURNS, ReviewOllama, evaluate_character_dialogue
from satou.evaluation.natural_dialogue import validate_loopback_url
from satou.providers.ollama import ProviderError
from satou.settings import Settings
from scripts.evaluate_natural_dialogue import terminal_safe


def main(argv=None, *, emit=print) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-local", action="store_true", help="Run synthetic turns on installed local Ollama.")
    parser.add_argument("--model", default=Settings().chat_model, help="Installed local model tag.")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434", type=validate_loopback_url)
    args = parser.parse_args(argv)
    emit("[H23] Skenario sintetis, persona bawaan, database sementara.")
    if not args.live_local:
        for turn in TURNS:
            emit(f"  {turn.case} ({turn.character}): {turn.message}")
        emit("[H23] Mode pratinjau. Tambahkan --live-local untuk menjalankan model.")
        return 0

    try:
        provider = ReviewOllama(args.ollama_url)
        model = provider.installed_model(args.model)
        emit(f"[H23] Model lokal {model}")
        rows = evaluate_character_dialogue(
            provider=provider, model=model,
            on_turn=lambda turn: emit(f"[H23] Menjalankan {turn.case} ..."),
        )
    except (ValueError, ProviderError) as exc:
        emit(f"[H23] Evaluasi belum selesai. {exc}")
        return 1

    for row in rows:
        turn = row["turn"]
        status = "ok" if row["check_passed"] else "perlu ditinjau"
        emit(f"[H23] {turn.case} ({turn.character}): {status}, "
             f"backend={row['backend']}, {row['latency_ms']:.0f} ms")
        emit(f"  Kamu: {turn.message}")
        emit(f"  Balasan: {terminal_safe(row['response'])}")
    emit("[H23] Bandingkan satou-style dan capri-style untuk gaya dan relevansi. "
         "Waktu di atas adalah durasi reply, tanpa STT/TTS.")
    return 0 if all(row["check_passed"] for row in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
