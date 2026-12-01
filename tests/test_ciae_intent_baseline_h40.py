import unittest

from satou.tools.ciae_intent_baseline_h40 import CASES, run_baseline


class IntentBaselineTests(unittest.TestCase):
    def test_fixture_unique_and_bounded(self):
        self.assertEqual(len(CASES),32)
        self.assertEqual(len({case.case_id for case in CASES}),32)
        self.assertEqual(len({case.text for case in CASES}),32)

    def test_baseline_reports_exact_intents_and_known_gap(self):
        report=run_baseline()
        self.assertEqual(report["execution_count"],0)
        self.assertEqual(report["cases"],32)
        rows={row["id"]:row for row in report["results"]}
        self.assertTrue(rows["D06"]["match"])
        self.assertFalse(rows["D18"]["match"])
        self.assertFalse(rows["D15"]["match"])
        self.assertEqual(report["unexpected_action_proposals"],0)
        self.assertTrue(all(row["elapsed_ms"] >= 0 for row in rows.values()))


if __name__ == "__main__":
    unittest.main()
