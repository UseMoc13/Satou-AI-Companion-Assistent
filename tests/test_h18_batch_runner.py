"""H18 one-process batch runner: missing private data must NOT fake accuracy."""
from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts.run_h14_validation import _TESTS
from scripts.run_h18_validation import main, make_parser, validate_h18
from satou.evaluation.private_holdout_h18 import freeze_private_holdout
from satou.evaluation.companion_review_h18 import freeze_companion_reviews


def base_suite(mode="h18", passed=True):
    return {
        "passed": passed,
        "suite": {"mode": mode, "status": "ok" if passed else "failed",
                  "tests": 181 if mode == "h18" else 2100,
                  "elapsed_seconds": 1.0, "failure_details": []},
        "audit": {"status": "ok", "matched": 42, "cases": 42,
                  "findings": [], "mismatches": []},
        "history": None,
    }


def _mock_audits():
    return [
        {"status": "ok", "matched": 57, "cases": 57},
        {"status": "ok", "matched": 120, "cases": 120},
        {"status": "ok", "matched": 24, "cases": 24},
    ]


class H18BatchTests(unittest.TestCase):
    def test_one_process_fast_pattern_includes_all_h14_to_h18(self):
        self.assertEqual(_TESTS["h18"], "test_h1[45678]_*.py")
        self.assertEqual(make_parser().parse_args([]).mode, "fast")

    def test_without_private_files_passes_engineering_but_not_real_evidence(self):
        with (patch("scripts.run_h18_validation.family_validation",
                    return_value=base_suite()) as runner,
              patch("scripts.run_h18_validation._audit",
                    side_effect=_mock_audits())):
            result = validate_h18()
        runner.assert_called_once_with("h18", deep=False, timeout=240)
        self.assertTrue(result["engineering_pass"])
        self.assertTrue(result["passed"])
        self.assertFalse(result["evidence_ready"])
        self.assertEqual(result["private_holdout"]["status"], "not_provided")
        self.assertEqual(result["companion_quality"]["status"], "not_provided")

    def test_require_evidence_fails_without_honest_local_data(self):
        with (patch("scripts.run_h18_validation.family_validation",
                    return_value=base_suite()),
              patch("scripts.run_h18_validation._audit",
                    side_effect=_mock_audits())):
            result = validate_h18(require_evidence=True)
        self.assertTrue(result["engineering_pass"])
        self.assertFalse(result["passed"])
        self.assertFalse(result["evidence_ready"])

    def test_one_full_suite_plus_deep_history_only_once(self):
        suite = base_suite("full")
        suite["history"] = {
            "invariants_passed": True,
            "reviews": [{"name": "H9", "unresolved": 12}],
        }
        with (patch("scripts.run_h18_validation.family_validation",
                    return_value=suite) as runner,
              patch("scripts.run_h18_validation._audit",
                    side_effect=_mock_audits())):
            result = validate_h18(mode="full", deep=True)
        runner.assert_called_once_with("full", deep=True, timeout=240)
        self.assertTrue(result["passed"])
        self.assertEqual(result["historical"]["reviews"][0]["unresolved"], 12)

    def test_invalid_after_freeze_private_data_fails_runner(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            p = folder / "holdout.jsonl"
            first = {
                "id": "n001", "text": "Ujaran saya tentang proyek uji khusus A.",
                "label": "conversation", "source": "typed", "locale": "id",
            }
            p.write_text(json.dumps(first) + "\n", encoding="utf-8")
            freeze_private_holdout(p)
            first["label"] = "unsafe"
            p.write_text(json.dumps(first) + "\n", encoding="utf-8")
            with (patch("scripts.run_h18_validation.family_validation",
                        return_value=base_suite()),
                  patch("scripts.run_h18_validation._audit",
                        side_effect=_mock_audits())):
                result = validate_h18(holdout=p)
            self.assertEqual(result["private_holdout"]["status"], "error")
            self.assertFalse(result["passed"])

    def test_small_but_frozen_data_cannot_be_called_sufficient(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            held = root / "held.jsonl"
            companion = root / "reviews.jsonl"
            held.write_text(json.dumps({
                "id": "u01", "text": "Saya baru belajar otomasi Python di kelas.",
                "label": "conversation", "source": "typed", "locale": "id",
            }) + "\n", encoding="utf-8")
            companion.write_text(json.dumps({
                "id": "r01", "locale": "id", "channel": "chat",
                "character": "satou",
                "naturalness": 4, "persona_consistency": 4,
                "context_relevance": 3, "unsolicited_offer": False,
                "overly_short": True,
            }) + "\n", encoding="utf-8")
            freeze_private_holdout(held)
            freeze_companion_reviews(companion)
            with (patch("scripts.run_h18_validation.family_validation",
                        return_value=base_suite()),
                  patch("scripts.run_h18_validation._audit",
                        side_effect=_mock_audits())):
                result = validate_h18(holdout=held, companion=companion,
                                      require_evidence=True)
            self.assertEqual(result["private_holdout"]["status"],
                             "needs_more_samples")
            self.assertEqual(result["companion_quality"]["status"],
                             "needs_more_samples")
            self.assertFalse(result["passed"])

    def test_failed_old_audit_cannot_be_overridden_by_private_metrics(self):
        fixture = base_suite(passed=False)
        with (patch("scripts.run_h18_validation.family_validation",
                    return_value=fixture),
              patch("scripts.run_h18_validation._audit",
                    side_effect=_mock_audits())):
            record = validate_h18()
        self.assertFalse(record["engineering_pass"])
        self.assertFalse(record["passed"])

    def test_h18_json_cli_keeps_no_private_transcript_contents(self):
        result = {
            "scope": "mock", "mode": "fast", "deep": False,
            "suite": base_suite()["suite"],
            "h14": base_suite()["audit"],
            "h15": {"status": "ok", "matched": 57, "cases": 57},
            "h16": {"status": "ok", "matched": 120, "cases": 120},
            "h17": {"status": "ok", "matched": 24, "cases": 24},
            "historical": None,
            "private_holdout": {"status": "not_provided"},
            "companion_quality": {"status": "not_provided"},
            "engineering_pass": True, "evidence_ready": False,
            "passed": True,
        }
        with patch("scripts.run_h18_validation.validate_h18",
                   return_value=result) as validator:
            output = []
            self.assertEqual(main(["--json"], emit=output.append), 0)
        validator.assert_called_once_with(
            mode="fast", deep=False, timeout=240, holdout=None,
            companion=None, require_evidence=False,
        )
        parsed = json.loads(output[0])
        self.assertFalse(parsed["evidence_ready"])
        self.assertNotIn("utterance", output[0])


if __name__ == "__main__":
    unittest.main()
