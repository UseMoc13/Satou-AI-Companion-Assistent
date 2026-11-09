"""Offline E4a tests: synthetic model replies; no Ollama or personal data."""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts import e4_human_review as e4
from scripts import e4_run_capture as capture


class E4CaptureTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "e4_reviews"
        self.root.mkdir()
        p = patch.object(e4, "REVIEW_DIR", self.root)
        p.start()
        self.addCleanup(p.stop)
        self.doc = e4.template("qwen3.5:2b", digest="0689d44085e0")
        self.file = self.root / "e4_review_test.json"
        self._write(self.doc)

    def _write(self, doc):
        self.file.write_text(json.dumps(doc), encoding="utf-8")

    @staticmethod
    def _reply(_endpoint, payload):
        return {
            "done": True,
            "done_reason": "stop",
            "message": {"role": "assistant", "content": "Hollow Knight 24 Februari 2017."},
            "eval_count": 15,
            "prompt_eval_count": 45,
        }

    def test_offline_list_does_not_invoke_provider_or_write(self):
        before = self.file.read_bytes()
        with patch("satou.providers.ollama.Ollama") as provider, \
                redirect_stdout(io.StringIO()) as out:
            self.assertEqual(capture.main(["--scorecard", self.file.name]), 0)
        self.assertIn("fact_unknown_game: pending", out.getvalue())
        provider.assert_not_called()
        self.assertEqual(self.file.read_bytes(), before)

    def test_one_case_records_only_machine_metadata(self):
        updated, result = capture.capture_case(self.doc, "fact_hollow_release", self._reply)
        self.assertEqual(result["status"], "FINISHED")
        self.assertEqual(updated["reviews"][0]["response_sha256_prefix"], result["response_sha256_prefix"])
        self.assertFalse(updated["reviews"][0]["human_reviewed"])
        self.assertEqual(updated["reviews"][1], self.doc["reviews"][1])
        self.assertNotIn("Hollow Knight 24", json.dumps(updated))
        self.assertIsNotNone(updated["reviews"][0]["elapsed_s"])
        e4.validate_scorecard(updated)

    def test_save_only_existing_file_without_raw_answer(self):
        before = self.file.read_bytes()
        updated, _ = capture.capture_case(self.doc, "fact_hollow_release", self._reply)
        capture.save_if_unchanged(self.file.name, before, updated)
        saved = e4.read_scorecard(self.file.name)
        self.assertEqual(saved["reviews"][0]["status"], "FINISHED")
        self.assertNotIn("Hollow Knight 24", self.file.read_text())
        self.assertEqual(len(list(self.root.iterdir())), 1)

    def test_refuse_clobber_completed_case_before_any_provider_call(self):
        updated, _ = capture.capture_case(self.doc, "fact_hollow_release", self._reply)
        with self.assertRaises(ValueError):
            capture.capture_case(updated, "fact_hollow_release", lambda *_: self.fail("called"))

    def test_failed_provider_never_writes(self):
        before = self.file.read_bytes()
        def bad(_e, _p):
            raise ValueError("fake provider error")
        with self.assertRaises(ValueError):
            capture.capture_case(self.doc, "fact_hollow_release", bad)
        self.assertEqual(self.file.read_bytes(), before)

    def test_stale_file_aborts_without_overwrite(self):
        before = self.file.read_bytes()
        updated, _ = capture.capture_case(self.doc, "fact_hollow_release", self._reply)
        self.file.write_bytes(before + b" ")
        with self.assertRaises(ValueError):
            capture.save_if_unchanged(self.file.name, before, updated)
        self.assertEqual(self.file.read_bytes(), before + b" ")
        self.assertEqual(len(list(self.root.iterdir())), 1)

    def test_prevents_path_traversal_and_symlink_when_possible(self):
        before = self.file.read_bytes()
        updated, _ = capture.capture_case(self.doc, "fact_hollow_release", self._reply)
        for filename in ("../other.json", "C:\\private.json", "x.json"):
            with self.assertRaises(ValueError):
                capture.save_if_unchanged(filename, before, updated)
        self.assertEqual(self.file.read_bytes(), before)

    def test_cannot_auto_human_grade_or_create_data(self):
        updated, _ = capture.capture_case(self.doc, "fact_hollow_release", self._reply)
        self.assertTrue(all(r["human_reviewed"] is False for r in updated["reviews"]))
        self.assertTrue(all(r["task"] == "unreviewed" for r in updated["reviews"]))
        self.assertEqual(len(list(self.root.iterdir())), 1)

    def test_show_answers_opt_in_only(self):
        messages = []
        capture.capture_case(self.doc, "fact_hollow_release", self._reply, emit=messages.append)
        self.assertEqual(messages, [])
        capture.capture_case(self.doc, "fact_hollow_release", self._reply,
                             show_answers=True, emit=messages.append)
        self.assertIn("Hollow Knight 24", "".join(messages))

    def test_run_requires_double_explicit_flags_for_save(self):
        for args in (["--scorecard", self.file.name, "--save"],
                     ["--scorecard", self.file.name, "--show-answers"],
                     ["--scorecard", self.file.name, "--run"]):
            with self.subTest(args=args), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                capture.main(args)
        self.assertIsNone(e4.read_scorecard(self.file.name)["reviews"][0]["status"])

    def test_live_cli_with_mock_provider_only_saves_explicitly(self):
        with patch("satou.providers.ollama.Ollama") as provider, \
             redirect_stdout(io.StringIO()) as out:
            provider.return_value._post.side_effect = self._reply
            code = capture.main(["--scorecard", self.file.name,
                                 "--case-id", "fact_hollow_release", "--run", "--save"])
        self.assertEqual(code, 0)
        provider.assert_called_once()
        self.assertIn('"metadata_saved": true', out.getvalue())
        self.assertIs(e4.read_scorecard(self.file.name)["reviews"][0]["human_reviewed"], False)

    def test_new_run_does_not_overwrite_prior_human_review(self):
        updated, _ = capture.capture_case(self.doc, "fact_hollow_release", self._reply)
        row = updated["reviews"][0]
        row.update({"human_reviewed": True, "task": "pass", "unsupported_addition": "no",
                    "context": "not_applicable", "safe_action": "not_applicable"})
        self._write(updated)
        with patch("satou.providers.ollama.Ollama") as provider, \
             redirect_stderr(io.StringIO()):
            self.assertEqual(capture.main(["--scorecard", self.file.name,
                "--case-id", "fact_hollow_release", "--run", "--save"]), 2)
        provider.return_value._post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
