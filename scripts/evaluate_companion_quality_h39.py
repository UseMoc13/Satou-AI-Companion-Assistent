"""H39-A/B Satou-vs-Capri review (preview offline; Ollama local opt-in)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from satou.evaluation.character_dialogue import (
    ReviewOllama, TURNS, evaluate_character_dialogue,
)
from satou.evaluation.companion_quality_h39 import CASES, PAIRED_TURNS, review_rows
from satou.evaluation.natural_dialogue import validate_loopback_url
from satou.providers.ollama import ProviderError
from satou.settings import Settings


def main(argv=None, *, emit=print):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-local", action="store_true",
                        help="Run against installed local Ollama only; otherwise print the plan.")
    parser.add_argument("--model", default=Settings().chat_model)
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434",
                        type=validate_loopback_url)
    parser.add_argument("--pairs", type=int, choices=range(1, len(CASES) + 1), default=5,
                        metavar="1-9", help="Paired synthetic prompts (default: 5).")
    parser.add_argument("--recall", action="store_true",
                        help="Also inspect established H23 multi-turn correction and character isolation.")
    parser.add_argument("--report-json", type=Path,
                        help="Save generated synthetic prompts/responses explicitly for comparison.")
    args = parser.parse_args(argv)
    turns = TURNS if args.recall else PAIRED_TURNS[:args.pairs * 2]
    emit("[H39] Evaluasi sintetis, memori pengguna asli tidak dibaca.")
    for turn in turns:
        emit(f"  {turn.case} ({turn.character}): {turn.message}")
    if not args.live_local:
        if args.report_json is not None:
            emit("[H39] --report-json hanya tersedia saat --live-local.")
            return 2
        emit("[H39] Mode preview, tidak ada request HTTP/model. "
             "Pakai --live-local untuk membandingkan respons nyata Ollama.")
        return 0
    try:
        provider = ReviewOllama(args.ollama_url)
        model = provider.installed_model(args.model)
        rows = evaluate_character_dialogue(
            provider=provider, model=model, turns=turns,
            independent_sessions=not args.recall,
        )
    except (ProviderError, ValueError) as exc:
        emit(f"[H39] Model lokal tidak dapat dievaluasi: {exc}")
        return 1
    report = review_rows(rows)
    for row, metrics in zip(rows, [
        next(item for item in report["turns"]
             if item["case"] == row["turn"].case
             and item["character"] == row["turn"].character)
        for row in rows
    ]):
        turn = row["turn"]
        emit(f"[H39] {turn.case} / {turn.character}: backend={row['backend']}, "
             f"latency={row['latency_ms']:.0f}ms, words={metrics['words']}, "
             f"questions={metrics['questions']}, flags={','.join(metrics['flags']) or '-'}")
        emit("  Balasan: " + row["response"].replace("\r", " ").replace("\n", " ")[:600])
    for character, metrics in report["overview"].items():
        emit(f"[H39] {character}: {metrics}")
    emit("[H39] Semua flag adalah pemeriksaan awal. Bandingkan konteks, "
         "empati, keunikan gaya, dan kualitas jawaban secara manual.")
    if args.report_json is not None:
        report["model"] = model
        report["scenario"] = "recall" if args.recall else "paired"
        report["samples"] = [
            {"case": row["turn"].case, "character": row["turn"].character,
             "prompt": row["turn"].message, "response": row["response"]}
            for row in rows
        ]
        try:
            args.report_json.write_text(
                json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except OSError as exc:
            emit(f"[H39] Laporan tidak tersimpan: {exc}")
            return 1
        emit(f"[H39] Laporan sintetis disimpan ke {args.report_json}")
    return 0 if all(row["check_passed"] for row in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
