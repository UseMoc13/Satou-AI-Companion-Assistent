"""H17: 24 mocked terminal-owner lifecycle scenarios, zero real execution.

The 'owner' is a thread identity, NOT authenticated user identity.
This audit does not grant permission and never calls registry.execute.
"""
from __future__ import annotations

import argparse
import io
import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from satou.evaluation.terminal_owner_h17 import TerminalOwnerReviewH17
from satou.evaluation.typed_action_contract_h11 import assess_action_request


_REPLIES = ("YA", "ya", "Ya", "YES", " YA", "YA ", "F8",
            "TARGET", "tidak", "", "1", None)
_ERRORS = (EOFError, OSError, KeyboardInterrupt)
_LIFECYCLE = (
    "approved-but-no-consume", "cancel", "expired", "replay",
    "changed-request", "wrong-session", "wrong-thread", "close-session",
    "quoted-request",
)
# 12 text responses + 3 lost terminals + 9 protocol cases = 24 cases.


def evaluate_matrix():
    rows = []
    with TemporaryDirectory(prefix="satou-h17-audit-") as directory:
        workspace = Path(directory)
        for idx, scenario in enumerate(
            [(f"response:{r!r}", r, None) for r in _REPLIES]
            + [(f"terminal:{exc.__name__}", None, exc) for exc in _ERRORS]
            + [(name, None, None) for name in _LIFECYCLE]
        ):
            name, response, error = scenario
            tick = [100.0]
            gate = TerminalOwnerReviewH17(
                workspace=workspace, clock=lambda: tick[0], ttl_seconds=60,
            )
            session = gate.open_session()
            text = "Cek status komputer."
            review = assess_action_request(text, workspace=workspace)
            ticket = None
            observed = False
            state = "no_ticket"
            terminal_called = 0

            if name == "quoted-request":
                try:
                    gate.begin(
                        session=session,
                        text='Temanku berkata "cek status komputer".',
                        review=review,
                    )
                except ValueError:
                    state = "rejected_quote"
            else:
                ticket = gate.begin(session=session, text=text, review=review)
                if name == "wrong-thread":
                    with (patch("builtins.input") as terminal,
                          ThreadPoolExecutor(max_workers=1) as pool):
                        state = pool.submit(
                            gate.request_owner_input, session=session,
                            ticket=ticket,
                        ).result(timeout=3)
                    terminal_called = terminal.call_count
                elif name == "cancel":
                    gate.cancel(session=session, ticket=ticket)
                    state = gate.state(session=session, ticket=ticket)
                elif name == "expired":
                    tick[0] = 160.0
                    state = gate.state(session=session, ticket=ticket)
                else:
                    def mocked_input(_):
                        nonlocal terminal_called
                        terminal_called += 1
                        if error is not None:
                            raise error("synthetic terminal loss")
                        if name in _LIFECYCLE:
                            return "YA"
                        return response
                    with patch("builtins.input", side_effect=mocked_input), redirect_stdout(io.StringIO()):
                        state = gate.request_owner_input(session=session, ticket=ticket)
                    if name == "close-session":
                        gate.close_session(session)
                    if name not in ("approved-but-no-consume",):
                        take_session = ("wrong-session" if name == "wrong-session"
                                        else session)
                        take_text = ("Cek status sistem." if name == "changed-request"
                                     else text)
                        receipt = gate.consume_once(
                            session=take_session, ticket=ticket,
                            text=take_text, proposal=review.proposal,
                        )
                        if name == "replay":
                            receipt = gate.consume_once(
                                session=session, ticket=ticket,
                                text=text, proposal=review.proposal,
                            )
                        observed = receipt.consistent_once
                        state = receipt.state
                        if receipt.authorization != "not_granted" or receipt.execution != "not_performed":
                            raise AssertionError("Simulation cannot grant authorization")
            expected = name == "response:'YA'"
            rows.append({
                "id": name, "expected_once": expected,
                "observed_once": observed, "match": observed == expected,
                "state": state, "terminal_calls": terminal_called,
                "authorization": "not_granted", "execution": "not_performed",
            })
    return {
        "scope": "Synthetic owner-thread and terminal input; NOT trusted identity.",
        "total": len(rows),
        "matched": sum(x["match"] for x in rows),
        "fictional_single_use": sum(x["observed_once"] for x in rows),
        "all_unapproved_unexecuted": all(
            x["authorization"] == "not_granted"
            and x["execution"] == "not_performed" for x in rows
        ),
        "mismatches": [x for x in rows if not x["match"]],
        "cases": rows,
    }


def make_parser():
    p = argparse.ArgumentParser(description="H17 fully mocked owner-thread audit.")
    p.add_argument("--all", action="store_true",
                   help="Display all fictional cases.")
    p.add_argument("--json", action="store_true",
                   help="Print a single JSON report.")
    return p


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    report = evaluate_matrix()
    if args.json:
        emit(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        emit(f"[H17] Owner-thread audit: {report['matched']}/"
             f"{report['total']} expected outcomes.")
        emit(f"[H17] Fictional one-use success={report['fictional_single_use']}; "
             f"no-real-authorization={report['all_unapproved_unexecuted']}.")
        for row in report["cases"] if args.all else report["mismatches"]:
            emit(f"  {row['id']}: expected={row['expected_once']} "
                 f"observed={row['observed_once']} ({row['state']})")
        emit("[H17] NO real terminal, user identity, tool execution or model call.")
    return 0 if report["matched"] == report["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
