"""H39 paired review: legacy vs opt-in personality-first local runtime."""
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
                        help="Run only against installed loopback Ollama; otherwise preview.")
    parser.add_argument("--model", default=Settings().chat_model)
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434",
                        type=validate_loopback_url)
    parser.add_argument("--pairs", type=int, choices=range(1, len(CASES) + 1),
                        default=5, metavar="1-9")
    parser.add_argument("--recall", action="store_true",
                        help="Inspect existing H23 multi-turn memory/isolation.")
    parser.add_argument("--runtime", choices=("legacy", "experiment"),
                        default="legacy",
                        help="Explicitly choose the prompt/sampling runtime.")
    parser.add_argument("--compare-runtime", action="store_true",
                        help="Run BOTH legacy and experiment on the same synthetic inputs.")
    parser.add_argument("--report-json", type=Path,
                        help="Explicitly save synthetic prompts and model responses.")
    args = parser.parse_args(argv)

    turns = TURNS if args.recall else PAIRED_TURNS[:args.pairs * 2]
    modes = ("legacy", "experiment") if args.compare_runtime else (args.runtime,)
    emit("[H39] Data sintetis saja; tanpa memori nyata, layar, cloud atau tool writes.")
    emit(f"[H39] Runtime: {', '.join(modes)}")
    for turn in turns:
        emit(f"  {turn.case} ({turn.character}): {turn.message}")

    if not args.live_local:
        if args.report_json is not None:
            emit("[H39] --report-json hanya tersedia dengan --live-local.")
            return 2
        emit("[H39] Mode preview offline; --live-local menjalankan Ollama lokal.")
        return 0

    try:
        provider = ReviewOllama(args.ollama_url)
        model = provider.installed_model(args.model)
        runs = {}
        for mode in modes:
            emit(f"[H39] Menjalankan runtime={mode}")
            rows = evaluate_character_dialogue(
                provider=provider, model=model, turns=turns,
                independent_sessions=not args.recall, runtime_mode=mode,
            )
            report = review_rows(rows)
            samples = []
            by_key = {(item["case"], item["character"]): item
                      for item in report["turns"]}
            for row in rows:
                turn = row["turn"]
                review = by_key[(turn.case, turn.character)]
                emit(f"[H39] {mode} {turn.case}/{turn.character}: "
                     f"backend={row['backend']}, latency={row['latency_ms']:.0f}ms, "
                     f"words={review['words']}, questions={review['questions']}, "
                     f"flags={','.join(review['flags']) or '-'}")
                emit("  Balasan: " + row["response"].replace("\r", " ").replace("\n", " ")[:600])
                samples.append({
                    "case": turn.case, "character": turn.character,
                    "prompt": turn.message, "response": row["response"],
                    "latency_ms": round(row["latency_ms"], 2),
                    "backend": row["backend"], "routing_ok": row["check_passed"],
                })
            for character, metrics in report["overview"].items():
                emit(f"[H39] {mode}/{character}: {metrics}")
            runs[mode] = {"overview": report["overview"],
                          "turns": report["turns"], "samples": samples,
                          "routing_ok": all(row["check_passed"] for row in rows)}
    except (ProviderError, ValueError) as exc:
        emit(f"[H39] Model lokal tidak dapat dievaluasi: {exc}")
        return 1

    if args.compare_runtime:
        for character in ("capri", "satou"):
            before = runs["legacy"]["overview"][character]
            after = runs["experiment"]["overview"][character]
            emit(f"[H39] Bandingkan {character}: pertanyaan "
                 f"{before['questions']} -> {after['questions']}; "
                 f"median kata {before['median_words']} -> {after['median_words']}; "
                 f"median ms {before['median_reply_ms']} -> {after['median_reply_ms']}.")
    emit("[H39] Hasil satu kali tidak membuktikan keunggulan. "
         "Ulangi dan nilai humor, empati, akurasi, serta perbedaan karakter manual.")

    if args.report_json is not None:
        data = {"model": model,
                "scenario": "recall" if args.recall else "paired",
                "runs": runs}
        try:
            args.report_json.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError as exc:
            emit(f"[H39] Laporan tidak tersimpan: {exc}")
            return 1
        emit(f"[H39] Laporan sintetis disimpan ke {args.report_json}")
    return 0 if all(run["routing_ok"] for run in runs.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
