"""H14 batch D: validate one-command test orchestration without recursion."""
from __future__ import annotations

import json
import subprocess
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from scripts.run_h14_validation import (
    _TESTS, main, make_parser, run_suite, validate,
)


class H14BatchRunnerTests(unittest.TestCase):
    def test_fast_is_one_batched_discovery_process(self):
        fake = SimpleNamespace(stdout="", stderr="Ran 61 tests in 0.230s\n\nOK\n",
                               returncode=0)
        with patch("scripts.run_h14_validation.subprocess.run",
                   return_value=fake) as spawned:
            report = run_suite("fast")
        spawned.assert_called_once()
        args = spawned.call_args.args[0]
        self.assertEqual(args[args.index("-p")+1], "test_h14_*.py")
        self.assertEqual(report["status"], "ok")
        self.assertEqual(report["tests"], 61)
        self.assertEqual(report["failure_details"], [])

    def test_full_never_repeats_fast_discovery(self):
        fake = SimpleNamespace(stdout="", stderr="Ran 1980 tests in 24.5s\n\nOK (skipped=2)\n",
                               returncode=0)
        with patch("scripts.run_h14_validation.subprocess.run",
                   return_value=fake) as spawned:
            report = run_suite("full")
        spawned.assert_called_once()
        args = spawned.call_args.args[0]
        self.assertEqual(args[args.index("-p")+1], "test_*.py")
        self.assertEqual(report["status"], "ok")

    def test_test_failure_returns_trace_tail_and_nonzero_status(self):
        fake = SimpleNamespace(stdout="",
                               stderr="test_bad FAILED\nRan 61 tests in 0.1s\nFAILED (failures=1)\n",
                               returncode=1)
        with patch("scripts.run_h14_validation.subprocess.run", return_value=fake):
            report = run_suite("fast")
        self.assertEqual(report["status"], "failed")
        self.assertIn("FAILED", "\n".join(report["failure_details"]))

    def test_timeout_is_bounded_and_does_not_claim_success(self):
        with patch("scripts.run_h14_validation.subprocess.run",
                   side_effect=subprocess.TimeoutExpired("python", 1)):
            report = run_suite("fast", timeout=1)
        self.assertEqual(report["status"], "timeout")
        self.assertIsNone(report["tests"])

    def test_invalid_mode_and_timeout_rejected(self):
        for mode in ("both", "live", "", None):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                run_suite(mode)
        for timeout in (0, -1, 1000, 2.5, None):
            with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                run_suite("fast", timeout=timeout)

    def test_audit_mismatch_never_claims_overall_success(self):
        with (patch("scripts.run_h14_validation.run_suite",
                    return_value={"mode": "fast", "status": "ok",
                                  "tests": 61, "elapsed_seconds": 0.2,
                                  "failure_details": []}),
              patch("scripts.audit_h14_runtime_boundaries.audit_runtime_matrix",
                    return_value={"matched": 40, "total_cases": 42,
                                  "findings": [], "mismatches": [
                                      {"id": "mismatch", "expected_calls": 0,
                                       "observed_calls": 1}
                                  ]})):
            report = validate("fast")
        self.assertFalse(report["passed"])
        self.assertEqual(report["audit"]["status"], "mismatch")

    def test_cli_json_and_full_mode_are_structured(self):
        self.assertEqual(make_parser().parse_args([]).mode, "fast")
        with (patch("scripts.run_h14_validation.validate", return_value={
            "scope": "fake", "suite": {"mode": "full", "status": "ok",
                                      "tests": 1980, "elapsed_seconds": 20.0,
                                      "failure_details": []},
            "audit": {"status": "ok", "matched": 42, "cases": 42,
                      "findings": [], "mismatches": []},
            "passed": True,
        }) as check):
            lines = []
            self.assertEqual(main(["--mode", "full", "--json"],
                                  emit=lines.append), 0)
        check.assert_called_once_with("full", timeout=240, deep=False)
        self.assertEqual(json.loads(lines[0])["suite"]["mode"], "full")


    def test_deep_mode_adds_one_history_replay_and_preserves_unresolved_labels(self):
        fake_history = {
            "reviews": [{"name": "H9", "matched": 41, "total": 53, "unresolved": 12}],
            "needs_review": [{"name": "H9"}],
            "h11_typed_review": {"all_unauthorized_unexecuted": True},
            "protocol_invariants": {
                "h12_all_unauthorized": True,
                "h13_all_unapproved_unexecuted": True,
            },
        }
        with (patch("scripts.run_h14_validation.run_suite",
                    return_value={"mode": "full", "status": "ok",
                                  "tests": 1975, "elapsed_seconds": 20.0,
                                  "failure_details": []}),
              patch("scripts.audit_h14_runtime_boundaries.audit_runtime_matrix",
                    return_value={"matched": 42, "total_cases": 42,
                                  "findings": [], "mismatches": []}),
              patch("scripts.audit_h14_historical_context.evaluate_history",
                    return_value=fake_history) as history):
            report = validate("full", deep=True)
        history.assert_called_once()
        self.assertTrue(report["passed"])
        self.assertEqual(report["history"]["reviews"][0]["unresolved"], 12)
        self.assertTrue(report["history"]["invariants_passed"])

    def test_deep_mode_fails_on_broken_no_execution_invariant(self):
        with (patch("scripts.run_h14_validation.run_suite",
                    return_value={"mode": "fast", "status": "ok",
                                  "tests": 61, "elapsed_seconds": 0.3,
                                  "failure_details": []}),
              patch("scripts.audit_h14_runtime_boundaries.audit_runtime_matrix",
                    return_value={"matched": 42, "total_cases": 42,
                                  "findings": [], "mismatches": []}),
              patch("scripts.audit_h14_historical_context.evaluate_history",
                    return_value={
                        "h11_typed_review": {"all_unauthorized_unexecuted": True},
                        "protocol_invariants": {
                            "h12_all_unauthorized": False,
                            "h13_all_unapproved_unexecuted": True,
                        },
                    })):
            report = validate("fast", deep=True)
        self.assertFalse(report["passed"])
        self.assertFalse(report["history"]["invariants_passed"])

    def test_deep_cli_flag_and_json_reports_history(self):
        self.assertTrue(make_parser().parse_args(["--deep"]).deep)
        with patch("scripts.run_h14_validation.validate", return_value={
            "suite": {"mode": "fast", "status": "ok", "tests": 61,
                      "elapsed_seconds": 0.3, "failure_details": []},
            "audit": {"status": "ok", "matched": 42, "cases": 42,
                      "findings": [], "mismatches": []},
            "history": {"reviews": [], "invariants_passed": True},
            "passed": True,
        }) as check:
            lines = []
            self.assertEqual(main(["--mode", "fast", "--deep", "--json"],
                                  emit=lines.append), 0)
        check.assert_called_once_with("fast", timeout=240, deep=True)
        self.assertTrue(json.loads(lines[0])["history"]["invariants_passed"])


if __name__ == "__main__":
    unittest.main()
