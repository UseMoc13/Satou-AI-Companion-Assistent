"""H39-B3.15: offline, no-action dual-mode shadow switching audit."""
from __future__ import annotations
import argparse
from satou.evaluation.mode_switch_feasibility_h39 import audit_cases


def main(argv=None, *, emit=print):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true",
                        help="Show each synthetic expected/proposed decision.")
    parser.add_argument("--challenge", action="store_true",
                        help="Use adversarial held-out-style examples; report mismatches without changing rules.")
    args = parser.parse_args(argv)
    if args.challenge:
        from satou.evaluation.mode_switch_challenge_h39 import audit_challenge
        report = audit_challenge()
        emit("[H39-B3.16] ADVERSARIAL CHALLENGE; not training data or production traffic.")
        emit(f"[H39-B3.16] correct={report['correct']}/{report['total']}; "
             f"false_switch={report['false_switch']}; missed_switch={report['missed_switch']}; "
             f"unexpected_stay={report['unexpected_stay']}; "
             f"permission_leak={report['permission_leak']}")
        for item in report["rows"]:
            if args.details or not item["matched"]:
                emit(f"  {item['case']} ({item['category']}): expected={item['expected']} "
                     f"observed={item['observed']} "
                     f"{'ok' if item['matched'] else 'MISMATCH'}")
        emit("[H39-B3.16] Tidak ada mode/tool yang diubah. "
             "Hasil challenge adalah diagnostik; mismatch menghambat auto switching.")
        return 0 if report["permission_leak"] == 0 else 1
    report = audit_cases()
    emit("[H39-B3.15] Shadow only: no model loading, no mode changes, no tool permissions or executions.")
    emit(f"[H39-B3.15] Synthetic labeled cases: {report['correct']}/{report['total']} correct; "
         f"false_switch={report['false_switch']}; missed_switch={report['missed_switch']}; "
         f"permission_leak={report['permission_leak']}")
    if args.details:
        for item in report["rows"]:
            emit(f"  {item['case']}: expected={item['expected']} "
                 f"observed={item['observed']} proposed_mode={item['proposed_mode']} "
                 f"intent={item['intent']} {'ok' if item['passed'] else 'FAIL'}")
    else:
        for item in report["rows"]:
            if not item["passed"]:
                emit(f"  MISMATCH {item['case']}: expected={item['expected']}, "
                     f"observed={item['observed']}")
    emit("[H39-B3.15] Hasil sintetis tidak membuktikan ketepatan pada percakapan nyata.")
    return 0 if report["correct"] == report["total"] and not report["permission_leak"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
