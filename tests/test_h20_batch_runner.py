"""H20: one-process test suite, historical audits and truthfully absent data."""
from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from scripts.run_h14_validation import _TESTS
from scripts.run_h20_validation import make_parser, main, validate_h20


def inherited():
    return {
        "passed": True, "engineering_pass": True,
        "suite": {"mode": "h20", "status": "ok", "tests": 217,
                  "elapsed_seconds": 1.1, "failure_details": []},
        "h14": {"status": "ok", "matched": 42, "cases": 42},
        "h15": {"status": "ok", "matched": 57, "cases": 57},
        "h16": {"status": "ok", "matched": 120, "cases": 120},
        "h17": {"status": "ok", "matched": 24, "cases": 24},
        "historical": None,
        "private_holdout": {"status": "not_provided"},
        "companion_quality": {"status": "not_provided"},
        "evidence_ready": False,
    }


class H20BatchRunnerTests(unittest.TestCase):
    def test_h20_pattern_is_special_single_process_mode(self):
        self.assertEqual(_TESTS["h20"], "test_h20_*.py")
        self.assertEqual(make_parser().parse_args([]).mode, "fast")

    def test_fast_reuses_prior_h18_engine_without_repeating_suite(self):
        with patch("scripts.run_h20_validation.validate_h18",
                   return_value=inherited()) as inner:
            result = validate_h20()
        inner.assert_called_once_with(mode="fast", deep=False,
                                      timeout=240, focus="h20")
        self.assertTrue(result["passed"])
        self.assertEqual(result["h20_intent_triage"]["status"], "not_provided")
        self.assertFalse(result["evidence_ready"])

    def test_full_deep_runs_one_subprocess_and_optional_frozen_audit(self):
        base = inherited()
        base["suite"]["mode"] = "full"
        base["historical"] = {"invariants_passed": True, "reviews": []}
        sample = {"count": 120, "dataset_origin": "synthetic_declared",
                  "production": {"correct_actions": 19, "missed_actions": 21,
                                 "unwanted_candidates": 7, "wrong_actions": 0},
                  "h10_shadow": {"correct_actions": 18, "missed_actions": 22,
                                 "unwanted_candidates": 6, "wrong_actions": 0},
                  "gate_disagreements": [{}, {}]}
        with (patch("scripts.run_h20_validation.validate_h18",
                    return_value=base) as prior,
              patch("scripts.run_h20_validation.audit_frozen_holdout",
                    return_value=sample) as auditor):
            report = validate_h20(mode="full", deep=True, input="private.jsonl")
        prior.assert_called_once_with(mode="full", deep=True,
                                      timeout=240, focus="h20")
        auditor.assert_called_once_with("private.jsonl")
        self.assertEqual(report["h20_intent_triage"]["summary"]["count"], 120)
        self.assertTrue(report["passed"])

    def test_requested_invalid_frozen_input_must_fail_overall(self):
        with (patch("scripts.run_h20_validation.validate_h18",
                    return_value=inherited()),
              patch("scripts.run_h20_validation.audit_frozen_holdout",
                    side_effect=ValueError("Freeze manifest invalid"))):
            report = validate_h20(input="bad.jsonl")
        self.assertFalse(report["passed"])
        self.assertEqual(report["h20_intent_triage"]["status"], "error")

    def test_json_keeps_evidence_not_provided_explicit(self):
        with patch("scripts.run_h20_validation.validate_h20",
                   return_value={**inherited(), "h20_intent_triage":
                                 {"status": "not_provided"}}) as evaluator:
            rows = []
            self.assertEqual(main(["--json"], emit=rows.append), 0)
        decoded = json.loads(rows[0])
        self.assertFalse(decoded["evidence_ready"])
        self.assertEqual(decoded["h20_intent_triage"]["status"], "not_provided")
        evaluator.assert_called_once_with(mode="fast", deep=False,
                                          timeout=240, input=None)


if __name__ == "__main__":
    unittest.main()
