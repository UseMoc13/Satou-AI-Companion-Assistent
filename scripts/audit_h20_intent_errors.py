"""H20: enumerate ALL S10/H10 candidate errors from a FROZEN JSONL holdout.

No raw utterance text in terminal/JSON output. This is an audit,
not a routing patch, security proof, or new classifier benchmark.
Use --input on the copied SYNTHETIC dataset; never overwrite genuine H18.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from satou.evaluation.intent_failure_audit_h20 import audit_frozen_holdout


def make_parser():
    p = argparse.ArgumentParser(description="Offline H20 ID-only intent-error diagnostic.")
    p.add_argument("--input", type=Path,
                   default=Path("data/h20_synthetic_fixture/holdout.jsonl"),
                   help="Previously frozen H18-format JSONL; no live model/tools.")
    p.add_argument("--json", action="store_true",
                   help="Detailed structured errors by ID; never transcript text.")
    p.add_argument("--all", action="store_true",
                   help="Show all mistake IDs, otherwise display first 12.")
    return p


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    try:
        report = audit_frozen_holdout(args.input)
    except (OSError, ValueError, TypeError) as exc:
        emit(f"[H20] STOP: {type(exc).__name__}: {str(exc)[:180]}")
        return 2
    if args.json:
        emit(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    emit(f"[H20] OFFLINE: rows={report['count']}, "
         f"kind={report['dataset_origin']}, "
         f"fingerprint={report['fingerprint']}")
    for name, key in (("Production S10", "production"), ("H10 shadow", "h10_shadow")):
        row = report[key]
        emit(f"[H20] {name}: correct={row['correct_actions']}; "
             f"missed={row['missed_actions']}; wrong_route={row['wrong_actions']}; "
             f"unwanted={row['unwanted_candidates']}.")
        emit("[H20]   By label (missed/unwanted):")
        for label, parts in report["by_label"][key].items():
            if parts["missed_actions"] or parts["unwanted_candidates"] or parts["wrong_actions"]:
                emit(f"  {label}: missed={parts['missed_actions']}, "
                     f"unwanted={parts['unwanted_candidates']}, "
                     f"wrong={parts['wrong_actions']}")
    emit(f"[H20] S10 versus H10: "
         f"{len(report['gate_disagreements'])} candidate differences.")
    for entry in report["gate_disagreements"]:
        emit(f"  {entry['id']}: expected={entry['label']}, "
             f"S10={entry['production_route']}, H10={entry['shadow_route']}, "
             f"H10 status={entry['shadow_status']}")
    for key, title in (("production_errors", "S10 mistakes"),
                       ("shadow_errors", "H10 mistakes")):
        cases = report[key]
        emit(f"[H20] {title}: {len(cases)} recorded IDs")
        for item in cases if args.all else cases[:12]:
            emit(f"  {item['id']}: {item['category']} "
                 f"({item['label']}, {item['locale']}, "
                 f"predicted={item['predicted']})")
        if len(cases) > 12 and not args.all:
            emit(f"  ... {len(cases)-12} more; use --all or --json")
    emit("[H20] No raw text, real user consent, LLM/STT or PC tool execution.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
