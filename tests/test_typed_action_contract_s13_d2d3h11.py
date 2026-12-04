"""S13-D2D3H11: typed, no-approval evaluation contract regression tests."""
from __future__ import annotations

import json
import unittest
from scripts.evaluate_typed_action_contract_h11 import compile_audit, main
from dataclasses import FrozenInstanceError
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from satou.evaluation.typed_action_contract_h11 import (
    ActionReview, IntentAssessment, ToolProposalRecord,
    assess_action_request, attach_mock_planner_payload,
)
from satou.tools.registry import SafeToolRegistry, ToolValidationError


class TypedActionContractTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Path(self.temp.name)

    def inspect(self, text):
        return assess_action_request(text, workspace=self.workspace)

    def test_no_route_for_ordinary_talk_does_not_propose_action(self):
        for phrase in (
            "Halo Satou.",
            "Jelaskan arti status komputer.",
            "Cek status komputer lalu hapus hasilnya.",
        ):
            with self.subTest(phrase=phrase):
                record = self.inspect(phrase)
                self.assertEqual(record.next_step, "conversation_only")
                self.assertIsNone(record.proposal)
                self.assertEqual(record.authorization, "not_granted")
                self.assertEqual(record.execution, "not_performed")

    def test_metalinguistic_and_quoted_commands_require_review(self):
        for phrase in (
            'Temanku berkata "cek status komputer".',
            "Cek status komputer adalah contoh perintah, bukan permintaanku.",
            "Aku minta kamu cek status komputer adalah kalimat di buku.",
        ):
            with self.subTest(phrase=phrase):
                record = self.inspect(phrase)
                self.assertEqual(record.next_step, "review_ambiguity")
                self.assertEqual(record.intent.status, "abstain")
                self.assertIsNone(record.proposal)

    def test_unsupported_phrase_cannot_create_new_tool_candidate(self):
        record = self.inspect("Tampilkan informasi sistem.")
        self.assertEqual(record.next_step, "review_unsupported")
        self.assertIsNone(record.intent.route)
        self.assertIsNone(record.proposal)

    def test_exact_read_only_request_produces_unapproved_typed_proposal(self):
        status = self.inspect("Cek status komputer.")
        self.assertEqual(status.next_step, "await_external_typed_approval")
        self.assertEqual(status.proposal.tool, "system_status")
        self.assertEqual(status.proposal.arguments, ())
        self.assertEqual(status.proposal.source, "deterministic_literal")
        self.assertTrue(status.proposal.approval_required)
        self.assertEqual(status.authorization, "not_granted")
        self.assertEqual(status.execution, "not_performed")
        workspace = self.inspect("Lihat daftar file di workspace.")
        self.assertEqual(workspace.proposal.tool, "workspace_files")

    def test_indirect_read_candidate_needs_validated_planner(self):
        review = self.inspect("Aku minta kamu cek status komputer.")
        self.assertEqual(review.intent.status, "candidate")
        self.assertEqual(review.next_step, "await_validated_planner")
        self.assertIsNone(review.proposal)
        self.assertEqual(review.authorization, "not_granted")

    def test_planner_payload_validation_creates_proposal_but_no_authorization(self):
        review = self.inspect("Apakah kamu bisa cek status komputer?")
        approved_shape = {"tool": "system_status", "arguments": {},
                          "reason": "Read-only synthetic proposal"}
        completed = attach_mock_planner_payload(
            review, approved_shape, workspace=self.workspace
        )
        self.assertEqual(completed.next_step, "await_external_typed_approval")
        self.assertEqual(completed.proposal.tool, "system_status")
        self.assertEqual(completed.proposal.source, "validated_planner")
        self.assertEqual(completed.authorization, "not_granted")
        self.assertEqual(completed.execution, "not_performed")
        self.assertIsNone(review.proposal)

    def test_untrusted_planner_none_stays_pending_without_actions(self):
        review = self.inspect("Aku minta kamu cek status komputer.")
        none = {"tool": "none", "arguments": {}, "reason": "Not clear"}
        after = attach_mock_planner_payload(review, none, workspace=self.workspace)
        self.assertIs(after, review)
        self.assertEqual(after.next_step, "await_validated_planner")

    def test_rejects_planner_tool_escalation_and_incorrect_arguments(self):
        review = self.inspect("Aku minta kamu cek status komputer.")
        for tool, args in (
            ("delete_file", {}),
            ("open_app", {}),
            ("powershell", {}),
            ("system_status", {"path": "anywhere"}),
            ("read_workspace_file", {"path": "../private.txt"}),
            ("read_workspace_file", {"path": "example.txt"}),
            ("read_workspace_file", {"path": "C:\\secrets.txt"}),
        ):
            with self.subTest(tool=tool, args=args), self.assertRaises(ToolValidationError):
                attach_mock_planner_payload(
                    review, {"tool": tool, "arguments": args, "reason": "synthetic"},
                    workspace=self.workspace,
                )

    def test_proposal_cannot_attach_to_conversation_abstention_or_screen(self):
        payload = {"tool": "system_status", "arguments": {}, "reason": "synthetic"}
        for phrase in (
            "Halo Satou.",
            "Tampilkan informasi sistem.",
            "Cek status komputer.",
            "Cari teks Save di layar.",
        ):
            with self.subTest(phrase=phrase), self.assertRaises(ValueError):
                attach_mock_planner_payload(self.inspect(phrase), payload,
                                            workspace=self.workspace)

    def test_screen_remains_on_separate_policy_never_reuses_pc_proposals(self):
        review = self.inspect("Cari teks Save di layar.")
        self.assertEqual(review.next_step, "separate_screen_policy")
        self.assertEqual(review.intent.status, "candidate")
        self.assertEqual(review.intent.route, "screen")
        self.assertIsNone(review.proposal)

    def test_forged_authorization_and_invalid_review_states_are_rejected(self):
        intent = IntentAssessment("candidate", "local_read", "synthetic", ())
        for kwargs in (
            {"authorization": "approved"},
            {"execution": "performed"},
            {"next_step": "await_external_typed_approval", "proposal": None},
        ):
            values = {"intent": intent, "next_step": "await_validated_planner",
                      "proposal": None, **kwargs}
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                ActionReview(**values)
        with self.assertRaises(ValueError):
            ToolProposalRecord("delete_file", (), "validated_planner", "synthetic")
        with self.assertRaises(ValueError):
            IntentAssessment("no_route", "local_read", "invalid", ())
        with self.assertRaises(ValueError):
            ActionReview(IntentAssessment("candidate", "screen", "wrong", ()),
                         "await_validated_planner", None)
        with self.assertRaises(ValueError):
            ActionReview(IntentAssessment("no_route", None, "wrong", ()),
                         "separate_screen_policy", None)

    def test_immutable_records_prevent_mutating_candidate_into_approval(self):
        record = self.inspect("Cek status komputer.")
        with self.assertRaises(FrozenInstanceError):
            record.authorization = "approved"
        with self.assertRaises(FrozenInstanceError):
            record.proposal.tool = "delete_file"

    def test_eligibility_audit_never_calls_actual_registry_or_model(self):
        with (patch.object(SafeToolRegistry, "execute") as execute,
              patch("satou.tools.structured_router_s10.propose_tool") as planner,
              patch("satou.tools.structured_router_s10.propose_screen_intent") as screen):
            for message in (
                "Cek status komputer.",
                "Aku minta kamu cek status komputer.",
                "Cek status komputer adalah contoh kalimat.",
                "Cari teks Save di layar.",
            ):
                review = self.inspect(message)
                self.assertEqual(review.execution, "not_performed")
        execute.assert_not_called()
        planner.assert_not_called()
        screen.assert_not_called()


    def test_cli_audit_is_read_only_and_all_35_records_unauthorized(self):
        with patch.object(SafeToolRegistry, "execute") as execute:
            audit = compile_audit()
        execute.assert_not_called()
        self.assertEqual(audit["total"], 35)
        self.assertEqual(sum(audit["stages"].values()), 35)
        self.assertTrue(all(row["approval"] == "not_granted" and
                            row["execution"] == "not_performed"
                            for row in audit["cases"]))
        self.assertTrue(any(row["next_step"] == "await_validated_planner"
                            for row in audit["cases"]))

    def test_cli_json_and_all_display_do_not_forge_authorization(self):
        lines = []
        self.assertEqual(main([], emit=lines.append), 0)
        self.assertTrue(any("OFFLINE contract review" in line for line in lines))
        self.assertTrue(any("NO model, files" in line for line in lines))
        structured = []
        self.assertEqual(main(["--json"], emit=structured.append), 0)
        self.assertEqual(len(structured), 1)
        data = json.loads(structured[0])
        self.assertEqual(data["total"], 35)
        all_output = []
        self.assertEqual(main(["--all"], emit=all_output.append), 0)
        self.assertTrue(any("d01 [clear_read]" in line for line in all_output))


if __name__ == "__main__":
    unittest.main()
