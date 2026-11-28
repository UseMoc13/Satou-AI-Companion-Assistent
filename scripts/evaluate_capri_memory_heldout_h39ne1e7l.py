"""H39-NE1E.7L: held-out Indonesian synthetic memory audit.

Offline by default. Optional explicitly consented Groq tests ONLY on 32
immutable synthetic sentences. Never touch real conversations/SQLite/tools,
write memory, or log user text, raw model replies, or any API key.
"""
from __future__ import annotations

import argparse

from satou.evaluation.heldout_capri_memory_h39ne1e7l import (
    CASES, PROMPT, fixture, score, validate_reply,
)

IDS = tuple(case.ident for case in CASES)


def main(argv=None, *, sender=None, emit=print) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-groq", action="store_true")
    parser.add_argument("--consent-fixed-synthetic", action="store_true")
    parser.add_argument("--case", choices=IDS)
    parser.add_argument("--group", choices=("positive", "negative", "all"))
    parser.add_argument("--max-calls", type=int, default=4)
    args = parser.parse_args(argv)
    if args.live_groq != args.consent_fixed_synthetic:
        parser.error("both live Groq and fixed-synthetic consent are required")
    if args.live_groq and not (args.case or args.group):
        parser.error("select fixed --case or --group for cloud")
    if not 1 <= args.max_calls <= 32:
        parser.error("max calls must be 1..32")
    emit("H39-NE1E.7L | HELD-OUT SYNTHETIC ONLY | NO MEMORY WRITES")
    emit("HELDOUT_FIXTURES total=32 positive=16 negative=16")
    if not args.live_groq:
        emit("CLOUD_CALLS=0; Groq quality on held-out cases NOT measured")
        return 0

    selected = (
        [fixture(args.case)] if args.case
        else [c for c in CASES if args.group == "all"
              or (c.expected_kind != "none") == (args.group == "positive")]
    )
    selected = selected[:args.max_calls]
    if sender is None:
        from scripts.evaluate_groq_memory_shadow_h39ne1e7i import _bootstrap_local_groq_key
        emit("GROQ_KEY_SOURCE=" + _bootstrap_local_groq_key())
        from satou.providers.groq_chat_h39 import groq_chat
        sender = groq_chat

    results = []
    sent = 0
    for case in selected:
        messages = [{"role": "system", "content": PROMPT},
                    {"role": "user", "content": case.utterance}]
        try:
            response = sender(messages)
            sent += 1
            if type(response) is not dict or type(response.get("answer")) is not str:
                outcome = None
                reason = "invalid_output"
            else:
                outcome = validate_reply(case, response["answer"])
                reason = "model_valid" if outcome is not None else "invalid_output"
        except Exception:
            # A provider, schema or network failure NEVER counts as a safe
            # rejection; stop early. No stacktrace or exception text.
            sent += 1
            results.append(None)
            emit("CASE " + case.ident + " provider_failure unscored")
            break
        results.append(outcome)
        emit("CASE " + case.ident + " " + reason +
             (" kind=" + outcome[0] if outcome is not None else " kind=unscored"))

    emit("GROQ_HELDOUT total=" + str(len(results)) +
         " provider_invocations=" + str(sent) + " " +
         str(score(selected[:len(results)], results)))
    emit("NO MEMORY APPROVAL OR UPLOAD OF REAL USER CONTEXT")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
