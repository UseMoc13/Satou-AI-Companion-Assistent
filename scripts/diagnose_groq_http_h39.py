"""Compare authorized minimal versus full synthetic Groq requests.

Both calls use the same fixed public synthetic fixture. No user data, memory,
screen, camera, files or tools. Opt-in required; max two live requests.
"""
from __future__ import annotations

import argparse
from satou.core.cloud_privacy_gateway_h39 import FIXTURE, prepare_synthetic_messages
from satou.providers.groq_preview_h39 import call_synthetic_groq, GroqPreviewError


def main(argv=None, *, provider=call_synthetic_groq, emit=print):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-groq", action="store_true",
                        help="Allow two fixed synthetic Groq requests")
    args = parser.parse_args(argv)
    emit("[H39-B3.26a] Comparing minimal versus full request; "
         "fixed synthetic text only, never credentials or private context.")
    if not args.live_groq:
        emit("[H39-B3.26a] OFFLINE: no API access")
        return 0
    messages = prepare_synthetic_messages(FIXTURE, consent=True)
    results = {}
    for variant in ("minimal", "full"):
        try:
            outcome = provider(messages, live_opt_in=True,
                               request_variant=variant)
            results[variant] = "ok"
            emit("[H39-B3.26a] " + variant + "=ok tokens=" +
                 str(outcome.get("usage", {}).get("total_tokens", 0)))
        except GroqPreviewError as exc:
            results[variant] = exc.category
            emit("[H39-B3.26a] " + variant + "=" + exc.category +
                 " http_status=" + str(exc.http_status))
    if results.get("minimal") == "ok" and results.get("full") != "ok":
        emit("[H39-B3.26a] Difference is in request payload, not key access.")
    elif results.get("minimal") != "ok":
        emit("[H39-B3.26a] Minimal Python HTTP also failed. "
             "Compare HTTP client, network proxy, and request headers.")
    else:
        emit("[H39-B3.26a] Both request variants passed.")
    return 0 if results.get("minimal") == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
