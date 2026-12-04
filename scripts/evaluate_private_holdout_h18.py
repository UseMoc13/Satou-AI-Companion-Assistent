"""H18: freeze then score independently collected, private JSONL text.

Run from repository root:
  python -m scripts.evaluate_private_holdout_h18 --freeze
  python -m scripts.evaluate_private_holdout_h18
  python -m scripts.evaluate_private_holdout_h18 --json

Both data/h18/*.jsonl and their freeze manifests are gitignored
by the existing data/* rule. No raw transcript is ever printed.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from satou.evaluation.private_holdout_h18 import (
    evaluate_private_holdout, freeze_private_holdout,
)


def make_parser():
    p = argparse.ArgumentParser(description="Private frozen holdout, NO model/tools.")
    p.add_argument("--input", type=Path,
                   default=Path("data/h18/holdout.jsonl"),
                   help="Local, ignored JSONL manually labeled BEFORE freezing.")
    p.add_argument("--freeze", action="store_true",
                   help="Lock labels and content hash without computing predictions.")
    p.add_argument("--json", action="store_true",
                   help="Machine-readable metrics; never includes transcript text.")
    return p


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    try:
        if args.freeze:
            result = freeze_private_holdout(args.input)
            report = {
                "status": "frozen_without_scoring",
                "rows": result["rows"],
                "fingerprint": result["sha256"][:12],
            }
        else:
            metrics = evaluate_private_holdout(args.input)
            report = {**metrics, "fingerprint": metrics["sha256"][:12]}
            del report["sha256"]
            report["status"] = "evaluated_offline"
    except (OSError, ValueError) as exc:
        # Exception messages from our parser are generic; they NEVER print
        # a raw user utterance, even on bad JSON or overlapping phrases.
        emit(f"[H18] STOP: {type(exc).__name__}: {str(exc)[:180]}")
        return 2
    if args.json:
        emit(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    emit(f"[H18] {report['status']}; rows={report['rows']}; "
         f"fingerprint={report['fingerprint']}.")
    if args.freeze:
        emit("[H18] Labels frozen BEFORE scoring. Next run without --freeze.")
        emit("[H18] The script cannot verify real-world origin or independent annotation.")
        return 0
    for key, name in (("production_gate", "Production S10 static gate"),
                      ("h10_shadow", "H10 tri-state shadow")):
        result = report[key]
        emit(f"  {name}: correct {result['correct_actions']}/"
             f"{result['actionable_total']} actionable; "
             f"unwanted {result['unwanted_candidates']}/"
             f"{result['non_action_total']} non-action; "
             f"wrong category={result['wrong_actions']}.")
        if key == "h10_shadow":
            emit(f"    abstain={result['abstain_count']}; "
                 f"no_route={result['no_route_count']}.")
    emit(f"[H18] Coverage: {report['coverage']['status']}; "
         f"minimum 100 total and >=10 per category.")
    emit(f"[H18] Gate differences: {len(report['disagreements'])} "
         "(IDs only in --json; private utterances are never printed).")
    emit("[H18] Static candidate evaluation only; NO real consent, "
         "LLM quality, or computer execution measured.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
