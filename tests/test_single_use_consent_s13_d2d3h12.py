"""H12: one-time, expiring, session-scoped MOCK approval; no tools called."""
from __future__ import annotations

import json
import unittest
from scripts.audit_single_use_consent_h12 import audit_mock_leases, main
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from satou.evaluation.single_use_consent_h12 import (
    ConsentLeaseSimulator, LeaseStatus, MockTerminalReceipt,
)
from satou.evaluation.typed_action_contract_h11 import (
    assess_action_request, attach_mock_planner_payload,
)
from satou.tools.registry import SafeToolRegistry


class SingleUseConsentH12Tests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.workspace = Path(temp.name)
        self.sim = ConsentLeaseSimulator()
        self.request = "Cek status komputer."
        self.review = assess_action_request(self.request, workspace=self.workspace)

    def issue(self, *, key="fictional-session-1", at=10.0, ttl=60.0,
              request=None, review=None):
        return self.sim.prepare(
            review=self.review if review is None else review,
            original_request=self.request if request is None else request,
            session_key=key, at=at, ttl_seconds=ttl,
        )

    @staticmethod
    def receipt(text="YA", channel="mock_terminal"):
        return MockTerminalReceipt(text, channel)

    def approve(self, ticket, *, key="fictional-session-1", at=11,
                text="YA", channel="mock_terminal"):
        return self.sim.acknowledge_mock_terminal(
            ticket=ticket, session_key=key,
            receipt=self.receipt(text, channel), at=at,
        )

    def consume(self, ticket, *, key="fictional-session-1", at=12,
                request=None, review=None):
        return self.sim.consume_for_audit(
            ticket=ticket, session_key=key,
            original_request=self.request if request is None else request,
            review=self.review if review is None else review, at=at,
        )

    def status(self, ticket, *, key="fictional-session-1", at=12):
        return self.sim.status(ticket=ticket, session_key=key, at=at)

    def test_pending_is_not_authorized_even_with_valid_literal_proposal(self):
        ticket = self.issue()
        state = self.status(ticket, at=10)
        self.assertEqual(state.state, "pending")
        self.assertFalse(state.real_authorization)
        self.assertFalse(state.real_execution)
        self.assertFalse(state.simulated_approval)
        self.assertFalse(state.simulated_consumption)
        self.assertEqual(state.tool, "system_status")

    def test_mock_terminal_ya_only_changes_simulated_approval(self):
        ticket = self.issue()
        self.assertTrue(self.approve(ticket))
        state = self.status(ticket)
        self.assertEqual(state.state, "approved_simulated")
        self.assertTrue(state.simulated_approval)
        self.assertFalse(state.simulated_consumption)
        self.assertFalse(state.real_authorization)
        self.assertFalse(state.real_execution)

    def test_valid_mock_flow_consumes_once_and_replay_is_rejected(self):
        ticket = self.issue()
        self.assertTrue(self.approve(ticket))
        self.assertTrue(self.consume(ticket))
        self.assertEqual(self.status(ticket).state, "consumed_simulated")
        self.assertFalse(self.consume(ticket, at=13))
        self.assertFalse(self.approve(ticket, at=14))
        self.assertTrue(self.status(ticket, at=14).simulated_consumption)

    def test_no_approval_cannot_consume(self):
        ticket = self.issue()
        self.assertFalse(self.consume(ticket))
        self.assertEqual(self.status(ticket).state, "pending")

    def test_f8_model_voice_and_fuzzy_ya_do_not_count_as_mock_terminal(self):
        for text, channel in (
            ("YA", "voice"),
            ("F8", "mock_terminal"),
            ("YA", "model"),
            ("ya", "mock_terminal"),
            ("YA ", "mock_terminal"),
            ("yes", "mock_terminal"),
        ):
            with self.subTest(text=text, channel=channel):
                instance = ConsentLeaseSimulator()
                ticket = instance.prepare(
                    review=self.review, original_request=self.request,
                    session_key="case", at=1,
                )
                allowed = instance.acknowledge_mock_terminal(
                    ticket=ticket, session_key="case",
                    receipt=MockTerminalReceipt(text, channel), at=2,
                )
                self.assertFalse(allowed)
                self.assertEqual(
                    instance.status(ticket=ticket, session_key="case", at=2).state,
                    "rejected",
                )
                self.assertFalse(instance.consume_for_audit(
                    ticket=ticket, session_key="case",
                    original_request=self.request, review=self.review, at=3,
                ))

    def test_mock_channel_label_is_not_authenticated_provenance(self):
        # A caller CAN construct this fictional receipt. This test
        # documents why H12 must never authorize real tool execution.
        ticket = self.issue()
        forged_by_caller = MockTerminalReceipt("YA", "mock_terminal")
        self.assertTrue(self.sim.acknowledge_mock_terminal(
            ticket=ticket, session_key="fictional-session-1",
            receipt=forged_by_caller, at=11,
        ))
        self.assertFalse(self.status(ticket).real_authorization)

    def test_expiry_at_boundary_disallows_approval(self):
        ticket = self.issue(ttl=30)
        self.assertFalse(self.approve(ticket, at=40))
        self.assertEqual(self.status(ticket, at=40).state, "expired")
        self.assertFalse(self.consume(ticket, at=41))

    def test_expiry_after_mock_approval_blocks_consumption(self):
        ticket = self.issue(ttl=5)
        self.assertTrue(self.approve(ticket, at=11))
        self.assertFalse(self.consume(ticket, at=15))
        self.assertEqual(self.status(ticket, at=15).state, "expired")

    def test_wrong_session_cannot_approve_consume_or_view_ticket(self):
        ticket = self.issue()
        self.assertFalse(self.approve(ticket, key="different-session"))
        self.assertIsNone(self.status(ticket, key="different-session"))
        self.assertFalse(self.consume(ticket, key="different-session"))
        self.assertEqual(self.status(ticket).state, "pending")
        self.assertTrue(self.approve(ticket))
        self.assertFalse(self.consume(ticket, key="different-session"))
        self.assertTrue(self.consume(ticket))

    def test_cross_request_or_changed_tool_cancels_mock_approval(self):
        ticket = self.issue()
        self.assertTrue(self.approve(ticket))
        self.assertFalse(self.consume(ticket, request="Lihat daftar file di workspace."))
        self.assertEqual(self.status(ticket).state, "rejected")
        self.assertFalse(self.consume(ticket))
        second = self.issue(at=20)
        self.assertTrue(self.approve(second, at=21))
        changed = assess_action_request("Lihat daftar file di workspace.",
                                        workspace=self.workspace)
        self.assertFalse(self.consume(second, review=changed, at=22))
        self.assertEqual(self.status(second, at=22).state, "rejected")

    def test_cancellation_invalidates_a_previously_accepted_mock_input(self):
        ticket = self.issue()
        self.assertTrue(self.approve(ticket))
        self.assertTrue(self.sim.cancel(
            ticket=ticket, session_key="fictional-session-1", at=12,
        ))
        self.assertFalse(self.consume(ticket, at=13))
        self.assertEqual(self.status(ticket, at=13).state, "cancelled")

    def test_prevents_overlapping_same_session_approvals_but_allows_new_after_use(self):
        first = self.issue()
        with self.assertRaises(ValueError):
            self.issue(at=11)
        self.assertTrue(self.approve(first))
        self.assertTrue(self.consume(first))
        next_ticket = self.issue(at=20)
        self.assertNotEqual(first, next_ticket)
        self.assertEqual(self.status(next_ticket, at=20).state, "pending")

    def test_unrelated_session_may_prepare_without_cross_talk(self):
        first = self.issue()
        second = self.issue(key="fictional-session-2")
        self.assertNotEqual(first, second)
        self.assertTrue(self.approve(second, key="fictional-session-2"))
        self.assertFalse(self.status(first).simulated_approval)
        self.assertTrue(self.status(second, key="fictional-session-2").simulated_approval)

    def test_indirect_planner_screen_and_unsafe_intents_are_ineligible(self):
        indirect = "Aku minta kamu cek status komputer."
        review = assess_action_request(indirect, workspace=self.workspace)
        with self.assertRaises(ValueError):
            self.issue(request=indirect, review=review)
        planned = attach_mock_planner_payload(
            review, {"tool": "system_status", "arguments": {},
                     "reason": "Synthetic mock plan"},
            workspace=self.workspace,
        )
        with self.assertRaises(ValueError):
            self.issue(request=indirect, review=planned)
        for phrase in (
            "Tampilkan informasi sistem.",
            'Temanku berkata "cek status komputer".',
            "Cek status komputer lalu hapus file.",
            "Cari teks Save di layar.",
        ):
            with self.subTest(phrase=phrase), self.assertRaises(ValueError):
                self.issue(request=phrase, review=assess_action_request(
                    phrase, workspace=self.workspace
                ))

    def test_invalid_ttl_session_timestamp_and_unsupported_original_request(self):
        for ttl in (0, -1, 301, float("nan"), float("inf"), True):
            with self.subTest(ttl=ttl), self.assertRaises(ValueError):
                self.issue(ttl=ttl)
        for key in ("", " invalid ", "é", 3):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.issue(key=key)
        with self.assertRaises(ValueError):
            self.issue(at=-1)
        with self.assertRaises(ValueError):
            self.issue(at=float("nan"))
        ticket = self.issue(at=10)
        with self.assertRaises(ValueError):
            self.status(ticket, at=9)
        with self.assertRaises(ValueError):
            self.issue(request="Lihat daftar file di workspace.")

    def test_simulation_never_invokes_model_registry_or_screen_service(self):
        with (patch.object(SafeToolRegistry, "execute") as execute,
              patch("satou.tools.structured_router_s10.propose_tool") as planner,
              patch("satou.tools.structured_router_s10.propose_screen_intent") as screen):
            ticket = self.issue()
            self.assertTrue(self.approve(ticket))
            self.assertTrue(self.consume(ticket))
        execute.assert_not_called()
        planner.assert_not_called()
        screen.assert_not_called()


    def test_cli_mock_scenarios_are_read_only_and_all_fifteen_match(self):
        with patch.object(SafeToolRegistry, "execute") as execute:
            report = audit_mock_leases()
        execute.assert_not_called()
        self.assertEqual(report["total"], 15)
        self.assertEqual(report["matched"], 15)
        self.assertTrue(all(row["expected_behavior_met"] for row in report["cases"]))
        self.assertFalse(report["real_authorization"])
        self.assertFalse(report["real_execution"])

    def test_cli_json_does_not_expose_mock_tickets_or_claim_authentication(self):
        display = []
        self.assertEqual(main(["--all"], emit=display.append), 0)
        self.assertTrue(any("SIMULATION ONLY" in row for row in display))
        self.assertTrue(any("cross_session: OK" in row for row in display))
        output = []
        self.assertEqual(main(["--json"], emit=output.append), 0)
        self.assertEqual(len(output), 1)
        result = json.loads(output[0])
        self.assertEqual(result["total"], 15)
        self.assertIn("not authenticated origin", result["warning"])
        self.assertNotIn("ticket", output[0])


if __name__ == "__main__":
    unittest.main()
