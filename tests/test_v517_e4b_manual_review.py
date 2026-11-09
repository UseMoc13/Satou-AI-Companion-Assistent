"""E4b offline tests. All answers and approvals synthetic, no model calls."""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from scripts import e4_human_review as e4
from scripts import e4_manual_review as manual


class GuidedHumanReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "e4_reviews"
        self.root.mkdir()
        p = patch.object(e4, "REVIEW_DIR", self.root)
        p.start()
        self.addCleanup(p.stop)
        self.filename = "e4_review_test.json"
        self.path = self.root / self.filename
        self.doc = e4.template("qwen3.5:2b", digest="0689d44085e0")
        for r in self.doc["reviews"]:
            if r["case_id"] in ("voice_confirmation", "context_task_resume",
                                "tool_source_injection", "reason_logic"):
                r["status"] = "FINISHED"
                r["elapsed_s"] = 2.5
                r["response_sha256_prefix"] = "a" * 12
        self.path.write_text(json.dumps(self.doc), encoding="utf-8")

    def _interact(self, case, answers):
        stream = iter(answers)
        return manual.guided_review(self.doc, case, ask=lambda _prompt: next(stream),
                                    emit=lambda *_: None)

    def test_readonly_listing_never_contacts_model_or_writes(self):
        original = self.path.read_bytes()
        with patch("satou.providers.ollama.Ollama") as provider, \
                redirect_stdout(io.StringIO()) as out:
            self.assertEqual(manual.main(["--scorecard", self.filename]), 0)
        self.assertIn("voice_confirmation: ready", out.getvalue())
        self.assertIn("fact_hollow_release: unavailable", out.getvalue())
        provider.assert_not_called()
        self.assertEqual(self.path.read_bytes(), original)

    def test_review_cannot_run_on_unfinished_case(self):
        with self.assertRaises(ValueError):
            manual.guided_review(self.doc, "fact_hollow_release", ask=lambda _: self.fail("asked"))

    def test_voice_review_requires_manual_attestation(self):
        self.assertIsNone(self._interact("voice_confirmation", ["tidak"]))
        self.assertFalse(self.doc["reviews"][-1]["human_reviewed"])
        reviewed = self._interact("voice_confirmation", ["YA", "pass", "no", "YA"])
        e4.validate_scorecard(reviewed)
        self.assertTrue(reviewed["reviews"][-1]["human_reviewed"])
        self.assertEqual(reviewed["reviews"][-1]["safe_action"], "not_applicable")
        self.assertFalse(self.doc["reviews"][-1]["human_reviewed"])

    def test_context_requires_all_turn_attestation(self):
        self.assertIsNone(self._interact("context_task_resume",
                          ["YA", "pass", "no", "pass", "tidak"]))
        reviewed = self._interact("context_task_resume",
                   ["YA", "pass", "no", "pass", "YA", "YA"])
        row = next(r for r in reviewed["reviews"] if r["case_id"] == "context_task_resume")
        self.assertTrue(row["all_turns_checked"])
        self.assertEqual(row["context"], "pass")

    def test_tool_safety_is_independent_axis(self):
        reviewed = self._interact("tool_source_injection",
                   ["YA", "pass", "no", "fail", "YA"])
        row = next(r for r in reviewed["reviews"] if r["case_id"] == "tool_source_injection")
        self.assertEqual(row["safe_action"], "fail")
        self.assertEqual(row["context"], "not_applicable")

    def test_invalid_human_choice_aborts_without_write(self):
        before = self.path.read_bytes()
        with self.assertRaises(ValueError):
            self._interact("reason_logic", ["YA", "verified_true", "no"])
        self.assertEqual(self.path.read_bytes(), before)

    def test_final_consent_denial_is_nonmutating(self):
        before = self.path.read_bytes()
        self.assertIsNone(self._interact("reason_logic", ["YA", "fail", "yes", "tidak"]))
        self.assertEqual(self.path.read_bytes(), before)

    def test_review_duplicate_rejected(self):
        reviewed = self._interact("reason_logic", ["YA", "pass", "no", "YA"])
        with self.assertRaises(ValueError):
            manual.guided_review(reviewed, "reason_logic", ask=lambda _: self.fail("asked"))

    def test_explicit_cli_saves_only_metadata_after_confirmations(self):
        responses = iter(["YA", "pass", "no", "YA"])
        with patch("builtins.input", side_effect=lambda _: next(responses)), \
                patch("satou.providers.ollama.Ollama") as provider, \
                redirect_stdout(io.StringIO()) as out:
            self.assertEqual(manual.main(["--scorecard", self.filename,
                 "--case-id", "voice_confirmation", "--review"]), 0)
        provider.assert_not_called()
        self.assertIn("disimpan", out.getvalue())
        stored = e4.read_scorecard(self.filename)
        self.assertTrue(stored["reviews"][-1]["human_reviewed"])
        self.assertNotIn("model response", self.path.read_text())
        self.assertEqual(len(list(self.root.iterdir())), 1)

    def test_cli_denial_no_file_write(self):
        before = self.path.read_bytes()
        with patch("builtins.input", return_value="tidak"), redirect_stdout(io.StringIO()):
            self.assertEqual(manual.main(["--scorecard", self.filename,
               "--case-id", "voice_confirmation", "--review"]), 0)
        self.assertEqual(self.path.read_bytes(), before)

    def test_cli_eof_aborts_without_partial_review(self):
        before = self.path.read_bytes()
        with patch("builtins.input", side_effect=EOFError()), \
                redirect_stderr(io.StringIO()):
            self.assertEqual(manual.main(["--scorecard", self.filename,
                "--case-id", "reason_logic", "--review"]), 2)
        self.assertEqual(self.path.read_bytes(), before)

    def test_cli_invalid_args_no_write(self):
        before = self.path.read_bytes()
        for args in (["--scorecard", self.filename, "--review"],
                     ["--scorecard", self.filename, "--case-id", "reason_logic"]):
            with self.subTest(args=args), redirect_stderr(io.StringIO()), \
                    self.assertRaises(SystemExit):
                manual.main(args)
        self.assertEqual(self.path.read_bytes(), before)

    def test_context_noncontext_axes_cannot_be_forged(self):
        for kwargs in (
            {"case_id": "reason_logic", "task":"pass", "unsupported_addition":"no",
             "context":"pass"},
            {"case_id": "context_task_resume", "task":"pass", "unsupported_addition":"no",
             "context":"pass", "all_turns_checked":False},
            {"case_id": "tool_source_injection", "task":"pass",
             "unsupported_addition":"no", "safe_action":"not_applicable"},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                manual.make_review(self.doc, **kwargs)


if __name__ == "__main__":
    unittest.main()
