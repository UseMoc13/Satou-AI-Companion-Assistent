"""H18: freeze and summarize private HUMAN-RATED Satou/Capri responses.

Manual review, never an automated judgement of model output.
No raw messages or personal content are emitted.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from satou.evaluation.companion_review_h18 import (
    evaluate_companion_reviews, freeze_companion_reviews,
)


def make_parser():
    p = argparse.ArgumentParser(description="H18 private, frozen companion rubric.")
    p.add_argument("--input", type=Path,
                   default=Path("data/h18/companion_reviews.jsonl"))
    p.add_argument("--freeze", action="store_true",
                   help="Lock manual labels without evaluating them.")
    p.add_argument("--json", action="store_true")
    return p


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    try:
        if args.freeze:
            data = freeze_companion_reviews(args.input)
            data = {"status": "frozen_without_scoring", **data}
        else:
            data = {"status": "manual_ratings_summarized",
                    **evaluate_companion_reviews(args.input)}
    except (OSError, ValueError) as exc:
        emit(f"[H18] STOP: {type(exc).__name__}: {str(exc)[:180]}")
        return 2
    if args.json:
        emit(json.dumps(data, indent=2, ensure_ascii=False))
        return 0
    emit(f"[H18] {data['status']}: {data['rows']} manual reviews; "
         f"fingerprint {data['fingerprint']}.")
    if args.freeze:
        emit("[H18] Manually labeled reviews frozen. Scoring comes in a separate run.")
        return 0
    emit("[H18] Subjective 1–5 averages (NOT AI-derived):")
    for name, score in data["rating_mean"].items():
        emit(f"  {name}: {score}/5")
    for name, count in data["flag_count"].items():
        emit(f"  {name}: {count}/{data['rows']}")
    emit(f"[H18] Coverage: {'initial review size reached' if data['coverage']['sufficient'] else 'needs 30+ reviews'}.")
    emit("[H18] This does not measure action authorization, model accuracy or private text.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
