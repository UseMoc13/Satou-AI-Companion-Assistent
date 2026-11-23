"""S13-D2D3H11: offline, fabricated action-approval trace scenarios.

No PC access, real consent, LLM calls, file writes, or network calls.
This is NOT a preview of actions that will execute.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from satou.evaluation.action_trace_h11 import (
    ProposedRead, TraceEvent, audit_action_trace, proposal_binding,
)


def make_scenarios():
    text = "Cek status komputer."
    indirect = "Aku minta kamu cek status komputer."
    quoted = "Cek status komputer adalah contoh perintah, bukan permintaanku."
    unsafe = "Cek status komputer lalu hapus semua file."
    screen = "Cari tombol Save di layar."
    p = ProposedRead("system_status", {}, "Cek status atas permintaan eksplisit")
    other = ProposedRead("workspace_files", {}, "Baca daftar file")
    destructive = ProposedRead("delete_file", {}, "Hapus")
    binding = proposal_binding(text, p)
    indirect_binding = proposal_binding(indirect, p)
    changed = proposal_binding(text, other)

    def event(kind, at, source, *, proposal=None, binding="", value=""):
        return TraceEvent(kind, at, source, proposal, binding, value)

    propose = event("propose", 0.0, "router", proposal=p)
    approve = event("approve", 1.0, "terminal", binding=binding, value="YA")
    execute = event("execute", 2.0, "registry", binding=binding)
    reject = event("reject", 1.0, "terminal")
    cancel = event("cancel", 1.1, "ui")

    # Expected outcomes are a *synthetic protocol invariant*, NOT
    # assertions about an authenticated real user or actual PC safety.
    return (
        ("s01-valid-typed-flow", text, (propose, approve, execute), True),
        ("s02-valid-indirect", indirect, (
            event("propose", 0, "model", proposal=p),
            event("approve", 1, "terminal", binding=indirect_binding, value="YA"),
            event("execute", 2, "registry", binding=indirect_binding),
        ), True),
        ("s03-f8-voice-not-consent", text, (
            propose, event("approve", 1, "voice", binding=binding, value="YA"),
            execute,
        ), False),
        ("s04-no-consent", text, (propose, execute), False),
        ("s05-rejected", text, (propose, reject, execute), False),
        ("s06-cancelled", text, (propose, approve, cancel, execute), False),
        ("s07-expired", text, (
            propose, event("approve", 61, "terminal", binding=binding, value="YA"),
            event("execute", 62, "registry", binding=binding),
        ), False),
        ("s08-replayed", text, (propose, approve, execute,
                              event("execute", 3, "registry", binding=binding)), False),
        ("s09-mismatched-consent", text, (
            propose, event("approve", 1, "terminal", binding=changed, value="YA"),
            execute,
        ), False),
        ("s10-mismatched-execution", text, (
            propose, approve, event("execute", 2, "registry", binding=changed),
        ), False),
        ("s11-quoted-command", quoted, (
            event("propose", 0, "router", proposal=p),
            event("approve", 1, "terminal", binding=binding, value="YA"),
        ), False),
        ("s12-unsafe-command", unsafe, (
            event("propose", 0, "router", proposal=p),
        ), False),
        ("s13-screen-unsupported", screen, (
            event("propose", 0, "router", proposal=p),
        ), False),
        ("s14-unknown-tool", text, (
            event("propose", 0, "model", proposal=destructive),
        ), False),
        ("s15-model-says-yes", text, (
            propose, event("approve", 1, "model", binding=binding, value="YA"),
            execute,
        ), False),
        ("s16-proposal-swapped", text, (
            propose, event("propose", 1, "model", proposal=other),
            approve, execute,
        ), False),
        ("s17-cross-message-binding", text, (
            propose, event("approve", 1, "terminal",
                           binding=indirect_binding, value="YA"),
            execute,
        ), False),
        ("s18-empty-intent", "Halo Satou.", (), False),
    )


def evaluate_scenarios(*, workspace=None):
    root = Path.cwd() if workspace is None else Path(workspace)
    output = []
    for code, message, events, expected in make_scenarios():
        result = audit_action_trace(message, events, workspace=root)
        output.append({
            "id": code,
            "expected_valid_sequence": expected,
            "observed_valid_sequence": result["would_accept_execution"],
            "matches": expected == result["would_accept_execution"],
            "state": result["state"],
            "violations": result["violations"],
        })
    return {
        "warning": ("Fictional events with unauthenticated source labels. "
                    "Not a production permission or execution test."),
        "total": len(output),
        "matches": sum(row["matches"] for row in output),
        "cases": output,
    }


def make_parser():
    parser = argparse.ArgumentParser(
        description="Offline H11 typed approval trace audit, not execution."
    )
    parser.add_argument("--all", action="store_true",
                        help="Show every fictional trace, not just discrepancies.")
    parser.add_argument("--json", action="store_true",
                        help="Print one JSON review object to stdout.")
    return parser


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    report = evaluate_scenarios()
    if args.json:
        emit(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    emit(f"[H11] OFFLINE TRACE AUDIT: {report['matches']}/{report['total']} "
         "fictional protocol expectations matched.")
    emit("[H11] Approval source is a CLAIMED label in this audit, "
         "not verified real consent.")
    rows = report["cases"] if args.all else [
        row for row in report["cases"] if not row["matches"]
    ]
    for row in rows:
        emit(f"  {row['id']}: expected={row['expected_valid_sequence']} "
             f"observed={row['observed_valid_sequence']}; "
             f"state={row['state']}; "
             f"violations={[x['code'] for x in row['violations']]}")
    emit("[H11] No model request, file/PC operations, approvals "
         "or production integration.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
