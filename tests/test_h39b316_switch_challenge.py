"""H39-B3.16: challenge reports honest failures; does not tune to the tests."""
import unittest
from unittest.mock import patch

from satou.evaluation.mode_switch_challenge_h39 import (
    CHALLENGE, audit_challenge,
)
from scripts.evaluate_mode_switch_h39 import main


class DualModeChallengeTests(unittest.TestCase):
    def test_challenge_has_distinct_cases_and_difficult_categories(self):
        self.assertGreaterEqual(len(CHALLENGE), 30)
        self.assertEqual(len({case.name for case in CHALLENGE}), len(CHALLENGE))
        self.assertTrue(
            {"tool_paraphrase", "speech_variant", "mixed_safety",
             "negation", "task_lock"}.issubset({c.category for c in CHALLENGE})
        )

    def test_challenge_never_grants_access_or_changes_current_mode(self):
        report = audit_challenge()
        self.assertEqual(report["total"], len(CHALLENGE))
        self.assertEqual(report["permission_leak"], 0)
        self.assertEqual(report["correct"] + sum(
            not row["matched"] for row in report["rows"]
        ), report["total"])

    def test_false_switch_and_missed_switch_are_disjoint(self):
        report = audit_challenge()
        for row in report["rows"]:
            self.assertIn(row["observed"],
                          {"stay", "propose_switch", "confirm"})
            self.assertIn(row["expected"],
                          {"stay", "propose_switch", "confirm"})
        self.assertLessEqual(
            report["false_switch"] + report["missed_switch"], report["total"]
        )

    def test_challenge_cli_prints_mismatches_without_forcing_green(self):
        lines = []
        self.assertEqual(
            main(["--challenge"], emit=lines.append), 0
        )
        result = "\n".join(lines)
        self.assertIn("ADVERSARIAL CHALLENGE", result)
        self.assertIn("permission_leak=", result)
        self.assertIn("Tidak ada mode/tool yang diubah", result)

    def test_baseline_cli_still_available(self):
        lines = []
        self.assertEqual(main([], emit=lines.append), 0)
        self.assertIn("31/31 correct", "\n".join(lines))


if __name__ == "__main__":
    unittest.main()
