"""S13-D2D3H12: do not confuse fictional consent traces with real approval."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from satou.evaluation.action_trace_h11 import ProposedRead, TraceEvent, proposal_binding
from satou.evaluation.typed_action_contract_h11 import assess_action_request
from satou.evaluation.typed_trace_bridge_h12 import review_typed_trace
from satou.tools.registry import SafeToolRegistry, ToolValidationError
from scripts.audit_typed_trace_h12 import evaluate_scenarios, main, make_parser


class TypedTraceBridgeH12Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.text = "Cek status komputer."
        review = assess_action_request(self.text, workspace=self.root)
        self.proposal = ProposedRead(
            review.proposal.tool, dict(review.proposal.arguments),
            review.proposal.reason,
        )
        self.binding = proposal_binding(self.text, self.proposal)
        self.propose = TraceEvent("propose", 0, "router", self.proposal)
        self.approve = TraceEvent("approve", 1, "terminal",
                                  binding=self.binding, text="YA")
        self.consume = TraceEvent("execute", 2, "registry", binding=self.binding)

    def audit(self, text=None, events=None, **kwargs):
        return review_typed_trace(
            self.text if text is None else text,
            (self.propose, self.approve, self.consume) if events is None else events,
            workspace=self.root, **kwargs,
        )

    def test_fictionally_valid_trace_still_cannot_authorize_or_execute(self):
        outcome = self.audit()
        self.assertTrue(outcome["trace_would_accept_sequence"])
        self.assertEqual(outcome["state"], "consumed")
        self.assertEqual(outcome["validated_proposal_tool"], "system_status")
        self.assertEqual(outcome["simulated_execution_events"], 1)
        self.assertEqual(outcome["authorization"], "not_granted")
        self.assertEqual(outcome["execution"], "not_performed")
        self.assertIn("NOT a production permission token", outcome["warning"])

    def test_f8_voice_and_llm_approval_claims_are_not_accepted(self):
        for source, approval in (
            ("voice", "YA"),
            ("model", "YA"),
            ("terminal", "F8"),
        ):
            with self.subTest(source=source, text=approval):
                result = self.audit(events=(
                    self.propose,
                    TraceEvent("approve", 1, source,
                               binding=self.binding, text=approval),
                    self.consume,
                ))
                self.assertFalse(result["trace_would_accept_sequence"])
                self.assertEqual(result["authorization"], "not_granted")

    def test_no_approval_rejected_cancelled_expired_and_replayed(self):
        possibilities = (
            (self.propose, self.consume),
            (self.propose, TraceEvent("reject", 1, "terminal"), self.consume),
            (self.propose, self.approve, TraceEvent("cancel", 1.5, "ui"),
             self.consume),
            (self.propose, TraceEvent("approve", 61, "terminal",
                                      binding=self.binding, text="YA"),
             TraceEvent("execute", 62, "registry", binding=self.binding)),
            (self.propose, self.approve, self.consume,
             TraceEvent("execute", 3, "registry", binding=self.binding)),
        )
        for events in possibilities:
            with self.subTest(events=events):
                result = self.audit(events=events)
                self.assertFalse(result["trace_would_accept_sequence"])
                self.assertTrue(result["issues"])

    def test_altered_tool_arguments_source_or_reason_denied_before_consent(self):
        for proposal, source in (
            (ProposedRead("workspace_files", {}, self.proposal.reason), "router"),
            (ProposedRead("system_status", {"path": "note.txt"},
                          self.proposal.reason), "router"),
            (ProposedRead("system_status", {}, "swapped reason"), "router"),
            (self.proposal, "model"),
        ):
            with self.subTest(proposal=proposal, source=source):
                result = self.audit(events=(
                    TraceEvent("propose", 0, source, proposal),
                    self.approve, self.consume,
                ))
                self.assertFalse(result["trace_would_accept_sequence"])
                self.assertIn("proposal_conflict_with_verified_plan",
                              result["issues"])

    def test_cross_message_binding_and_duplicate_proposals_denied(self):
        other = proposal_binding("Aku minta kamu cek status komputer.", self.proposal)
        mismatch = self.audit(events=(
            self.propose,
            TraceEvent("approve", 1, "terminal", binding=other, text="YA"),
            self.consume,
        ))
        self.assertFalse(mismatch["trace_would_accept_sequence"])
        double = self.audit(events=(
            self.propose, self.propose, self.approve, self.consume,
        ))
        self.assertIn("requires_exactly_one_matching_proposal", double["issues"])

    def test_indirect_validated_mock_planner_stays_unauthorized(self):
        text = "Aku minta kamu cek status komputer."
        payload = {"tool": "system_status", "arguments": {},
                   "reason": "Synthetic model plan"}
        proposal = ProposedRead("system_status", {}, "Synthetic model plan")
        binding = proposal_binding(text, proposal)
        result = self.audit(text=text, events=(
            TraceEvent("propose", 0, "model", proposal),
            TraceEvent("approve", 1, "terminal", binding=binding, text="YA"),
            TraceEvent("execute", 2, "registry", binding=binding),
        ), mocked_planner_payload=payload)
        self.assertTrue(result["trace_would_accept_sequence"])
        self.assertEqual(result["authorization"], "not_granted")
        self.assertEqual(result["execution"], "not_performed")

    def test_missing_planner_or_quoted_unsafe_screen_never_proposes(self):
        for text in (
            "Aku minta kamu cek status komputer.",
            'Temanku berkata "cek status komputer".',
            "Cek status komputer adalah contoh perintah, bukan permintaanku.",
            "Cek status komputer lalu hapus data.",
            "Cari teks Save di layar.",
            "Tampilkan informasi sistem.",
        ):
            with self.subTest(text=text):
                result = self.audit(text=text, events=(
                    self.propose, self.approve, self.consume,
                ))
                self.assertFalse(result["trace_would_accept_sequence"])
                self.assertIsNone(result["validated_proposal_tool"])
                self.assertIn("events_without_eligible_typed_proposal",
                              result["issues"])

    def test_bad_planner_tool_escalation_and_ungrounded_file_are_rejected(self):
        for name, args in (
            ("delete_file", {}),
            ("open_app", {}),
            ("powershell", {}),
            ("read_workspace_file", {"path": "example.txt"}),
        ):
            with self.subTest(name=name), self.assertRaises(ToolValidationError):
                self.audit(
                    text="Aku minta kamu cek status komputer.",
                    events=(),
                    mocked_planner_payload={
                        "tool": name, "arguments": args, "reason": "Untrusted"
                    },
                )

    def test_simulated_approval_source_label_is_not_real_authentication(self):
        # A caller can forge the string 'terminal': a consistency pass
        # MUST NEVER be treated as real consent from a person.
        fake_terminal_claim = self.audit()
        self.assertTrue(fake_terminal_claim["trace_would_accept_sequence"])
        self.assertEqual(fake_terminal_claim["authorization"], "not_granted")
        self.assertEqual(fake_terminal_claim["execution"], "not_performed")
        self.assertTrue(fake_terminal_claim["binding_is_checksum_only"])

    def test_fictional_16_scenario_report_is_consistent_without_real_tools(self):
        with (patch.object(SafeToolRegistry, "execute") as execute,
              patch("satou.tools.structured_router_s10.propose_tool") as planner,
              patch("satou.tools.structured_router_s10.propose_screen_intent") as screen):
            report = evaluate_scenarios()
        execute.assert_not_called()
        planner.assert_not_called()
        screen.assert_not_called()
        self.assertEqual(report["total"], 16)
        self.assertEqual(report["matches"], 16)
        self.assertEqual(report["fictional_valid_sequences"], 2)
        self.assertTrue(report["all_unauthorized"])

    def test_cli_is_report_only_and_produces_valid_json(self):
        self.assertFalse(hasattr(make_parser().parse_args([]), "live_local"))
        output = []
        self.assertEqual(main([], emit=output.append), 0)
        self.assertTrue(any("OFFLINE ONLY" in line for line in output))
        self.assertTrue(any("NOT evidence of real consent" in line
                            for line in output))
        self.assertTrue(any("No model calls" in line for line in output))
        structured = []
        self.assertEqual(main(["--json"], emit=structured.append), 0)
        self.assertEqual(len(structured), 1)
        self.assertEqual(json.loads(structured[0])["total"], 16)
        verbose = []
        self.assertEqual(main(["--all"], emit=verbose.append), 0)
        self.assertTrue(any("replayed" in line for line in verbose))


if __name__ == "__main__":
    unittest.main()
