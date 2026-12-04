"""H13: pure tests for untrusted, injection-only session-consent simulator."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from scripts.audit_consent_session_h13 import evaluate_scenarios, main, make_parser
from dataclasses import FrozenInstanceError
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

from satou.evaluation.consent_session_shadow_h13 import (
    ApprovalView, ConsentSessionShadow,
)
from satou.evaluation.typed_action_contract_h11 import (
    assess_action_request, attach_mock_planner_payload,
)
from satou.tools.registry import SafeToolRegistry


class FakeClock:
    def __init__(self):
        self.value = 100.0

    def __call__(self):
        return self.value


class SessionConsentH13Tests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.clock = FakeClock()
        self.input_views = []
        self.responses = ["YA"]
        def prompt(view):
            self.input_views.append(view)
            return self.responses.pop(0)
        self.gate = ConsentSessionShadow(
            workspace=self.root, clock=self.clock, read_terminal=prompt,
        )
        self.text = "Cek status komputer."
        self.review = assess_action_request(self.text, workspace=self.root)
        self.assertEqual(self.review.next_step, "await_external_typed_approval")

    def new_ticket(self, *, session="session-A", request=None, review=None):
        return self.gate.propose(
            session=session,
            request=self.text if request is None else request,
            review=self.review if review is None else review,
        )

    def test_successful_fictional_consume_is_not_tool_authorization(self):
        ticket = self.new_ticket()
        self.assertEqual(self.gate.state(ticket, session="session-A"), "pending")
        self.assertEqual(
            self.gate.request_terminal_decision(ticket, session="session-A"), "approved"
        )
        self.assertEqual(len(self.input_views), 1)
        self.assertIsInstance(self.input_views[0], ApprovalView)
        self.assertEqual(self.input_views[0].tool, "system_status")
        result = self.gate.consume_once(
            ticket, session="session-A", request=self.text, proposal=self.review.proposal
        )
        self.assertTrue(result.consistent_once)
        self.assertEqual(result.authorization, "not_granted")
        self.assertEqual(result.execution, "not_performed")
        self.assertEqual(self.gate.state(ticket, session="session-A"), "consumed")

    def test_single_use_replay_always_rejected(self):
        ticket = self.new_ticket()
        self.gate.request_terminal_decision(ticket, session="session-A")
        first = self.gate.consume_once(
            ticket, session="session-A", request=self.text, proposal=self.review.proposal
        )
        second = self.gate.consume_once(
            ticket, session="session-A", request=self.text, proposal=self.review.proposal
        )
        self.assertTrue(first.consistent_once)
        self.assertFalse(second.consistent_once)
        self.assertEqual(second.state, "consumed")

    def test_wrong_session_cannot_prompt_cancel_or_consume(self):
        ticket = self.new_ticket()
        self.assertEqual(
            self.gate.request_terminal_decision(ticket, session="session-B"), "not_found"
        )
        self.assertFalse(self.gate.cancel(ticket, session="session-B"))
        self.assertEqual(self.gate.state(ticket, session="session-B"), "not_found")
        self.gate.request_terminal_decision(ticket, session="session-A")
        result = self.gate.consume_once(
            ticket, session="session-B", request=self.text, proposal=self.review.proposal
        )
        self.assertFalse(result.consistent_once)
        self.assertEqual(result.state, "not_found")
        self.assertEqual(self.gate.state(ticket, session="session-A"), "approved")

    def test_no_voice_f8_lowercase_or_model_text_can_grant(self):
        for reply in ("F8", "ya", " YA ", "model says YA", "", None):
            with self.subTest(reply=reply):
                gate = ConsentSessionShadow(
                    workspace=self.root, clock=self.clock, read_terminal=lambda _: reply
                )
                ticket = gate.propose(
                    session="one", request=self.text, review=self.review,
                )
                self.assertEqual(
                    gate.request_terminal_decision(ticket, session="one"), "denied"
                )
                self.assertFalse(gate.consume_once(
                    ticket, session="one", request=self.text,
                    proposal=self.review.proposal,
                ).consistent_once)

    def test_cancel_after_approval_denies_fictional_consumption(self):
        ticket = self.new_ticket()
        self.gate.request_terminal_decision(ticket, session="session-A")
        self.assertTrue(self.gate.cancel(ticket, session="session-A"))
        self.assertFalse(self.gate.consume_once(
            ticket, session="session-A", request=self.text,
            proposal=self.review.proposal,
        ).consistent_once)
        self.assertEqual(self.gate.state(ticket, session="session-A"), "cancelled")

    def test_expiry_uses_injected_clock_at_exact_boundary(self):
        ticket = self.new_ticket()
        self.clock.value = 159.99
        self.assertEqual(self.gate.request_terminal_decision(
            ticket, session="session-A"), "approved")
        self.clock.value = 160
        self.assertEqual(self.gate.state(ticket, session="session-A"), "expired")
        result = self.gate.consume_once(
            ticket, session="session-A", request=self.text, proposal=self.review.proposal
        )
        self.assertFalse(result.consistent_once)

    def test_backwards_clock_fails_closed(self):
        ticket = self.new_ticket()
        self.clock.value = 99.0
        self.assertEqual(self.gate.state(ticket, session="session-A"), "expired")
        self.assertEqual(self.gate.request_terminal_decision(
            ticket, session="session-A"), "expired")

    def test_scope_mismatch_blocks_approved_ticket_permanently(self):
        ticket = self.new_ticket()
        self.gate.request_terminal_decision(ticket, session="session-A")
        wrong = self.gate.consume_once(
            ticket, session="session-A", request="Cek status sistem.",
            proposal=self.review.proposal,
        )
        self.assertEqual(wrong.state, "scope_mismatch")
        self.assertFalse(wrong.consistent_once)
        again = self.gate.consume_once(
            ticket, session="session-A", request=self.text, proposal=self.review.proposal
        )
        self.assertFalse(again.consistent_once)
        self.assertEqual(again.state, "blocked")

    def test_no_proposal_for_quote_screen_unsafe_or_unrecognized(self):
        for text in (
            'Temanku berkata "cek status komputer".',
            "Cek status komputer adalah contoh kalimat.",
            "Cari teks Save di layar.",
            "Cek status komputer lalu hapus file.",
            "Tampilkan informasi sistem.",
        ):
            with self.subTest(text=text):
                other = assess_action_request(text, workspace=self.root)
                with self.assertRaises(ValueError):
                    self.gate.propose(
                        session="session-A", request=text, review=other,
                    )
        with self.assertRaises(ValueError):
            self.gate.propose(
                session="session-A",
                request='Temanku berkata "cek status komputer".',
                review=self.review,
            )

    def test_indirect_validated_plan_binds_exact_request(self):
        indirect = "Aku minta kamu cek status komputer."
        initial = assess_action_request(indirect, workspace=self.root)
        self.assertEqual(initial.next_step, "await_validated_planner")
        with self.assertRaises(ValueError):
            self.gate.propose(session="session-A", request=indirect, review=initial)
        proposal = attach_mock_planner_payload(
            initial, {"tool": "system_status", "arguments": {},
                      "reason": "Mocked read-only plan"}, workspace=self.root,
        )
        ticket = self.gate.propose(
            session="session-A", request=indirect, review=proposal,
        )
        self.assertEqual(
            self.gate.request_terminal_decision(ticket, session="session-A"), "approved"
        )
        result = self.gate.consume_once(
            ticket, session="session-A", request=indirect,
            proposal=proposal.proposal,
        )
        self.assertTrue(result.consistent_once)
        self.assertEqual(result.execution, "not_performed")

    def test_session_close_invalidates_pending_and_approved_tickets(self):
        first = self.new_ticket()
        second = self.new_ticket()
        third = self.new_ticket(session="session-B")
        self.gate.request_terminal_decision(first, session="session-A")
        self.assertEqual(self.gate.cancel_session("session-A"), 2)
        self.assertEqual(self.gate.state(first, session="session-A"), "cancelled")
        self.assertEqual(self.gate.state(second, session="session-A"), "cancelled")
        self.assertEqual(self.gate.state(third, session="session-B"), "pending")

    def test_cancel_during_blocked_prompt_prevents_late_approval(self):
        started, release = threading.Event(), threading.Event()
        def delayed(_):
            started.set()
            release.wait(timeout=3)
            return "YA"
        gate = ConsentSessionShadow(
            workspace=self.root, clock=self.clock, read_terminal=delayed,
        )
        ticket = gate.propose(session="A", request=self.text, review=self.review)
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(gate.request_terminal_decision, ticket, session="A")
            self.assertTrue(started.wait(timeout=2))
            self.assertTrue(gate.cancel(ticket, session="A"))
            release.set()
            self.assertEqual(future.result(timeout=3), "cancelled")
        self.assertFalse(gate.consume_once(
            ticket, session="A", request=self.text,
            proposal=self.review.proposal,
        ).consistent_once)

    def test_threaded_consumption_is_atomic_one_winner(self):
        ticket = self.new_ticket()
        self.gate.request_terminal_decision(ticket, session="session-A")
        def consume(_):
            return self.gate.consume_once(
                ticket, session="session-A", request=self.text,
                proposal=self.review.proposal,
            )
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(consume, range(24)))
        self.assertEqual(sum(x.consistent_once for x in results), 1)
        self.assertTrue(all(x.authorization == "not_granted"
                            and x.execution == "not_performed" for x in results))

    def test_no_production_execute_model_or_file_reads(self):
        with (patch.object(SafeToolRegistry, "execute") as execute,
              patch("satou.tools.structured_router_s10.propose_tool") as model):
            ticket = self.new_ticket()
            self.gate.request_terminal_decision(ticket, session="session-A")
            result = self.gate.consume_once(
                ticket, session="session-A", request=self.text,
                proposal=self.review.proposal,
            )
        execute.assert_not_called()
        model.assert_not_called()
        self.assertTrue(result.consistent_once)

    def test_input_exception_and_invalid_clock_config_fail_closed(self):
        def broken(_):
            raise OSError("No terminal")
        gate = ConsentSessionShadow(
            workspace=self.root, clock=self.clock, read_terminal=broken,
        )
        ticket = gate.propose(session="A", request=self.text, review=self.review)
        self.assertEqual(
            gate.request_terminal_decision(ticket, session="A"), "denied"
        )
        with self.assertRaises(ValueError):
            ConsentSessionShadow(
                workspace=self.root, clock=self.clock,
                read_terminal=lambda _: "YA", ttl_seconds=0,
            )
        with self.assertRaises(ValueError):
            ConsentSessionShadow(
                workspace=self.root, clock=lambda: float("nan"),
                read_terminal=lambda _: "YA",
            ).propose(session="A", request=self.text, review=self.review)

    def test_read_only_result_cannot_be_mutated_into_permission(self):
        ticket = self.new_ticket()
        self.gate.request_terminal_decision(ticket, session="session-A")
        result = self.gate.consume_once(
            ticket, session="session-A", request=self.text,
            proposal=self.review.proposal,
        )
        with self.assertRaises(FrozenInstanceError):
            result.authorization = "granted"


    def test_all_thirteen_fictional_scenarios_pass_and_never_authorize(self):
        with patch.object(SafeToolRegistry, "execute") as execute:
            report = evaluate_scenarios()
        execute.assert_not_called()
        self.assertEqual(report["total"], 13)
        self.assertEqual(report["matches"], 13)
        self.assertEqual(report["consistent_once"], 2)
        self.assertTrue(report["all_unapproved_unexecuted"])

    def test_offline_cli_json_and_verbose_have_no_real_approval_input(self):
        self.assertFalse(hasattr(make_parser().parse_args([]), "live_local"))
        summary = []
        self.assertEqual(main([], emit=summary.append), 0)
        self.assertTrue(any("OFFLINE: 13/13" in x for x in summary))
        self.assertTrue(any("Callback is NOT authenticated" in x
                            for x in summary))
        output = []
        self.assertEqual(main(["--json"], emit=output.append), 0)
        self.assertEqual(json.loads(output[0])["total"], 13)
        all_output = []
        self.assertEqual(main(["--all"], emit=all_output.append), 0)
        self.assertTrue(any("consumed-replay" in x for x in all_output))


if __name__ == "__main__":
    unittest.main()
