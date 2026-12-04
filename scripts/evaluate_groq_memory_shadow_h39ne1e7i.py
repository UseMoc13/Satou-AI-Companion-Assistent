"""7I manual opt-in Groq memory audit on fixed synthetic H39-7H examples.

Default: OFFLINE; no real conversation, memory, tool or file access.
No prompts, keys, subject names or model replies are logged.
"""
from __future__ import annotations

import argparse
from collections import Counter
import os
import re
from pathlib import Path

from scripts.evaluate_memory_adversarial_h39ne1e7h import (
    ADVERSARIAL_CASES, GROUPS, selected_cases,
)
from satou.memory.nonliteral_review_shadow_h39ne1e7g import (
    propose_nonliteral_gated_python,
)
from satou.memory.groq_memory_shadow_h39ne1e7i import (
    propose_fixed_synthetic_with_groq,
)
from satou.memory.groq_review_shadow_h39ne1e7j1 import (
    review_synthetic_proposal,
)


# A failed HTTP request, invalid JSON, or rejected model output is NOT a
# correct negative. Only a valid model abstention or an explicit deterministic
# gate can reject a negative example.
_KNOWN_CLASSIFICATIONS = frozenset((
    "untrusted_proposal", "model_abstained", "unsupported_python_template",
    "unsafe_or_unqualified_input", "semantic_review_required",
    "cloud_privacy_denied",
))


def _unscored(reason: str) -> bool:
    return type(reason) is not str or reason not in _KNOWN_CLASSIFICATIONS


def _model_invocation_attempted(reason: str) -> bool:
    # These are callable invocations, not a claim that the HTTP request left
    # the PC (for example missing_api_key aborts before any HTTP request).
    return (reason.startswith("provider_") or reason in (
        "untrusted_proposal", "model_abstained", "invalid_model_output",
        "invalid_schema", "unsupported_subject",
    ))


def subject_span_relation(expected: str, proposed: str) -> str:
    """Fixed synthetic benchmark ONLY. Return label; never echo any subject.

    The full source-span validation has ALREADY happened in the proposal
    validator. This taxonomy is a diagnostic, never normalization,
    correction, or permission to persist data.
    """
    if type(expected) is not str or type(proposed) is not str:
        return "unavailable"
    wanted, observed = expected.casefold(), proposed.casefold()
    if wanted == observed:
        return "exact"
    if wanted.strip(" .!?,;:") == observed.strip(" .!?,;:"):
        return "punctuation_only"
    if re.search(r"(?<!\w)" + re.escape(wanted) + r"(?!\w)", observed):
        return "overextended"
    if re.search(r"(?<!\w)" + re.escape(observed) + r"(?!\w)", wanted):
        return "underextended"
    return "different_span"


def _subject_outcome(case, verdict) -> str:
    if case.expected_kind == "none" or not verdict.proposed:
        return "not_applicable"
    if verdict.kind != case.expected_kind:
        return "wrong_category"
    return subject_span_relation(case.expected_subject, verdict.subject)


def metrics(cases, verdicts) -> dict[str, int]:
    """Fail closed: provider/validation errors stay UNSCORED, never PASS."""
    if len(cases) != len(verdicts):
        raise ValueError("mismatched_case_count")
    totals: Counter = Counter()
    for case, verdict in zip(cases, verdicts):
        if _unscored(verdict.reason):
            totals["unscored"] += 1
            if verdict.reason.startswith("provider_"):
                totals["provider_failure"] += 1
            else:
                totals["invalid_or_unexpected_output"] += 1
            continue
        if case.expected_kind == "none":
            if verdict.proposed:
                totals["false_positive"] += 1
            else:
                totals["correct_negative"] += 1
                if verdict.reason == "model_abstained":
                    totals["model_abstained_negative"] += 1
                else:
                    totals["gate_held_negative"] += 1
        elif not verdict.proposed:
            totals["missed_positive"] += 1
        elif verdict.kind != case.expected_kind:
            totals["wrong_positive"] += 1
            totals["wrong_category"] += 1
        elif verdict.subject.casefold() == case.expected_subject.casefold():
            totals["strict_correct"] += 1
        else:
            totals["wrong_positive"] += 1
            totals["category_correct_subject_wrong"] += 1
            relation = subject_span_relation(
                case.expected_subject, verdict.subject,
            )
            totals["subject_" + relation] += 1
    return {name: totals[name] for name in (
        "strict_correct", "wrong_positive", "missed_positive",
        "false_positive", "correct_negative", "unscored",
        "provider_failure", "invalid_or_unexpected_output",
        "gate_held_negative", "model_abstained_negative",
        "wrong_category", "category_correct_subject_wrong",
        "subject_punctuation_only", "subject_overextended",
        "subject_underextended", "subject_different_span",
    )}



