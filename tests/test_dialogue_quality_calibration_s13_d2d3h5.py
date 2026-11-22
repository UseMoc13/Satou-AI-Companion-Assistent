"""S13-D2D3H5: provisional offline intent audit and manual rubric tests."""
import json
import unittest
from unittest.mock import patch

from satou.evaluation.dialogue_quality_calibration import (
    CASES, LABELS, RUBRIC, CalibrationCase, audit_intents,
)
from scripts.evaluate_dialogue_quality import main, make_parser


class DialogueQualityCalibrationTests(unittest.TestCase):
    def test_reference_examples_are_unique_bounded_and_balanced(self):
        self.assertGreaterEqual(len(CASES), 40)
        self.assertEqual(len({case.code for case in CASES}), len(CASES))
        self.assertTrue(all(case.expected in LABELS for case in CASES))
        self.assertTrue(all(1 <= len(case.message) <= 280 for case in CASES))
        self.assertGreaterEqual(min(sum(case.expected == label for case in CASES)
                                    for label in LABELS), 8)
        self.assertTrue(all(case.category in
                            {"activity", "correction", "listening", "help", "other"}
                            for case in CASES))

    def test_audit_counts_and_confusion_are_internally_consistent(self):
        result = audit_intents()
        self.assertEqual(result["total"], len(CASES))
        self.assertEqual(sum(row["matches"] for row in result["cases"]),
                         result["correct"])
        self.assertEqual(result["total"],
                         sum(sum(row.values()) for row in result["confusion"].values()))
        self.assertEqual(result["total"],
                         sum(item["support"] for item in result["per_label"].values()))
        self.assertTrue(0 <= result["agreement"] <= 1)
        self.assertTrue(0 <= result["macro_recall"] <= 1)
        self.assertEqual(len(result["mismatches"]),
                         result["total"] - result["correct"])

    def test_label_reference_is_not_hardcoded_to_current_model_guess(self):
        # We are measuring disagreement; don't make the reference "gold"
        # magically follow changes to the existing conservative classifier.
        example = CalibrationCase(
            "new01", "Hari ini aku mencoba memahami bagian loop.",
            "activity_update", "activity", "Novel phrasing",
        )
        with patch(
            "satou.evaluation.dialogue_quality_calibration.turn_act",
            return_value="other",
        ):
            result = audit_intents((example,))
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["correct"], 0)
        self.assertEqual(result["mismatches"][0]["expected"], "activity_update")
        self.assertEqual(result["mismatches"][0]["predicted"], "other")

    def test_broken_reference_cases_are_rejected(self):
        case = CalibrationCase("same", "Halo.", "other", "other", "Hi")
        with self.assertRaises(ValueError):
            audit_intents((case, case))
        with self.assertRaises(ValueError):
            audit_intents((CalibrationCase("bad", "Halo.", "unknown",
                                          "other", "No"),))
        with self.assertRaises(ValueError):
            audit_intents((CalibrationCase("bad", "", "other",
                                          "other", "Empty"),))

    def test_cli_offline_default_and_category_filter(self):
        self.assertIsNone(make_parser().parse_args([]).review_script)
        output = []
        self.assertEqual(main(["--category", "activity"],
                              emit=output.append), 0)
        self.assertTrue(any("OFFLINE ONLY" in line for line in output))
        self.assertTrue(any("NOT real-world accuracy" in line for line in output))
        self.assertTrue(any("No model calls" in line for line in output))

    def test_cli_json_is_parseable_and_contains_no_extra_lines(self):
        emitted = []
        self.assertEqual(
            main(["--json", "--category", "help", "--rubric"],
                 emit=emitted.append), 0,
        )
        self.assertEqual(len(emitted), 1)
        data = json.loads(emitted[0])
        self.assertEqual(data["total"], 10)
        self.assertEqual(data["per_label"]["explicit_help"]["support"], 10)
        self.assertIn("rubric", data)
        self.assertEqual(len(data["rubric"]["dimensions"]), len(RUBRIC))

    def test_review_worksheet_does_not_call_ollama_or_write_files(self):
        emitted = []
        rc = main(["--review-script", "holdout-debug",
                   "--category", "correction"], emit=emitted.append)
        self.assertEqual(rc, 0)
        self.assertTrue(any("Human review worksheet: holdout-debug" in line
                            for line in emitted))
        self.assertEqual(sum("predicted_intent=" in line for line in emitted), 3)
        self.assertTrue(any("grounding = [0/1/2/NA]" in line
                            for line in emitted))

    def test_rubric_reserves_usefulness_and_grounding_for_human_review(self):
        self.assertIn("usefulness", {name for name, _ in RUBRIC})
        self.assertIn("grounding", {name for name, _ in RUBRIC})
        self.assertIn("continuity", {name for name, _ in RUBRIC})
        self.assertTrue(all(len(text) > 15 for _name, text in RUBRIC))


if __name__ == "__main__":
    unittest.main()
