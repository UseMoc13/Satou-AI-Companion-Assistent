"""H19: no fabricated independent evidence from empty datasets or old tests."""
from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from scripts.run_h14_validation import _TESTS
from scripts.run_h19_validation import make_parser, main, validate_h19


def report(mode="fast", provided=False, passed=True):
    return {
        "suite": {"mode": "h19" if mode == "fast" else "full",
                  "status": "ok" if passed else "failed",
                  "tests": 201 if mode == "fast" else 2120,
                  "elapsed_seconds": 0.8, "failure_details": []},
        "h14": {"status": "ok", "matched": 42, "cases": 42},
        "h15": {"status": "ok", "matched": 57, "cases": 57},
        "h16": {"status": "ok", "matched": 120, "cases": 120},
        "h17": {"status": "ok", "matched": 24, "cases": 24},
        "historical": None,
        "private_holdout": {"status": "not_provided"},
        "companion_quality": {"status": "not_provided"},
        "engineering_pass": passed,
        "evidence_ready": provided,
        "passed": passed,
    }


class H19RunnerTests(unittest.TestCase):
    def test_fast_glob_includes_all_previous_h14_to_h19(self):
        self.assertEqual(_TESTS["h19"], "test_h1[456789]_*.py")
        self.assertEqual(make_parser().parse_args([]).mode, "fast")

    def test_fast_reuses_h18_engineering_suite_with_new_focus(self):
        with patch("scripts.run_h19_validation.validate_h18",
                   return_value=report()) as inner:
            result = validate_h19()
        inner.assert_called_once_with(
            mode="fast", deep=False, timeout=240, holdout=None,
            companion=None, require_evidence=False, focus="h19",
        )
        self.assertTrue(result["engineering_pass"])

    def test_full_deep_is_one_suite_and_optional_real_evidence(self):
        with patch("scripts.run_h19_validation.validate_h18",
                   return_value=report(mode="full")) as inner:
            result = validate_h19(mode="full", deep=True)
        inner.assert_called_once_with(
            mode="full", deep=True, timeout=240, holdout=None,
            companion=None, require_evidence=False, focus="h19",
        )
        self.assertEqual(result["suite"]["mode"], "full")

    def test_cli_no_private_data_does_not_claim_it_exists(self):
        with patch("scripts.run_h19_validation.validate_h19",
                   return_value=report()) as validator:
            lines = []
            self.assertEqual(main([], emit=lines.append), 0)
        validator.assert_called_once()
        self.assertTrue(any("not_provided" in x for x in lines))
        self.assertTrue(any("Independent evidence ready: False" in x
                            for x in lines))

    def test_json_reports_no_personal_message_content(self):
        with patch("scripts.run_h19_validation.validate_h19",
                   return_value=report()) as validator:
            rows = []
            self.assertEqual(main(["--json"], emit=rows.append), 0)
        self.assertEqual(json.loads(rows[0])["suite"]["tests"], 201)
        self.assertNotIn("private transcript", rows[0])
        validator.assert_called_once()


if __name__ == "__main__":
    unittest.main()
