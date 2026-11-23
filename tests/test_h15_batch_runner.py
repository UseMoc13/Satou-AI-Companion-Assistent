"""H15: fast/full batched regression runs each selected test once."""
from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from scripts.run_h14_validation import _TESTS
from scripts.run_h15_validation import make_parser, main, validate_h15


class H15BatchRunnerTests(unittest.TestCase):
    def test_compatible_fast_pattern_covers_h14_and_h15(self):
        self.assertEqual(_TESTS["h15"], "test_h1[45]_*.py")
        self.assertEqual(make_parser().parse_args([]).mode, "fast")

    def test_fast_runs_one_merged_suite_plus_both_audits(self):
        previous = {
            "passed": True,
            "suite": {"mode": "h15", "status": "ok",
                      "tests": 84, "elapsed_seconds": 1.0,
                      "failure_details": []},
            "audit": {"status": "ok", "matched": 42, "cases": 42,
                      "findings": [], "mismatches": []},
            "history": None,
        }
        with (patch("scripts.run_h15_validation.validate_h14_family",
                    return_value=previous) as batch,
              patch("scripts.run_h15_validation.evaluate_matrix",
                    return_value={
                        "matched": 57, "total": 57, "mismatches": [],
                        "policy": {"remaining": ["mocked origin"]},
                    }) as matrix):
            report = validate_h15()
        batch.assert_called_once_with("h15", deep=False, timeout=240)
        matrix.assert_called_once()
        self.assertEqual(report["unit_suite"]["tests"], 84)
        self.assertTrue(report["passed"])

    def test_full_deep_does_not_run_fast_suite_again(self):
        previous = {
            "passed": True,
            "suite": {"mode": "full", "status": "ok",
                      "tests": 2003, "elapsed_seconds": 31,
                      "failure_details": []},
            "audit": {"status": "ok", "matched": 42, "cases": 42,
                      "findings": [], "mismatches": []},
            "history": {
                "reviews": [{"name": "H9", "unresolved": 12}],
                "invariants_passed": True,
            },
        }
        with (patch("scripts.run_h15_validation.validate_h14_family",
                    return_value=previous) as batch,
              patch("scripts.run_h15_validation.evaluate_matrix",
                    return_value={
                        "matched": 57, "total": 57, "mismatches": [],
                        "policy": {"remaining": []},
                    })):
            record = validate_h15(mode="full", deep=True)
        batch.assert_called_once_with("full", deep=True, timeout=240)
        self.assertTrue(record["passed"])
        self.assertTrue(record["historical"]["invariants_passed"])

    def test_any_matrix_mismatch_causes_nonzero_cli_result(self):
        previous = {
            "passed": True,
            "suite": {"mode": "h15", "status": "ok", "tests": 84,
                      "elapsed_seconds": 0.6, "failure_details": []},
            "audit": {"status": "ok", "matched": 42, "cases": 42,
                      "mismatches": []},
            "history": None,
        }
        with (patch("scripts.run_h15_validation.validate_h14_family",
                    return_value=previous),
              patch("scripts.run_h15_validation.evaluate_matrix",
                    return_value={
                        "matched": 56, "total": 57,
                        "mismatches": [{"id": "fake-bad-case"}],
                        "policy": {"remaining": []},
                    })):
            record = validate_h15()
        self.assertFalse(record["passed"])
        with patch("scripts.run_h15_validation.validate_h15",
                   return_value=record):
            out = []
            self.assertEqual(main([], emit=out.append), 1)
        self.assertTrue(any("AUDIT MISMATCH" in x for x in out))

    def test_json_report_includes_historical_and_refuses_success_on_error(self):
        content = {
            "passed": False, "unit_suite": {"mode": "h15", "status": "failed",
                                           "tests": None, "failure_details": [],
                                           "elapsed_seconds": 0.5},
            "h14_matrix": {"status": "ok", "matched": 42, "cases": 42},
            "h15_matrix": {"status": "error", "error_type": "ValueError",
                           "message": "synthetic"},
            "historical": None, "mode": "fast", "deep": False,
        }
        with patch("scripts.run_h15_validation.validate_h15",
                   return_value=content) as runner:
            out = []
            self.assertEqual(main(["--json"], emit=out.append), 1)
        runner.assert_called_once_with(mode="fast", deep=False, timeout=240)
        self.assertEqual(json.loads(out[0])["h15_matrix"]["status"], "error")


if __name__ == "__main__":
    unittest.main()
