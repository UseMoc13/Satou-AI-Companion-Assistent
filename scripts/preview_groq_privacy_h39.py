"""H39-B3.26 Groq synthetic privacy and latency preview.

Default is offline. Opt-in transmits ONE fixed, non-personal prompt to Groq.
Never reads memory, device state, file contents, history or keys from disk.
"""
from __future__ import annotations

import argparse
from time import perf_counter

from satou.core.cloud_privacy_gateway_h39 import prepare_synthetic_messages
from satou.providers.groq_preview_h39 import call_synthetic_groq, GroqPreviewError, MODEL

FIXTURE = "Jelaskan dalam satu kalimat mengapa langit tampak biru."


def main(argv=None, *, emit=print, provider=call_synthetic_groq):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-groq", action="store_true",
                        help="Explicit consent to send one fixed synthetic prompt")
    args = parser.parse_args(argv)
    emit(f"[H39-B3.26] Groq provider={MODEL}; privacy=synthetic-only; "
         "no real user data, memory, files, camera, screen, or tools.")
    if not args.live_groq:
        emit("[H39-B3.26] OFFLINE: no credentials read, no remote requests.")
        return 0
    messages = prepare_synthetic_messages(FIXTURE, consent=True)
    started = perf_counter()
    try:
        result = provider(messages, live_opt_in=True)
    except (GroqPreviewError, PermissionError, ValueError) as exc:
        category = exc.category if isinstance(exc, GroqPreviewError) else type(exc).__name__
        emit(f"[H39-B3.26] Failure: {category}; "
             "no automatic retry, no production fallback.")
        return 2
    latency_ms = round((perf_counter() - started) * 1000)
    emit(f"[H39-B3.26] OK elapsed_ms={latency_ms} usage={result['usage']}")
    emit(f"[H39-B3.26] Synthetic reply: {result['answer']}")
    emit("[H39-B3.26] Human review needed; production routing and Qwen fallback NOT enabled.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
