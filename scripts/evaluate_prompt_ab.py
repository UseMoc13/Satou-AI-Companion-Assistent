"""S13-D2D3H2-H4: manually opt-in, isolated Gemma prompt architecture evaluation.

Usage:
  python -m scripts.evaluate_prompt_ab
  python -m scripts.evaluate_prompt_ab --live-local --script activity-repeat
  python -m scripts.evaluate_prompt_ab --live-local --script project-correction --character both
No user database, desktop action, voice capture, or cloud request is used.
"""
from __future__ import annotations

import argparse
from statistics import median
import sys

from satou.settings import Settings
from satou.evaluation.natural_dialogue import validate_loopback_url
from satou.evaluation.prompt_ab import (
    CHARACTERS, SCRIPTS, VARIANTS, run_variant, script_ids,
)


def make_parser():
    parser = argparse.ArgumentParser(
        description="Synthetic local-only multi-turn prompt A/B; no production changes."
    )
    parser.add_argument("--live-local", action="store_true",
                        help="Allow explicit local Ollama generation using fictional turns.")
    parser.add_argument("--script", action="append", choices=script_ids(),
                        help="Select one or more synthetic scripts.")
    parser.add_argument("--variant", action="append", choices=VARIANTS,
                        help="Select prompt variants (repeatable); default keeps H2 A/B.")
    parser.add_argument("--character", choices=(*CHARACTERS, "both"),
                        default="satou", help="Character style for isolated runs.")
    parser.add_argument("--model", default=Settings().chat_model,
                        help="Installed Ollama model name; never auto-downloads.")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    parser.add_argument("--repeat", type=int, choices=range(1, 4), default=1,
                        metavar="{1,2,3}")
    parser.add_argument("--metrics-only", action="store_true",
                        help="Suppress model-generated replies on terminal.")
    return parser


def _safe(text):
    return "".join(c if c.isprintable() else " " for c in text)[:600]


def main(argv=None, *, emit=print, runner=run_variant):
    args = make_parser().parse_args(argv)
    try:
        endpoint = validate_loopback_url(args.ollama_url)
    except ValueError:
        emit("[H2] Endpoint ditolak: hanya Ollama loopback HTTP lokal.")
        return 2
    selected = [s for s in SCRIPTS
                if not args.script or s.code in set(args.script)]
    characters = CHARACTERS if args.character == "both" else (args.character,)
    variants = tuple(dict.fromkeys(args.variant)) if args.variant else (
        "current", "single-policy",
    )
    total = sum(len(s.turns) for s in selected) * len(variants) * len(characters) * args.repeat
    emit(f"[H2] Model: {args.model}; scripts={len(selected)}; "
         f"characters={','.join(characters)}; total model calls={total}.")
    emit("[H2/H3] Varian prompt: " + ", ".join(variants) + ".")
    emit("[H2] Data hanya dialog sintetis. Tiap varian memiliki sandbox "
         "dan konteks independen; tidak mengubah produksi.")
    if not args.live_local:
        for script in selected:
            emit(f"  {script.code}: {len(script.turns)} turns")
        emit("[H2] PLAN ONLY. Tambahkan --live-local untuk memanggil Ollama lokal.")
        return 0

    all_rows = []
    for trial in range(1, args.repeat + 1):
        for character_index, character in enumerate(characters):
            for script_index, script in enumerate(selected):
                # Counterbalance order across trials, characters, and scripts.
                # One trial cannot fully control warm/cold model effects.
                shift = (trial + character_index + script_index - 1) % len(variants)
                variant_order = variants[shift:] + variants[:shift]
                for variant in variant_order:
                    try:
                        result = runner(
                            script, variant=variant, character_id=character,
                            url=endpoint, model=args.model,
                        )
                    except Exception as exc:
                        emit(f"[H2] ERROR {character}/{script.code}/{variant}: "
                             f"{type(exc).__name__}. Check local Ollama.")
                        return 1
                    rows = result["rows"]
                    all_rows.extend(rows)
                    lat = [row["latency_ms"] for row in rows]
                    activity = [row for row in rows if row["activity_policy"]]
                    nquestion = sum(row["unprompted_question"] for row in activity)
                    noffer = sum(row["unprompted_offer"] for row in activity)
                    similar = sum(score >= 0.85
                                  for score in result["adjacent_similarities"])
                    short = sum(row.get("very_short", False) for row in rows)
                    all_questions = sum(row.get("question_marks", 0) for row in rows)
                    all_offers = sum(row.get("generic_help_offer", False) for row in rows)
                    corrections = [row for row in rows if row.get("review_act") == "correction"]
                    listening = [row for row in rows if row.get("review_act") == "listening"]
                    correction_q = sum(row.get("correction_question", False) for row in corrections)
                    listening_q = sum(row.get("listening_question", False) for row in listening)
                    emit(f"[H2] trial={trial}, character={character}, "
                         f"script={script.code}, variant={variant}")
                    emit(f"  latency_median={median(lat):.0f}ms; "
                         f"system_prompt_chars={rows[0]['system_chars']}; "
                         f"activity_questions={nquestion}/{len(activity)}; "
                         f"activity_offers={noffer}/{len(activity)}; "
                         f"adjacent_high_similarity={similar}/{len(result['adjacent_similarities'])}; "
                         f"very_short={short}/{len(rows)}; "
                         f"all_question_marks={all_questions}; all_generic_help_offers={all_offers}; "
                         f"correction_questions={correction_q}/{len(corrections)}; "
                         f"listening_questions={listening_q}/{len(listening)}")
                    if not args.metrics_only:
                        for i, row in enumerate(rows, 1):
                            if row.get("turn_act"):
                                emit(f"  {i} intent={row['turn_act']} User: {_safe(row['user'])}")
                            else:
                                emit(f"  {i} User: {_safe(row['user'])}")
                            emit(f"    AI: {_safe(row['reply'])}")
    emit(f"[H2/H3] Complete: {len(all_rows)} synthetic responses. "
         "Compare each variant manually for relevance, grounding, variation "
         "and character identity.")
    emit("[H2/H3] Notes: no fixed sampling seed; 0 heuristic flags does not imply "
         "natural dialogue. All-turn question/offer counts are REVIEW ONLY "
         "(explicit help is allowed); times include routing/inference, not STT/TTS.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
