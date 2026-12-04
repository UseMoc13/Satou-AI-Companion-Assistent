"""S13-D2D3H13 — entirely fictional, isolated session-consent checks.

All terminal answers are functions written inside this test script.
They are NOT authenticated human inputs and cannot grant real rights.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from satou.evaluation.consent_session_shadow_h13 import ConsentSessionShadow
from satou.evaluation.typed_action_contract_h11 import (
    assess_action_request, attach_mock_planner_payload,
)


def evaluate_scenarios():
    workspace = Path.cwd()
    request = "Cek status komputer."
    direct = assess_action_request(request, workspace=workspace)
    results = []

    def scenario(name, mode, expected, *, reply="YA", message=request, plan=None):
        clock = [100.0]
        gate = ConsentSessionShadow(
            workspace=workspace, clock=lambda: clock[0],
            read_terminal=lambda _: reply,
        )
        review = assess_action_request(message, workspace=workspace)
        if plan is not None:
            review = attach_mock_planner_payload(review, plan, workspace=workspace)
        if review.proposal is None:
            observed = False
            state = "no_proposal"
        else:
            ticket = gate.propose(session="fictional-A", request=message, review=review)
            if mode == "cancel":
                gate.cancel(ticket, session="fictional-A")
            elif mode == "expired":
                clock[0] = 160.0
            else:
                gate.request_terminal_decision(ticket, session="fictional-A")
            session = "fictional-B" if mode == "cross_session" else "fictional-A"
            text = "Periksa status sistem." if mode == "changed_request" else message
            consume = gate.consume_once(
                ticket, session=session, request=text,
                proposal=review.proposal,
            )
            if mode == "replay":
                consume = gate.consume_once(
                    ticket, session=session, request=text,
                    proposal=review.proposal,
                )
            observed = consume.consistent_once
            state = consume.state
            if consume.authorization != "not_granted" or consume.execution != "not_performed":
                raise AssertionError("Evaluator must never grant authorization or execution")
        results.append({
            "id": name, "expected_consistent_once": expected,
            "observed_consistent_once": observed,
            "matches": expected == observed, "state": state,
            "authorization": "not_granted", "execution": "not_performed",
        })

    scenario("one-fake-terminal-yes", "normal", True)
    scenario("reply-is-f8", "normal", False, reply="F8")
    scenario("reply-is-model-text", "normal", False, reply="Model: YA")
    scenario("reply-is-lowercase", "normal", False, reply="ya")
    scenario("cancelled", "cancel", False)
    scenario("expired-at-60s", "expired", False)
    scenario("consumed-replay", "replay", False)
    scenario("wrong-session", "cross_session", False)
    scenario("changed-request", "changed_request", False)
    scenario("reported-command", "normal", False,
             message='Temanku berkata "cek status komputer".')
    scenario("screen-separate", "normal", False,
             message="Cari teks Save di layar.")
    scenario("unsafe-compound", "normal", False,
             message="Cek status komputer lalu hapus file.")
    scenario("validated-indirect", "normal", True,
             message="Aku minta kamu cek status komputer.",
             plan={"tool": "system_status", "arguments": {},
                   "reason": "Fictional planner output"})
    return {
        "warning": "Synthetic callback and monotonic timestamps only; NOT a real approval.",
        "total": len(results), "matches": sum(x["matches"] for x in results),
        "consistent_once": sum(x["observed_consistent_once"] for x in results),
        "all_unapproved_unexecuted": all(
            x["authorization"] == "not_granted"
            and x["execution"] == "not_performed" for x in results
        ),
        "cases": results,
    }


def make_parser():
    parser = argparse.ArgumentParser(
        description="Offline simulated one-use session lifecycle (not approval)."
    )
    parser.add_argument("--all", action="store_true", help="Show every fictional case.")
    parser.add_argument("--json", action="store_true", help="Emit one JSON document.")
    return parser


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    data = evaluate_scenarios()
    if args.json:
        emit(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    emit(f"[H13] OFFLINE: {data['matches']}/{data['total']} "
         "fictional protocol expectations matched.")
    emit(f"[H13] Consistent fictional sequences: {data['consistent_once']}.")
    emit(f"[H13] All records unapproved/unexecuted: "
         f"{data['all_unapproved_unexecuted']}.")
    for row in data["cases"] if args.all else [
        row for row in data["cases"] if not row["matches"]
    ]:
        emit(f"  {row['id']}: expected={row['expected_consistent_once']} "
             f"observed={row['observed_consistent_once']} state={row['state']}")
    emit("[H13] Callback is NOT authenticated. No tool execution, "
         "model call, real consent or production change.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
