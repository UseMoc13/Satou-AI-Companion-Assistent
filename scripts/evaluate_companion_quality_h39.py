"""H39 paired review: legacy vs opt-in personality-first local runtime."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from satou.evaluation.character_dialogue import (
    ReviewOllama, TURNS, evaluate_character_dialogue,
)
from satou.evaluation.companion_quality_h39 import (
    CASES, CHAT_SEQUENCE, CHAT_SEQUENCE_LATEST, CHAT_SEQUENCE_OWNER, CHAT_SEQUENCE_GAME_FOLLOWUP, PAIRED_TURNS, review_rows,
)
from satou.evaluation.evidence_boundaries_h39 import review_evidence_boundaries
from satou.evaluation.dialogue_state_h39 import (
    GameChoiceState, observe_game_choice, review_game_followup,
    review_game_choice_question_count,
)
from satou.core.personality_runtime import is_social_turn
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
    scenarios = parser.add_mutually_exclusive_group()
    scenarios.add_argument("--recall", action="store_true",
                           help="Inspect existing H23 multi-turn memory/isolation.")
    scenarios.add_argument("--conversation", action="store_true",
                           help="Replay four connected Capri turns from the first owner trial.")
    scenarios.add_argument("--conversation-latest", action="store_true",
                           help="Replay the second owner trial with sedang bosan / sesuatu tentang game.")
    scenarios.add_argument("--conversation-owner", action="store_true",
                           help="Replay exact third owner boredom/idea follow-up in a fresh isolated session.")
    scenarios.add_argument("--dialogue-followup", action="store_true",
                           help="Run a connected game suggestion and immediate reason follow-up.")
    parser.add_argument("--runtime", choices=("legacy", "experiment"),
                        default="legacy",
                        help="Explicitly choose the prompt/sampling runtime.")
    parser.add_argument("--compare-runtime", action="store_true",
                        help="Run BOTH legacy and experiment on the same synthetic inputs.")
    parser.add_argument("--report-json", type=Path,
                        help="Explicitly save synthetic prompts and model responses.")
    args = parser.parse_args(argv)

    turns = (CHAT_SEQUENCE_GAME_FOLLOWUP if args.dialogue_followup
             else CHAT_SEQUENCE_OWNER if args.conversation_owner
             else CHAT_SEQUENCE_LATEST if args.conversation_latest
             else CHAT_SEQUENCE if args.conversation
             else TURNS if args.recall
             else PAIRED_TURNS[:args.pairs * 2])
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
                independent_sessions=not (
                    args.recall or args.conversation or args.conversation_latest or args.conversation_owner or args.dialogue_followup
                ),
                runtime_mode=mode,
            )
            report = review_rows(rows)
            samples = []
            last_game_choice = GameChoiceState()
            by_key = {(item["case"], item["character"]): item
                      for item in report["turns"]}
            for row in rows:
                turn = row["turn"]
                review = by_key[(turn.case, turn.character)]
                selected = ("personality-first" if mode == "experiment"
                            and row["backend"] == "chat"
                            and is_social_turn(turn.message) else "legacy")
                grounding_flags = review_evidence_boundaries(row["response"])
                dialogue_flags = ()
                dialogue_kind = ""
                if turn.case == "game_choice":
                    last_game_choice = observe_game_choice(row["response"])
                    dialogue_kind = last_game_choice.kind
                    dialogue_flags = review_game_choice_question_count(row["response"])
                elif turn.case == "game_reason":
                    dialogue_kind = last_game_choice.kind
                    dialogue_flags = review_game_followup(
                        last_game_choice, row["response"]
                    )
                emit(f"[H39] {mode} {turn.case}/{turn.character}: "
                     f"route={selected}, backend={row['backend']}, "
                     f"latency={row['latency_ms']:.0f}ms, "
                     f"words={review['words']}, questions={review['questions']}, "
                     f"flags={','.join(review['flags']) or '-'}, "
                     f"evidence_review={','.join(grounding_flags) or '-'}, "
                     f"dialogue_review={','.join(dialogue_flags) or '-'}, "
                     f"choice_state={dialogue_kind or '-'}")
                emit("  Balasan: " + row["response"].replace("\r", " ").replace("\n", " ")[:600])
                samples.append({
                    "case": turn.case, "character": turn.character,
                    "prompt": turn.message, "response": row["response"],
                    "latency_ms": round(row["latency_ms"], 2),
                    "backend": row["backend"], "routing_ok": row["check_passed"],
                    "evidence_review_flags": list(grounding_flags),
                    "dialogue_review_flags": list(dialogue_flags),
                    "dialogue_choice_state": dialogue_kind,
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
            if not before["turns"]:
                continue
            after = runs["experiment"]["overview"][character]
            emit(f"[H39] Bandingkan {character}: pertanyaan "
                 f"{before['questions']} -> {after['questions']}; "
                 f"median kata {before['median_words']} -> {after['median_words']}; "
                 f"median ms {before['median_reply_ms']} -> {after['median_reply_ms']}.")
    emit("[H39] Dialogue review hanya memeriksa referensi judul game "
         "yang dikenal dan jumlah pertanyaan; bukan skor kebenaran umum.")
    emit("[H39] Evidence review adalah sinyal heuristik tanpa receipt runtime; "
         "tidak membuktikan fakta salah atau benar.")
    emit("[H39] Hasil satu kali tidak membuktikan keunggulan. "
         "Ulangi dan nilai humor, empati, akurasi, serta perbedaan karakter manual.")

    if args.report_json is not None:
        data = {"model": model,
                "scenario": ("dialogue-followup" if args.dialogue_followup
                             else "conversation-owner" if args.conversation_owner
                             else "conversation-latest" if args.conversation_latest
                             else "conversation" if args.conversation
                             else "recall" if args.recall else "paired"),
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
