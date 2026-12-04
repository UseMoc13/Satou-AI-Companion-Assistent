"""S13-D2D3H7 — read-only local pre-execution gate diagnostics.

No model call, no tool execution, no user memory access or permission.
Separate offline tests exercise real VoiceEngine and tool registry with mocks.
"""
from __future__ import annotations

import argparse
import json

from satou.evaluation.dispatch_boundary_scenarios import audit_static_dispatch


def make_parser():
    parser = argparse.ArgumentParser(description="Inspect static tool-routing gates, not authorization.")
    parser.add_argument("--json", action="store_true", help="Print one JSON document to stdout.")
    parser.add_argument("--all", action="store_true", help="Show all fictional phrases and gate results.")
    parser.add_argument("--strict", action="store_true",
                        help="Exit nonzero on mismatches (optional CI gate).")
    return parser


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    result = audit_static_dispatch()
    if args.json:
        emit(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    emit(f"[H7] STATIC ONLY: {result['matches']}/{result['total']} gate expectations matched.")
    for item in result["mismatches"] if not args.all else result["cases"]:
        emit(f"  {item['id']} [{item['category']}] "
             f"route={item['route_candidate']!r} preview={item['voice_preview_tool']!r} "
             f"expected=({item['expected_route']!r}, {item['expected_preview']!r})")
        if args.all:
            emit(f"    {item['text']}")
    emit("[H7] No model, desktop action, file changes, approval or execution.")
    emit("[H7] Static gate matches do not prove runtime safety. "
         "The mocked VoiceEngine/CLI/registry regression tests are separate.")
    if result["mismatches"]:
        emit("[H7] Review detected mismatches before considering production routing changes.")
    return 1 if args.strict and result["mismatches"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
