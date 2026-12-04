"""H39-B3.17: shadow triage is non-actuating and cannot escalate switching."""
import unittest

from satou.core.mode_intent_triage_h39 import ShadowTriage, review_mode_intent
from satou.evaluation.mode_switch_triage_h39 import compare_baseline, compare_triage
from scripts.evaluate_mode_switch_triage_h39 import main


class ShadowIntentTriageTests(unittest.TestCase):
    def test_all_cases_never_grant_permissions_or_new_switch(self):
        for report in (compare_baseline(), compare_triage()):
            self.assertEqual(report["permission_leak"], 0)
            self.assertEqual(report["new_switch"], 0)
            self.assertEqual(report["total"], len(report["rows"]))

    def test_observed_misses_are_not_hidden(self):
        report = compare_triage()
        self.assertGreater(report["total"], 30)
        self.assertGreater(report["missed_switch"], 0)
        self.assertIn("unexpected_confirm", report)
        self.assertIn("missed_confirmation", report)

    def test_unseen_browser_request_is_review_only(self):
        review = review_mode_intent("Tolong buka Chrome.")
        self.assertEqual(review.baseline.decision, "stay")
        self.assertEqual(review.triage_decision, "confirm")
        self.assertFalse(review.permission_granted)

    def test_baseline_mode_proposal_is_not_modified(self):
        review = review_mode_intent("Pindah ke Assistant Mode.")
        self.assertEqual(review.baseline.decision, "propose_switch")
        self.assertEqual(review.triage_decision, "propose_switch")

    def test_narrative_quote_and_negation_remain_stay(self):
        for sentence in (
            "Aku sedang belajar Python.",
            'Dia bilang "buka VS Code"',
            "Jangan buka VS Code",
            "Kalau nanti buka VS Code, bisa?",
            "Temanku menyuruhku buka VS Code.",
        ):
            with self.subTest(sentence=sentence):
                self.assertEqual(review_mode_intent(sentence).triage_decision,
                                 "stay")

    def test_manual_setting_remains_authoritative(self):
        review = review_mode_intent("Tolong buka Chrome.", policy="manual")
        self.assertEqual(review.triage_decision, "stay")

    def test_cannot_construct_unauthorized_escalation(self):
        baseline = review_mode_intent("Aku sedang belajar Python.").baseline
        with self.assertRaises(ValueError):
            ShadowTriage(baseline, "propose_switch", "incorrect_escalation")
        with self.assertRaises(ValueError):
            ShadowTriage(baseline, "confirm", "incorrect_permission",
                         permission_granted=True)

    def test_cli_diagnostic_output(self):
        lines = []
        self.assertEqual(main(["--details"], emit=lines.append), 0)
        self.assertIn("missed_switch=", "\n".join(lines))
        self.assertIn("no LLM", "\n".join(lines))
        lines = []
        self.assertEqual(main(["--baseline"], emit=lines.append), 0)
        self.assertIn("baseline:", "\n".join(lines))


if __name__ == "__main__":
    unittest.main()