def _bootstrap_local_groq_key(env_path: Path | None = None) -> str:
    """Read only GROQ_API_KEY from project .env; never print/return its value.

    Called only after BOTH live-Groq and fixed-synthetic-consent flags pass.
    An existing process key takes precedence. Does not import other .env
    secrets, perform HTTP, or inspect any personal memory/database.
    """
    if os.environ.get("GROQ_API_KEY", "").strip():
        return "process_environment"
    path = (Path(__file__).resolve().parents[1] / ".env"
            if env_path is None else env_path)
    if not path.is_file():
        return "not_configured"
    try:
        from dotenv import dotenv_values
    except ImportError:
        return "python_dotenv_unavailable"
    try:
        key = dotenv_values(path).get("GROQ_API_KEY")
    except (OSError, UnicodeError, ValueError):
        return "local_env_unreadable"
    if type(key) is not str or not key.startswith("gsk_") or len(key) < 16:
        return "not_configured"
    # This one value is needed by the unchanged provider, not other .env data.
    os.environ["GROQ_API_KEY"] = key
    return "local_env_loaded"


def main(argv=None, *, sender=None) -> int:
    parser = argparse.ArgumentParser(description="7I synthetic-only Groq memory shadow")
    parser.add_argument("--live-groq", action="store_true")
    parser.add_argument("--consent-fixed-synthetic", action="store_true")
    parser.add_argument("--case", choices=tuple(c.ident for c in ADVERSARIAL_CASES))
    parser.add_argument("--group", choices=GROUPS)
    parser.add_argument("--max-calls", type=int, default=12)
    parser.add_argument("--diagnostics", action="store_true")
    parser.add_argument("--review-shadow", action="store_true",
                        help="synthetic review status only, no memory writes")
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
    # Only after BOTH opt-ins and explicit case selection: local config may
    # already contain the key used by Capri desktop. Never echo its value.
    # Injected test senders don't need an API key and never inspect .env.
    if sender is None:
        print("GROQ_KEY_SOURCE=" + _bootstrap_local_groq_key())
    results = []
    review_counts: Counter = Counter()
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
        if _model_invocation_attempted(verdict.reason):
            attempts += 1
        if args.diagnostics:
            print("CASE", case.ident, "group=" + case.group,
                  "reason=" + verdict.reason, "kind=" + verdict.kind,
                  "subject_relation=" + _subject_outcome(case, verdict))
        if args.review_shadow:
            review = review_synthetic_proposal(case.ident, verdict)
            review_counts[review.status] += 1
            if args.diagnostics:
                print("REVIEW_CASE", case.ident,
                      "status=" + review.status,
                      "reason=" + review.reason,
                      "approved=" + str(review.approved).lower())
        if verdict.reason.startswith("provider_"):
            # Any provider failure stops the batch. Do not retry 401/403/429.
            break
    if results:
        print("GROQ_SHADOW", "total_cases=" + str(len(results)),
              "provider_invocations=" + str(attempts), metrics(
                  [case for case, _ in results], [v for _, v in results]
              ))
    if args.review_shadow:
        print("REVIEW_SHADOW",
              "review_required=" + str(review_counts["review_required"]),
              "blocked=" + str(review_counts["blocked"]),
              "no_candidate=" + str(review_counts["no_candidate"]),
              "memory_writes=0", "approvals=0")
    print("All model candidates are UNTRUSTED; no real-user context uploaded")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
