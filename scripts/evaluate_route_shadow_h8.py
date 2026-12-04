"""H8 local-only dry-run comparing actual S10.3 routes vs an experiment.

No LLM, TTS, camera, memory, file writes, action, or authorization.
"""
from __future__ import annotations

import argparse
import json

from satou.evaluation.route_shadow_h8 import evaluate_shadow


def make_parser():
    p = argparse.ArgumentParser(description="Offline S10.3 local-read direct-request shadow.")
    p.add_argument("--all", action="store_true",
                   help="Show all 37 fictional examples.")
    p.add_argument("--json", action="store_true",
                   help="Print a single JSON report to stdout only.")
    return p


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    data = evaluate_shadow()
    if args.json:
        emit(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    emit(f"[H8] EVALUATION ONLY: {data['total']} fictional messages.")
    emit(f"[H8] Current: {data['current_matches']}/{data['total']}; "
         f"shadow: {data['shadow_matches']}/{data['total']} "
         "(PROVISIONAL labels; not production accuracy).")
    emit("[H8] Category | current matches | shadow matches")
    for kind, v in data["counts"].items():
        emit(f"  {kind}: {v['current_matches']}/{v['total']} "
             f"-> {v['shadow_matches']}/{v['total']}")
    emit(f"[H8] Changed {len(data['changed'])} candidate routes. "
         f"Shadow mismatches: {len(data['shadow_mismatches'])}.")
    for row in data["cases"] if args.all else data["changed"]:
        emit(f"  {row['id']} [{row['kind']}] expected={row['expected']!r} "
             f"current={row['current']!r} shadow={row['shadow']!r}")
        if args.all:
            emit(f"    {row['message']}")
    if not args.all:
        emit("[H8] Use --all for the full synthetic set and unresolved false negatives.")
    emit("[H8] No model requests, PC actions, approval, new routes, or production changes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
