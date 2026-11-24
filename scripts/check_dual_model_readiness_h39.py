"""Read-only dual local Ollama readiness preview (H39-B3.22)."""
from __future__ import annotations

import argparse

from satou.core.dual_model_readiness_h39 import TARGETS, readiness_report


def main(argv=None, *, emit=print, fetch=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-local", action="store_true",
                        help="Explicitly probe the two local read-only Ollama API endpoints")
    args = parser.parse_args(argv)
    emit("[H39-B3.22] Dual-model readiness (diagnostic only).")
    for target in TARGETS:
        emit(f"  {target.role}: model={target.model} endpoint={target.url}")
    if not args.live_local:
        emit("[H39-B3.22] OFFLINE PREVIEW: no server contacted. "
             "Add --live-local for read-only /api/tags and /api/ps checks.")
        return 0
    report = readiness_report(fetch=fetch)
    for row in report:
        emit(f"[{row['role'].upper()}] reachable={row['reachable']} "
             f"installed={row['installed']} loaded={row['loaded']} "
             f"processor={row['processor']} error={row['error'] or '-'}")
    emit("[H39-B3.22] NOT VERIFIED: profile if processor unknown, "
         "latency, memory headroom, model switching, tool safety or live conversation.")
    return 0 if all(row["reachable"] and row["installed"] for row in report) else 2


if __name__ == "__main__":
    raise SystemExit(main())
