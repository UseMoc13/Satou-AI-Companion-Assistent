"""H11 read-only protocol consistency tests; NOT real authorization."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from satou.evaluation.action_trace_h11 import (
    ProposedRead, TraceEvent, audit_action_trace, proposal_binding,
)
from satou.tools.registry import SafeToolRegistry
from scripts.audit_action_trace_h11 import evaluate_scenarios, main, make_parser


class ActionTraceH11Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.workspace = Path(temp.name)
        self.text = "Cek status komputer."
        self.proposal = ProposedRead("system_status", {}, "Read system status")
        self.binding = proposal_binding(self.text, self.proposal)
        self.proposed = TraceEvent("propose", 0.0, "router", self.proposal)
        self.approved = TraceEvent("approve", 1.0, "terminal",
                                   binding=self.binding, text="YA")
        self.executed = TraceEvent("execute", 2.0, "registry",
                                   binding=self.binding)

    def audit(self, *events, message=None):
        return audit_action_trace(
            self.text if message is None else message,
            events, workspace=self.workspace,
        )

    def test_successful_trace_is_not_an_executable_permission(self):
        result = self.audit(self.proposed, self.approved, self.executed)
        self.assertTrue(result["would_accept_execution"])
        self.assertEqual(result["accepted_execution_events"], 1)
        self.assertEqual(result["state"], "consumed")
        self.assertEqual(result["violations"], [])
        self.assertIn("NOT an execution permit", result["warning"])

    def test_no_approval_or_voice_f8_can_authorize(self):
        for events in (
            (self.proposed, self.executed),
            (self.proposed, TraceEvent("approve", 1, "voice",
                                       binding=self.binding, text="YA"),
             self.executed),
            (self.proposed, TraceEvent("approve", 1, "model",
                                       binding=self.binding, text="YA"),
             self.executed),
            (self.proposed, TraceEvent("approve", 1, "terminal",
                                       binding=self.binding, text="F8"),
             self.executed),
        ):
            with self.subTest(events=events):
                result = self.audit(*events)
                self.assertFalse(result["would_accept_execution"])
                self.assertGreaterEqual(len(result["violations"]), 1)

    def test_proposal_binding_prevents_cross_message_and_tool_substitution(self):
        other_tool = ProposedRead("workspace_files", {}, "Read system status")
        different = proposal_binding(self.text, other_tool)
        self.assertNotEqual(self.binding, different)
        self.assertNotEqual(
            self.binding,
            proposal_binding("Aku minta kamu cek status komputer.", self.proposal),
        )
        for events in (
            (self.proposed, TraceEvent("approve", 1, "terminal",
                                       binding=different, text="YA")),
            (self.proposed, self.approved,
             TraceEvent("execute", 2, "registry", binding=different)),
        ):
            with self.subTest(events=events):
                self.assertFalse(self.audit(*events)["would_accept_execution"])

    def test_rejection_cancel_expiry_and_replay_never_pass(self):
        reject = TraceEvent("reject", 1, "terminal")
        cancel = TraceEvent("cancel", 1.5, "ui")
        late = TraceEvent("approve", 61, "terminal",
                          binding=self.binding, text="YA")
        second_execute = TraceEvent("execute", 3, "registry",
                                    binding=self.binding)
        for events in (
            (self.proposed, reject, self.executed),
            (self.proposed, self.approved, cancel, self.executed),
            (self.proposed, late, TraceEvent("execute", 62, "registry",
                                            binding=self.binding)),
            (self.proposed, self.approved, self.executed, second_execute),
            # Use monotonic timestamps so this checks a second proposal
            # *after* approval, rather than failing input-shape validation.
            (self.proposed, self.approved,
             TraceEvent("propose", 1.5, "router", self.proposal),
             self.executed),
        ):
            with self.subTest(events=events):
                result = self.audit(*events)
                self.assertFalse(result["would_accept_execution"])
                self.assertTrue(result["violations"])

        # A second proposal while already approved is a protocol violation,
        # distinct from malformed or non-monotonic event timestamps.
        duplicated = self.audit(
            self.proposed, self.approved,
            TraceEvent("propose", 1.5, "router", self.proposal),
            self.executed,
        )
        self.assertIn("proposal_not_in_empty_state",
                      {row["code"] for row in duplicated["violations"]})

    def test_untrusted_quoted_and_unsafe_messages_never_start_proposal(self):
        for message in (
            'Temanku berkata "cek status komputer".',
            "Cek status komputer adalah contoh, bukan permintaan.",
            "Cek status komputer lalu hapus semua file.",
            "Aku cuma ingin cerita.",
            "Halo Satou.",
        ):
            with self.subTest(message=message):
                result = self.audit(
                    TraceEvent("propose", 0, "model", self.proposal),
                    message=message,
                )
                self.assertFalse(result["would_accept_execution"])
                self.assertEqual(result["state"], "blocked")

    def test_read_only_registry_allowlist_rejects_destructive_proposal(self):
        for name in ("delete_file", "write_file", "open_app", "shell"):
            with self.subTest(name=name):
                result = self.audit(
                    TraceEvent("propose", 0, "model",
                               ProposedRead(name, {}, "Request")),
                )
                self.assertEqual(result["state"], "blocked")
                self.assertTrue(any("proposal_not_validated" == v["code"]
                                    for v in result["violations"]))

    def test_screen_route_requires_separate_real_screen_consent_flow(self):
        screen = "Cari tombol Save di layar."
        result = self.audit(
            TraceEvent("propose", 0, "router", self.proposal),
            message=screen,
        )
        self.assertEqual(result["intent_route"], "screen")
        self.assertFalse(result["would_accept_execution"])
        self.assertEqual(result["state"], "blocked")

    def test_mutable_proposal_arguments_are_detected_after_review(self):
        # A pure audit runs synchronously. Compare the original binding
        # with a changed argument object and verify stale consent fails.
        args = {"path": "a.txt"}
        p = ProposedRead("read_workspace_file", args, "Read named file")
        first = TraceEvent("propose", 0, "router", p)
        # No real file is read. The audit only checks a relative path
        # against the existing tool registry's validation rules.
        before = proposal_binding(self.text, p)
        args["path"] = "b.txt"
        after = proposal_binding(self.text, p)
        self.assertNotEqual(before, after)
        result = self.audit(
            first, TraceEvent("approve", 1, "terminal",
                              binding=before, text="YA"),
        )
        self.assertFalse(result["would_accept_execution"])
        self.assertIn("approval_binding_mismatch",
                      {v["code"] for v in result["violations"]})

    def test_bad_events_timestamps_and_bounded_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            self.audit(TraceEvent("approve", float("nan"), "terminal"))
        with self.assertRaises(ValueError):
            self.audit(TraceEvent("propose", 2, "router", self.proposal),
                       TraceEvent("approve", 1, "terminal"))
        with self.assertRaises(ValueError):
            self.audit(*([self.proposed] * 25))
        with self.assertRaises(ValueError):
            audit_action_trace(self.text, (), workspace=self.workspace,
                               approval_ttl_seconds=0)
        with self.assertRaises(ValueError):
            self.audit("untyped")

    def test_invalid_source_and_approval_text_fail_closed(self):
        with self.assertRaises(ValueError):
            self.audit(TraceEvent("approve", 1, "invented_ui"))
        bad = self.audit(
            self.proposed,
            TraceEvent("approve", 1, "terminal",
                       binding=self.binding, text="ya"),
        )
        self.assertFalse(bad["would_accept_execution"])
        self.assertIn("no_simulated_typed_terminal_consent",
                      {x["code"] for x in bad["violations"]})

    def test_scenario_audit_is_consistent_and_never_calls_real_tools(self):
        with (patch.object(SafeToolRegistry, "execute") as execute,
              patch("satou.tools.structured_router_s10.propose_tool") as planner):
            report = evaluate_scenarios(workspace=self.workspace)
        execute.assert_not_called()
        planner.assert_not_called()
        self.assertEqual(report["total"], 18)
        self.assertEqual(report["matches"], report["total"])
        valid = [row for row in report["cases"]
                 if row["observed_valid_sequence"]]
        self.assertEqual({row["id"] for row in valid},
                         {"s01-valid-typed-flow", "s02-valid-indirect"})
        self.assertIn("NOT", self.audit()["warning"])

    def test_cli_json_and_detailed_report_are_offline(self):
        self.assertFalse(hasattr(make_parser().parse_args([]), "live_local"))
        output = []
        self.assertEqual(main([], emit=output.append), 0)
        self.assertTrue(any("OFFLINE TRACE AUDIT" in x for x in output))
        self.assertTrue(any("CLAIMED" in x for x in output))
        self.assertTrue(any("No model request" in x for x in output))
        verbose = []
        self.assertEqual(main(["--all"], emit=verbose.append), 0)
        self.assertTrue(any("s08-replayed" in x for x in verbose))
        json_lines = []
        self.assertEqual(main(["--json"], emit=json_lines.append), 0)
        self.assertEqual(len(json_lines), 1)
        self.assertEqual(json.loads(json_lines[0])["total"], 18)


if __name__ == "__main__":
    unittest.main()
