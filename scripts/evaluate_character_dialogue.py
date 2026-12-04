"""Review Satou/Capri memory or style with optional live local Ollama."""
from __future__ import annotations

import argparse
from collections import Counter

from satou.evaluation.character_dialogue import TURNS, ReviewOllama, evaluate_character_dialogue
from satou.evaluation.character_style import STYLE_TURNS, one_sentence_status
from satou.evaluation.natural_dialogue import validate_loopback_url
from satou.providers.ollama import ProviderError
from satou.settings import Settings
from scripts.evaluate_natural_dialogue import terminal_safe


def main(argv=None, *, emit=print) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-local", action="store_true", help="Run synthetic turns on installed local Ollama.")
    parser.add_argument("--style-review", action="store_true", help="Compare style on paired one-sentence prompts.")
    parser.add_argument("--model", default=Settings().chat_model, help="Installed local model tag.")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434", type=validate_loopback_url)
    args = parser.parse_args(argv)
    label, turns = ("H24", STYLE_TURNS) if args.style_review else ("H23", TURNS)
    emit(f"[{label}] Skenario sintetis, persona bawaan, database sementara.")
    if not args.live_local:
        for turn in turns:
            emit(f"  {turn.case} ({turn.character}): {turn.message}")
        emit(f"[{label}] Mode pratinjau. Tambahkan --live-local untuk menjalankan model.")
        return 0

    try:
        provider = ReviewOllama(args.ollama_url)
        model = provider.installed_model(args.model)
        emit(f"[{label}] Model lokal {model}")
        rows = evaluate_character_dialogue(
            provider=provider, model=model, turns=turns,
            independent_sessions=args.style_review,
            on_turn=lambda turn: emit(f"[{label}] Menjalankan {turn.case} ({turn.character}) ..."),
        )
    except (ValueError, ProviderError) as exc:
        emit(f"[{label}] Evaluasi belum selesai. {exc}")
        return 1

    format_counts = {"satou": Counter(), "capri": Counter()}
    for row in rows:
        turn = row["turn"]
        status = "ok" if row["check_passed"] else "perlu ditinjau"
        format_info = ""
        if args.style_review:
            result = one_sentence_status(row["response"]) if row["check_passed"] else "tinjau_manual"
            format_counts[turn.character][result] += 1
            format_info = f", format={result}"
        emit(f"[{label}] {turn.case} ({turn.character}): {status}, "
             f"backend={row['backend']}, {row['latency_ms']:.0f} ms{format_info}")
        emit(f"  Kamu: {turn.message}")
        emit(f"  Balasan: {terminal_safe(row['response'])}")
    if args.style_review:
        for character, counts in format_counts.items():
            emit(f"[H24] Format {character}: satu_kalimat={counts['satu_kalimat']}/{sum(counts.values())}, "
                 f"lebih_dari_satu={counts['lebih_dari_satu']}, tinjau_manual={counts['tinjau_manual']}")
        emit("[H24] Bandingkan balasan berpasangan untuk gaya dan relevansi. "
             "Temuan format dilaporkan terpisah dari status eksekusi.")
    else:
        emit("[H23] Bandingkan satou-style dan capri-style untuk gaya dan relevansi.")
    emit(f"[{label}] Waktu di atas adalah durasi reply, tanpa STT/TTS.")
    return 0 if all(row["check_passed"] for row in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
