"""H17: ensure one-pass regression and no false success on audit failures."""
from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from scripts.run_h14_validation import _TESTS
from scripts.run_h17_validation import (
    make_parser, main, validate_h17,
)


def previous(mode="h17"):
    return {
        "passed": True,
        "suite": {
            "mode": mode, "status": "ok", "tests": 151 if mode == "h17" else 2070,
            "elapsed_seconds": 1.0, "failure_details": [],
        },
        "audit": {
            "status": "ok", "matched": 42, "cases": 42,
            "findings": [], "mismatches": [],
        },
        "history": None,
    }


def matrix(total, *, success=True):
    return {
        "total": total,
        "matched": total if success else total-1,
        "mismatches": [] if success else [{"id": "test"}],
    }


class H17BatchTests(unittest.TestCase):
    def test_h17_fast_pattern_discovers_previous_H14_H15_H16(self):
        self.assertEqual(_TESTS["h17"], "test_h1[4567]_*.py")
        self.assertEqual(make_parser().parse_args([]).mode, "fast")

    def test_fast_uses_exactly_one_suite_and_three_new_audits(self):
        with (patch("scripts.run_h17_validation.validate_family",
                    return_value=previous()) as suite,
              patch("scripts.run_h17_validation.h15_matrix",
                    return_value=matrix(57)) as h15,
              patch("scripts.run_h17_validation.h16_matrix",
                    return_value=matrix(120)) as h16,
              patch("scripts.run_h17_validation.h17_matrix",
                    return_value=matrix(24)) as h17):
            report = validate_h17()
        suite.assert_called_once_with("h17", deep=False, timeout=240)
        for fn in (h15, h16, h17):
            fn.assert_called_once()
        self.assertTrue(report["passed"])
        self.assertEqual(report["h17"]["matched"], 24)

    def test_full_deep_runs_entire_suite_once_not_fast_then_full(self):
        state = previous("full")
        state["history"] = {"invariants_passed": True,
                            "reviews": [{"name": "H9", "unresolved": 12}]}
        with (patch("scripts.run_h17_validation.validate_family",
                    return_value=state) as suite,
              patch("scripts.run_h17_validation.h15_matrix",
                    return_value=matrix(57)),
              patch("scripts.run_h17_validation.h16_matrix",
                    return_value=matrix(120)),
              patch("scripts.run_h17_validation.h17_matrix",
                    return_value=matrix(24))):
            report = validate_h17(mode="full", deep=True)
        suite.assert_called_once_with("full", deep=True, timeout=240)
        self.assertTrue(report["historical"]["invariants_passed"])
        self.assertTrue(report["passed"])

    def test_one_mismatching_audit_fails_entire_run(self):
        with (patch("scripts.run_h17_validation.validate_family",
                    return_value=previous()),
              patch("scripts.run_h17_validation.h15_matrix",
                    return_value=matrix(57)),
              patch("scripts.run_h17_validation.h16_matrix",
                    return_value=matrix(120)),
              patch("scripts.run_h17_validation.h17_matrix",
                    return_value=matrix(24, success=False))):
            report = validate_h17()
        self.assertFalse(report["passed"])
        self.assertEqual(report["h17"]["status"], "mismatch")

    def test_machine_report_and_human_output_avoid_repeated_tests(self):
        content = {
            "scope": "mock", "mode": "fast", "deep": False,
            "suite": previous()["suite"],
            "h14": previous()["audit"],
            "h15": {"status": "ok", "matched": 57, "cases": 57},
            "h16": {"status": "ok", "matched": 120, "cases": 120},
            "h17": {"status": "ok", "matched": 24, "cases": 24},
            "historical": None, "passed": True,
        }
        with patch("scripts.run_h17_validation.validate_h17",
                   return_value=content) as runner:
            rows = []
            self.assertEqual(main(["--json"], emit=rows.append), 0)
            self.assertEqual(json.loads(rows[0])["h17"]["matched"], 24)
            human = []
            self.assertEqual(main([], emit=human.append), 0)
        self.assertEqual(runner.call_count, 2)
        self.assertTrue(any("OVERALL: PASS" in x for x in human))


if __name__ == "__main__":
    unittest.main()
