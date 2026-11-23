"""H16 fast/full/deep runner and consolidated matrix fail-visible tests."""
from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from scripts.run_h14_validation import _TESTS
from scripts.run_h16_validation import (
    _audit, make_parser, main, validate_h16,
)


def _previous(mode="h16", passed=True):
    return {
        "passed": passed,
        "suite": {
            "mode": mode, "status": "ok" if passed else "failed",
            "tests": 122 if mode == "h16" else 2041,
            "elapsed_seconds": 1.0, "failure_details": [],
        },
        "audit": {
            "status": "ok", "matched": 42, "cases": 42,
            "findings": [], "mismatches": [],
        },
        "history": None,
    }


class H16BatchRunnerTests(unittest.TestCase):
    def test_combined_fast_pattern_h14_h15_h16_only(self):
        self.assertEqual(_TESTS["h16"], "test_h1[456]_*.py")
        self.assertEqual(make_parser().parse_args([]).mode, "fast")

    def test_one_fast_suite_and_two_additional_matrices(self):
        with (patch("scripts.run_h16_validation.validate_family",
                    return_value=_previous()) as existing,
              patch("scripts.run_h16_validation.terminal_matrix",
                    return_value={"total": 57, "matched": 57}) as h15,
              patch("scripts.run_h16_validation.provenance_matrix",
                    return_value={"total": 120, "matches": 120}) as h16):
            result = validate_h16()
        existing.assert_called_once_with("h16", deep=False, timeout=240)
        h15.assert_called_once()
        h16.assert_called_once()
        self.assertTrue(result["passed"])
        self.assertEqual(result["h15"]["matched"], 57)
        self.assertEqual(result["h16"]["matched"], 120)

    def test_full_deep_uses_one_total_suite_with_historical_review(self):
        previous = _previous("full")
        previous["history"] = {"reviews": [], "invariants_passed": True}
        with (patch("scripts.run_h16_validation.validate_family",
                    return_value=previous) as existing,
              patch("scripts.run_h16_validation.terminal_matrix",
                    return_value={"total": 57, "matched": 57}),
              patch("scripts.run_h16_validation.provenance_matrix",
                    return_value={"total": 120, "matches": 120})):
            report = validate_h16(mode="full", deep=True)
        existing.assert_called_once_with("full", deep=True, timeout=240)
        self.assertTrue(report["passed"])
        self.assertTrue(report["historical"]["invariants_passed"])

    def test_h15_matrix_normalizer_must_not_claim_zero_is_pass(self):
        missed = _audit(lambda: {"total": 57, "matched": 0})
        self.assertEqual(missed["status"], "mismatch")
        self.assertEqual(missed["matched"], 0)
        self.assertEqual(missed["cases"], 57)

    def test_missing_audit_counts_fail_closed(self):
        for report in ({}, {"total": 0, "matches": 0},
                       {"total": 100, "matches": 101},
                       {"total": 2, "matches": "2"}):
            with self.subTest(report=report):
                outcome = _audit(lambda: report)
                self.assertEqual(outcome["status"], "error")

    def test_matrix_mismatch_fails_overall_validation(self):
        with (patch("scripts.run_h16_validation.validate_family",
                    return_value=_previous()),
              patch("scripts.run_h16_validation.terminal_matrix",
                    return_value={"total": 57, "matched": 57}),
              patch("scripts.run_h16_validation.provenance_matrix",
                    return_value={"total": 120, "matches": 119,
                                  "unexpected_allowed": [{"id": "fake"}]})):
            report = validate_h16()
        self.assertFalse(report["passed"])
        self.assertEqual(report["h16"]["status"], "mismatch")

    def test_cli_json_contains_all_three_audit_groups(self):
        previous = _previous()
        report = {
            "passed": True, "mode": "fast", "historical": None,
            "suite": previous["suite"], "h14": previous["audit"],
            "h15": {"status": "ok", "matched": 57, "cases": 57},
            "h16": {"status": "ok", "matched": 120, "cases": 120},
        }
        with patch("scripts.run_h16_validation.validate_h16",
                   return_value=report) as validator:
            out = []
            self.assertEqual(main(["--json"], emit=out.append), 0)
        validator.assert_called_once_with(mode="fast", deep=False, timeout=240)
        decoded = json.loads(out[0])
        self.assertEqual(decoded["h14"]["matched"], 42)
        self.assertEqual(decoded["h15"]["matched"], 57)
        self.assertEqual(decoded["h16"]["matched"], 120)


if __name__ == "__main__":
    unittest.main()
