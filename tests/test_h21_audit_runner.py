"""Comparison accounting, synthetic input scope, and suite orchestration."""
from __future__ import annotations

import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.evaluation.intent_audit_h21 import (
    H20_FINGERPRINT, H20_FIXTURE, _compare, compare_challenge, compare_h20_synthetic,
    compare_historical,
)
from satou.evaluation.private_holdout_h18 import LABELS, LabeledTurn
from scripts.run_h14_validation import run_suite
from scripts.run_h21_validation import validate_h21


class IntentAuditRunnerTests(unittest.TestCase):
    def test_counts_include_read_recoveries_wrong_routes_and_suppression(self):
        rows = (
            ("r01", "Which files are in my workspace?", "read_request", "local_read"),
            ("r02", "Find the Save button.", "read_request", "local_read"),
            ("r03", "Check system status is a classroom exercise.", "command_mention", None),
        )
        report = _compare(rows)
        self.assertEqual(report["count"], 3)
        self.assertEqual(report["s10"]["missed_actions"], 1)
        self.assertEqual(report["h21"]["correct_actions"], 1)
        self.assertEqual(report["h21"]["wrong_actions"], 1)
        self.assertEqual(report["s10"]["unwanted_candidates"], 1)
        self.assertEqual(report["h21"]["correct_non_actions"], 1)
        self.assertEqual(report["by_label"]["read_request"]["h21"]["wrong_actions"], 1)
        self.assertEqual({row["id"] for row in report["diagnostics"]}, {"r01", "r02", "r03"})
        encoded = json.dumps(report)
        for _, text, _, _ in rows:
            self.assertNotIn(text, encoded)

    def test_historical_references_stay_separate(self):
        report = compare_historical()
        self.assertEqual({name: data["count"] for name, data in report.items()},
                         {"h8": 37, "h9": 53})

    def test_challenge_uses_six_labels_and_emits_id_only_diagnostics(self):
        report = compare_challenge()
        self.assertEqual(report["count"], 36)
        self.assertEqual(set(report["by_label"]), set(LABELS))
        for label in LABELS:
            self.assertEqual(sum(report["by_label"][label]["h21"].values()), 6)
        self.assertTrue(report["diagnostics"])
        for row in report["diagnostics"]:
            self.assertEqual(set(row), {"id", "label", "expected", "s10", "h21", "h21_reason"})

    def test_only_requested_pinned_h20_synthetic_rows_are_compared(self):
        rows = [
            LabeledTurn(f"synthetic_{label}_{i}", "Cek status sistem.", label, "typed", "id")
            for label in LABELS for i in range(20)
        ]
        with patch("satou.evaluation.intent_audit_h21.verify_private_holdout",
                   return_value=(rows, H20_FINGERPRINT + "0" * 52)) as verify:
            result = compare_h20_synthetic()
        verify.assert_called_once_with(H20_FIXTURE)
        self.assertEqual(result["fingerprint"], H20_FINGERPRINT)
        self.assertEqual(result["count"], 120)
        self.assertNotIn(rows[0].text, json.dumps(result))

    def test_wrong_fingerprint_rejected_before_scoring(self):
        with (
            patch("satou.evaluation.intent_audit_h21.verify_private_holdout",
                  return_value=([], "0" * 64)),
            patch("satou.evaluation.intent_audit_h21._compare") as score,
            self.assertRaises(ValueError),
        ):
            compare_h20_synthetic()
        score.assert_not_called()

    def test_optional_synthetic_fixture_is_never_loaded_by_default(self):
        with (
            patch("scripts.run_h21_validation.validate_h18", return_value={"passed": True}) as inherited,
            patch("scripts.run_h21_validation.compare_h20_synthetic") as synthetic,
        ):
            result = validate_h21(mode="full", deep=True)
        inherited.assert_called_once_with(mode="full", deep=True, timeout=240, focus="h21")
        synthetic.assert_not_called()
        self.assertEqual(result["h20_synthetic"]["status"], "not_requested")
        self.assertTrue(result["passed"])

    def test_explicitly_requested_missing_fixture_fails_offline_audit(self):
        with (
            patch("scripts.run_h21_validation.validate_h18", return_value={"passed": True}),
            patch("scripts.run_h21_validation.compare_h20_synthetic", side_effect=FileNotFoundError),
        ):
            result = validate_h21(h20_synthetic=True)
        self.assertFalse(result["passed"])
        self.assertEqual(result["h20_synthetic"]["status"], "error")

    def test_fast_and_full_each_spawn_one_test_process(self):
        fake = SimpleNamespace(stdout="", stderr="Ran 220 tests in 0.10s\nOK (skipped=2)\n", returncode=0)
        for mode, command_part in (("h21", "scripts.h21_one_process_tests"), ("full", "test_*.py")):
            with self.subTest(mode=mode), patch("scripts.run_h14_validation.subprocess.run",
                                                return_value=fake) as spawned:
                suite = run_suite(mode)
                spawned.assert_called_once()
                self.assertIn(command_part, spawned.call_args.args[0])
                self.assertEqual(suite["skipped"], 2)
                self.assertEqual(suite["status"], "ok")


if __name__ == "__main__":
    unittest.main()
