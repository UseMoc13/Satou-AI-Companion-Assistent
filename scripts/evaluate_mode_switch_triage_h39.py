"""H39-B3.17 — read-only baseline/challenge intent triage comparison."""
from __future__ import annotations

import argparse
from satou.evaluation.mode_switch_triage_h39 import compare_baseline, compare_triage


def main(argv=None, *, emit=print):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", action="store_true",
                        help="Compare on the original 31-case synthetic dataset.")
    parser.add_argument("--details", action="store_true",
                        help="Print all rows, not only mismatches and changes.")
    args = parser.parse_args(argv)
    report = compare_baseline() if args.baseline else compare_triage()
    emit("[H39-B3.17] Shadow only; no LLM, mode changes, tools, or permission grants.")
    emit(f"[H39-B3.17] {'baseline' if args.baseline else 'challenge'}: "
         f"exact_match={report['exact_match']}/{report['total']}; "
         f"false_switch={report['false_switch']}; missed_switch={report['missed_switch']}; "
         f"caught_confirmation={report['caught_confirmation']}; "
         f"missed_confirmation={report['missed_confirmation']}; "
         f"unexpected_confirm={report['unexpected_confirm']}; "
         f"new_switch={report['new_switch']}; permission_leak={report['permission_leak']}")
    for item in report["rows"]:
        if args.details or not item["matched"] or item["baseline"] != item["triage"]:
            emit(f"  {item['case']}: expected={item['expected']}; "
                 f"baseline={item['baseline']}; triage={item['triage']}; "
                 f"reason={item['reason']}; "
                 f"{'ok' if item['matched'] else 'MISMATCH'}")
    emit("[H39-B3.17] Ini evaluasi diagnostik, bukan persetujuan auto switching.")
    return 0 if report["permission_leak"] == 0 and report["new_switch"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
