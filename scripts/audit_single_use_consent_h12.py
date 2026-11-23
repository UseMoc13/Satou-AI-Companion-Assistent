"""S13-D2D3H12 — fictional approval-lease state-machine audit.

No model calls, real terminal input, file modifications, or PC tools.
The mock-terminal channel string is forgeable: success here is NOT
proof of authentication, consent, or authorization.
"""
from __future__ import annotations

import argparse
import json

from satou.evaluation.single_use_consent_h12 import (
    ConsentLeaseSimulator, MockTerminalReceipt,
)
from satou.evaluation.typed_action_contract_h11 import assess_action_request


_PHRASE = "Cek status komputer."
_SESSION = "fictional-session"
_MOCK_YA = MockTerminalReceipt("YA", "mock_terminal")


def _simulate(kind: str) -> bool:
    sim = ConsentLeaseSimulator()
    review = assess_action_request(_PHRASE)
    if kind in ("quote_rejected", "unsupported_rejected"):
        phrase = ('Temanku berkata "cek status komputer".'
                  if kind == "quote_rejected" else "Tampilkan informasi sistem.")
        try:
            sim.prepare(review=assess_action_request(phrase),
                        original_request=phrase, session_key=_SESSION, at=0)
        except ValueError:
            return True
        return False
    ticket = sim.prepare(review=review, original_request=_PHRASE,
                         session_key=_SESSION, at=0, ttl_seconds=10)

    def approve(*, at=1, receipt=_MOCK_YA, session=_SESSION):
        return sim.acknowledge_mock_terminal(
            ticket=ticket, session_key=session, receipt=receipt, at=at,
        )

    def use(*, at=2, phrase=_PHRASE, session=_SESSION):
        return sim.consume_for_audit(
            ticket=ticket, session_key=session, original_request=phrase,
            review=review, at=at,
        )

    def state(*, at=2):
        return sim.status(ticket=ticket, session_key=_SESSION, at=at).state

    if kind == "valid":
        return approve() and use() and state() == "consumed_simulated"
    if kind == "no_approval":
        return not use() and state() == "pending"
    if kind == "voice_f8":
        return not approve(receipt=MockTerminalReceipt("F8", "voice")) and state() == "rejected"
    if kind == "model_ya":
        return not approve(receipt=MockTerminalReceipt("YA", "model")) and state() == "rejected"
    if kind == "lowercase_ya":
        return not approve(receipt=MockTerminalReceipt("ya", "mock_terminal")) and state() == "rejected"
    if kind == "expired_before":
        return not approve(at=10) and state(at=10) == "expired"
    if kind == "expired_after":
        return approve() and not use(at=10) and state(at=10) == "expired"
    if kind == "replay":
        return approve() and use() and not use(at=3) and state(at=3) == "consumed_simulated"
    if kind == "cross_session":
        return (not approve(session="other-session")
                and not use(session="other-session")
                and state() == "pending")
    if kind == "changed_request":
        return (approve() and not use(phrase="Lihat daftar file di workspace.")
                and state() == "rejected")
    if kind == "cancelled":
        return (approve() and sim.cancel(ticket=ticket, session_key=_SESSION, at=2)
                and not use(at=3) and state(at=3) == "cancelled")
    if kind == "duplicate_pending":
        try:
            sim.prepare(review=review, original_request=_PHRASE,
                        session_key=_SESSION, at=1)
        except ValueError:
            return state() == "pending"
        return False
    if kind == "other_session":
        another = sim.prepare(review=review, original_request=_PHRASE,
                              session_key="separate-session", at=1)
        return (another != ticket and sim.status(
            ticket=another, session_key="separate-session", at=1,
        ).state == "pending")
    raise ValueError("Unsupported fictional scenario")


CASES = (
    "valid", "no_approval", "voice_f8", "model_ya", "lowercase_ya",
    "expired_before", "expired_after", "replay", "cross_session",
    "changed_request", "cancelled", "duplicate_pending", "other_session",
    "quote_rejected", "unsupported_rejected",
)


def audit_mock_leases() -> dict:
    rows = [{"case": kind, "expected_behavior_met": bool(_simulate(kind))}
            for kind in CASES]
    return {
        "warning": ("SIMULATION ONLY: mock terminal source is a claim, "
                    "not authenticated origin or execution permission."),
        "total": len(rows),
        "matched": sum(row["expected_behavior_met"] for row in rows),
        "cases": rows,
        "real_authorization": False,
        "real_execution": False,
    }


def make_parser():
    parser = argparse.ArgumentParser(description="Offline synthetic one-use approval states.")
    parser.add_argument("--all", action="store_true",
                        help="Show names of every fictional case (no secret handles).")
    parser.add_argument("--json", action="store_true",
                        help="Print one structured JSON report to stdout.")
    return parser


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    report = audit_mock_leases()
    if args.json:
        emit(json.dumps(report, indent=2))
        return 0
    emit(f"[H12] SIMULATION ONLY: {report['matched']}/{report['total']} "
         "mock state-machine expectations met.")
    emit("[H12] No real terminal provenance, tool execution or authorization.")
    if args.all:
        for item in report["cases"]:
            emit(f"  {item['case']}: {'OK' if item['expected_behavior_met'] else 'REVIEW'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
