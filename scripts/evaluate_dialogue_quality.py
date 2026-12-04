"""S13-D2D3H5: offline calibration and human-review planning.

No Ollama, microphone, TTS, cloud, personal memory or file writes.
For actual synthetic response generation, separately run the existing
explicit --live-local scripts.evaluate_prompt_ab command.
"""
from __future__ import annotations

import argparse
import json
from satou.evaluation.dialogue_quality_calibration import (
    CASES, LABELS, RATING_GUIDE, RUBRIC, audit_intents,
)
from satou.evaluation.prompt_ab import SCRIPTS, script_ids
from satou.evaluation.turn_intent_frame import turn_act


def make_parser():
    p = argparse.ArgumentParser(
        description="Read-only provisional intent calibration + manual dialogue review rubric."
    )
    p.add_argument("--category", choices=("activity", "correction", "listening",
                                           "help", "other"), default=None)
    p.add_argument("--show-all", action="store_true",
                   help="Show every synthetic reference/predicted pair, not just mismatches.")
    p.add_argument("--rubric", action="store_true",
                   help="Show the human-quality rubric; no automatic quality score.")
    p.add_argument("--review-script", choices=script_ids(), default=None,
                   help="Print a review worksheet for one existing fictional dialogue.")
    p.add_argument("--json", action="store_true",
                   help="Emit one structured JSON report to stdout only.")
    return p


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    cases = (tuple(case for case in CASES if case.category == args.category)
             if args.category else CASES)
    result = audit_intents(cases)
    if args.review_script:
        script = next(x for x in SCRIPTS if x.code == args.review_script)
        worksheet = {
            "script": script.code,
            "purpose": ("Human review ONLY: compare actual synthetic model responses "
                        "from the separate prompt-ab evaluator; no answers generated here."),
            "turns": [
                {"turn": i, "user": message, "h4_predicted_act": turn_act(message)}
                for i, message in enumerate(script.turns, 1)
            ],
            "rating_guide": RATING_GUIDE,
            "dimensions": [{"key": key, "question": desc}
                           for key, desc in RUBRIC],
        }
        result["worksheet"] = worksheet
    if args.rubric:
        result["rubric"] = {
            "rating_guide": RATING_GUIDE,
            "dimensions": [{"key": key, "question": desc}
                           for key, desc in RUBRIC],
        }
    if args.json:
        emit(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    emit(f"[H5] OFFLINE ONLY | {result['correct']}/{result['total']} "
         "provisional label matches.")
    if result["agreement"] is not None:
        emit(f"[H5] Agreement={result['agreement']*100:.1f}%; "
             f"macro recall={result['macro_recall']*100:.1f}%. "
             "These are NOT real-world accuracy estimates.")
    emit("[H5] Expected -> predicted confusion (fixed column order): "
         + ", ".join(LABELS))
    for label in LABELS:
        row = result["confusion"][label]
        emit("  " + label + ": " + ", ".join(str(row[x]) for x in LABELS))
    for label in LABELS:
        item = result["per_label"][label]
        recall = ("NA" if item["recall"] is None
                  else f"{item['recall']*100:.0f}%")
        precision = ("NA" if item["precision"] is None
                     else f"{item['precision']*100:.0f}%")
        emit(f"  {label}: support={item['support']}, "
             f"recall={recall}, precision={precision}")
    display = result["cases"] if args.show_all else result["mismatches"]
    emit(f"[H5] {'All cases' if args.show_all else 'Mismatches'} ({len(display)}):")
    for item in display:
        emit(f"  {item['id']} expected={item['expected']} "
             f"predicted={item['predicted']} | {item['message']}")
    if args.review_script:
        sheet = result["worksheet"]
        emit(f"[H5] Human review worksheet: {sheet['script']} "
             "(copy scores manually from the separate synthetic A/B log)")
        for row in sheet["turns"]:
            emit(f"  turn={row['turn']} predicted_intent={row['h4_predicted_act']}"
                 f" | {row['user']}")
        emit(f"  {RATING_GUIDE}")
        for key, question in RUBRIC:
            emit(f"  {key} = [0/1/2/NA] | {question}")
        emit("  Mark unsupported claims and over/under-response in free text; "
             "scores must be justified by the actual model response.")
    elif args.rubric:
        emit(f"[H5] Human-only rubric: {RATING_GUIDE}")
        for key, question in RUBRIC:
            emit(f"  {key}: {question}")
    emit("[H5] No model calls, no files written, no prompt or production changes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
