"""S13-D2D3H6: offline diagnostics; no production routing or tool calls."""
import json
import unittest

from satou.evaluation.dialogue_quality_calibration import audit_intents
from satou.evaluation.intent_boundary_audit import (
    BOUNDARY_SENTINELS, audit_boundaries, mismatch_kind,
)
from scripts.audit_dialogue_intent_boundaries import main, make_parser


class IntentBoundaryAuditTests(unittest.TestCase):
    def test_known_h5_baseline_is_preserved_without_new_classifier(self):
        # Freeze the observed H5 report, not a fabricated improved score.
        expected = audit_intents()
        result = audit_boundaries(audit=expected)
        self.assertEqual(result["total"], 46)
        self.assertEqual(result["matches"], 33)
        self.assertEqual(result["disagreements"], 13)
        self.assertEqual(result["matches"], expected["correct"])
        self.assertEqual(result["disagreements"],
                         len(expected["mismatches"]))

    def test_error_taxonomy_explains_all_13_disagreements(self):
        result = audit_boundaries()
        self.assertEqual(result["error_buckets"], {
            "listening_as_help": 2,
            "missed_activity": 3,
            "missed_correction": 3,
            "missed_explicit_help": 1,
            "missed_listening": 2,
            "nonhelp_as_help": 2,
        })
        self.assertEqual(sum(result["error_buckets"].values()), 13)
        self.assertEqual(result["predicted_help_not_reference_help"], 4)

    def test_all_action_sentinels_explicit_and_review_only(self):
        result = audit_boundaries()
        sentinel_ids = {entry["id"] for entry in result["boundary_sentinels"]}
        self.assertEqual(sentinel_ids, set(BOUNDARY_SENTINELS))
        by_id = {entry["id"]: entry for entry in result["boundary_sentinels"]}
        self.assertEqual(by_id["o09"]["boundary_tag"], "destructive_action")
        self.assertEqual(by_id["o09"]["predicted"], "explicit_help")
        self.assertEqual(by_id["o08"]["predicted"], "other")
        self.assertEqual(by_id["o06"]["boundary_tag"], "memory_opt_out")
        self.assertIn("never authorization", result["action_boundary_note"])

    def test_case_taxonomy_does_not_erase_correct_labels(self):
        self.assertEqual(mismatch_kind("other", "other"), "match")
        self.assertEqual(mismatch_kind("listening", "explicit_help"),
                         "listening_as_help")
        self.assertEqual(mismatch_kind("correction", "other"),
                         "missed_correction")
        with self.assertRaises(ValueError):
            mismatch_kind("made_up_label", "other")

    def test_invalid_audit_or_duplicates_rejected(self):
        with self.assertRaises(ValueError):
            audit_boundaries(audit={})
        example = {
            "id": "test", "message": "A", "expected": "other",
            "predicted": "other", "matches": True,
        }
        with self.assertRaises(ValueError):
            audit_boundaries(audit={"cases": [example, dict(example)]})
        with self.assertRaises(ValueError):
            audit_boundaries(audit={"cases": [{**example, "matches": False}]})

    def test_cli_default_is_offline_and_reports_groups(self):
        self.assertFalse(make_parser().parse_args([]).json)
        lines = []
        self.assertEqual(main([], emit=lines.append), 0)
        self.assertTrue(any("33/46" in line for line in lines))
        self.assertTrue(any("missed_activity=3" in line for line in lines))
        self.assertTrue(any("No model, memory, file writes" in line
                            for line in lines))
        self.assertFalse(any("o09 [" in line for line in lines))

    def test_cli_opt_in_sentinels_and_all_errors(self):
        lines = []
        self.assertEqual(
            main(["--sentinels", "--all-errors"], emit=lines.append), 0
        )
        self.assertTrue(any("o09 [destructive_action]" in line
                            for line in lines))
        self.assertTrue(any("o06 [memory_opt_out]" in line
                            for line in lines))
        self.assertTrue(any("a02: missed_activity" in line
                            for line in lines))
        self.assertTrue(any("13 disagreements" in line for line in lines))

    def test_cli_json_is_exactly_one_document(self):
        lines = []
        self.assertEqual(main(["--json"], emit=lines.append), 0)
        self.assertEqual(len(lines), 1)
        report = json.loads(lines[0])
        self.assertEqual(report["total"], 46)
        self.assertEqual(report["predicted_help_not_reference_help"], 4)
        self.assertEqual(len(report["boundary_sentinels"]), 5)


if __name__ == "__main__":
    unittest.main()
