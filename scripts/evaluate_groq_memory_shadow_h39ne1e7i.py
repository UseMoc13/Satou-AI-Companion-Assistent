"""7I manual opt-in Groq memory audit on fixed synthetic H39-7H examples.

Default: OFFLINE; no real conversation, memory, tool or file access.
No prompts, keys, subject names or model replies are logged.
"""
from __future__ import annotations

import argparse
from collections import Counter

from scripts.evaluate_memory_adversarial_h39ne1e7h import (
    ADVERSARIAL_CASES, GROUPS, selected_cases,
)
from satou.memory.nonliteral_review_shadow_h39ne1e7g import (
    propose_nonliteral_gated_python,
)
from satou.memory.groq_memory_shadow_h39ne1e7i import (
    propose_fixed_synthetic_with_groq,
)


def metrics(cases, verdicts) -> dict[str, int]:
    """Strict scoring: wrong subject or category can never count as success."""
    if len(cases) != len(verdicts):
        raise ValueError("mismatched_case_count")
    totals: Counter = Counter()
    for case, verdict in zip(cases, verdicts):
        if case.expected_kind == "none":
            if verdict.proposed:
                totals["false_positive"] += 1
            else:
                totals["correct_negative"] += 1
        elif not verdict.proposed:
            totals["missed_positive"] += 1
        elif (verdict.kind == case.expected_kind
              and verdict.subject.casefold() == case.expected_subject.casefold()):
            totals["strict_correct"] += 1
        else:
            totals["wrong_positive"] += 1
        totals["reason_" + verdict.reason] += 1
    return {name: totals[name] for name in (
        "strict_correct", "wrong_positive", "missed_positive",
        "false_positive", "correct_negative",
    )}


def main(argv=None, *, sender=None) -> int:
    parser = argparse.ArgumentParser(description="7I synthetic-only Groq memory shadow")
    parser.add_argument("--live-groq", action="store_true")
    parser.add_argument("--consent-fixed-synthetic", action="store_true")
    parser.add_argument("--case", choices=tuple(c.ident for c in ADVERSARIAL_CASES))
    parser.add_argument("--group", choices=GROUPS)
    parser.add_argument("--max-calls", type=int, default=12)
    parser.add_argument("--diagnostics", action="store_true")
    args = parser.parse_args(argv)
    if not 1 <= args.max_calls <= 60:
        parser.error("--max-calls must be between 1 and 60")
    if args.live_groq != args.consent_fixed_synthetic:
        parser.error("live Groq and fixed synthetic consent must be supplied together")
    if args.live_groq and args.case is None and args.group is None:
        parser.error("explicitly select --case or --group for Groq tests")
    cases = tuple(c for c in selected_cases(args.group)
                  if args.case is None or c.ident == args.case)
    if not cases:
        parser.error("no matching fixed synthetic cases")
    baseline = [propose_nonliteral_gated_python(c.utterance) for c in cases]
    print("H39-NE1E.7I | SYNTHETIC ONLY | SHADOW | NO MEMORY WRITES")
    print("FIXED_BASELINE", "total=" + str(len(cases)), metrics(cases, baseline))
    if not args.live_groq:
        print("CLOUD_CALLS=0; Groq semantic quality NOT measured")
        return 0
    results = []
    attempts = 0
    for case in cases:
        if attempts >= args.max_calls:
            print("BOUNDED_STOP max_calls=" + str(args.max_calls))
            break
        verdict = propose_fixed_synthetic_with_groq(
            case.ident, terminal_origin=True,
            explicit_synthetic_cloud_consent=True, sender=sender,
        )
        results.append((case, verdict))
        if verdict.reason in (
            "provider_unavailable", "invalid_model_output",
            "invalid_schema", "unsupported_subject",
            "untrusted_proposal", "model_abstained",
        ):
            attempts += 1
        if args.diagnostics:
            print("CASE", case.ident, "group=" + case.group,
                  "reason=" + verdict.reason, "kind=" + verdict.kind)
        if verdict.reason == "provider_unavailable":
            # No retry on API, authentication, rate-limit or network failure.
            break
    if results:
        print("GROQ_SHADOW", "total_scored=" + str(len(results)),
              "attempts=" + str(attempts), metrics(
                  [case for case, _ in results], [v for _, v in results]
              ))
    print("All model candidates are UNTRUSTED; no real-user context uploaded")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
