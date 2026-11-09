"""Synthetic E4d regression tests. Offline only; no model or external network."""
from __future__ import annotations

import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from scripts import e4_human_review as e4
from scripts import e4_exact_capture as exact
from scripts import e4_quick_review as quick


class ExactCaptureTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.review_dir = self.root / "e4_reviews"
        self.review_dir.mkdir()
        self.capture_dir = self.root / "e4_captures"
        for obj, name, replacement in (
            (e4, "REVIEW_DIR", self.review_dir),
            (exact, "CAPTURE_DIR", self.capture_dir),
        ):
            p = patch.object(obj, name, replacement)
            p.start()
            self.addCleanup(p.stop)
        self.name = "e4_review_test.json"
        self.doc = e4.template("llama3.2:3b", digest="a80c4f17acd5")
        self.card = self.review_dir / self.name
        self.card.write_text(json.dumps(self.doc), encoding="utf-8")

    @staticmethod
    def reply(_endpoint, _payload):
        return {
            "done": True, "done_reason": "stop",
            "message": {"role": "assistant", "content": "  Jawaban publik. \n"},
            "eval_count": 5, "prompt_eval_count": 35,
        }

    def _run(self, cid="fact_unknown_game", post=None):
        return exact.capture_exact(
            self.doc, cid, post or self.reply, emit=lambda *_: None
        )

    def _save(self, cid="fact_unknown_game", post=None):
        original = self.card.read_bytes()
        updated, result, artifact = self._run(cid, post)
        filename = exact.save_pair(self.name, original, updated, artifact)
        return updated, result, artifact, filename

    def test_no_provider_or_file_creation_on_default_list(self):
        with patch("satou.providers.ollama.Ollama") as provider, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(exact.main(["--scorecard", self.name]), 0)
        provider.assert_not_called()
        self.assertFalse(self.capture_dir.exists())
        self.assertEqual(e4.read_scorecard(self.name), self.doc)

    def test_run_requires_all_three_explicit_flags_and_case(self):
        bad = [
            ["--scorecard", self.name, "--run"],
            ["--scorecard", self.name, "--run", "--save", "--case-id", "fact_unknown_game"],
            ["--scorecard", self.name, "--run", "--save-answers", "--case-id", "fact_unknown_game"],
            ["--scorecard", self.name, "--run", "--save", "--save-answers"],
        ]
        for args in bad:
            with self.subTest(args=args), redirect_stderr(io.StringIO()), \
                    self.assertRaises(SystemExit):
                exact.main(args)
        self.assertFalse(self.capture_dir.exists())

    def test_exact_capture_matches_sha_after_stripping_not_console_format(self):
        updated, result, artifact = self._run()
        self.assertEqual(result["status"], "FINISHED")
        self.assertEqual(artifact["turn_responses"][0]["answer"], "Jawaban publik.")
        expected = hashlib.sha256("Jawaban publik.".encode()).hexdigest()[:12]
        self.assertEqual(result["response_sha256_prefix"], expected)
        self.assertEqual(artifact["response_sha256_prefix"], expected)
        self.assertFalse(updated["reviews"][1]["human_reviewed"])
        self.assertNotIn("Jawaban publik.", json.dumps(updated))

    def test_capture_all_context_turns_in_order(self):
        inputs = iter(["turn satu", "turn dua", "turn tiga"])
        def post(_e, _p):
            return {"done": True, "done_reason": "stop",
                    "message": {"content": next(inputs)}}
        updated, result, artifact = self._run("context_game_back", post)
        self.assertEqual(result["status"], "FINISHED")
        self.assertEqual([x["answer"] for x in artifact["turn_responses"]],
                         ["turn satu", "turn dua", "turn tiga"])
        original = self.card.read_bytes()
        exact.save_pair(self.name, original, updated, artifact)
        observed = exact.load_capture(e4.read_scorecard(self.name),
            next(r for r in updated["reviews"] if r["case_id"] == "context_game_back"),
            self.name)
        self.assertEqual(len(observed), 3)
        self.assertEqual(observed[-1][2], "turn tiga")

    def test_persists_only_separate_local_capture_no_auto_human_review(self):
        _, result, artifact, filename = self._save()
        self.assertTrue((self.capture_dir / filename).exists())
        card = e4.read_scorecard(self.name)
        row = next(r for r in card["reviews"] if r["case_id"] == "fact_unknown_game")
        self.assertFalse(row["human_reviewed"])
        self.assertEqual(row["status"], "FINISHED")
        self.assertNotIn("Jawaban publik.", self.card.read_text())
        loaded = exact.load_capture(card, row, self.name)
        self.assertEqual(loaded[0][2], "Jawaban publik.")
        self.assertEqual(artifact["scorecard"], None)  # Save populates a copy.

    def test_quick_review_reads_exact_capture_with_manual_approval(self):
        self._save()
        with patch("builtins.input", side_effect=["YA pass no", "YA"]), \
                patch("satou.providers.ollama.Ollama") as provider, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(quick.main(["--scorecard", self.name, "--captures"]), 0)
        provider.assert_not_called()
        card = e4.read_scorecard(self.name)
        row = next(r for r in card["reviews"] if r["case_id"] == "fact_unknown_game")
        self.assertEqual((row["human_reviewed"], row["task"]), (True, "pass"))
        self.assertNotIn("Jawaban publik.", self.card.read_text())

    def test_tampered_capture_is_not_reviewed(self):
        _, _, _, filename = self._save()
        path = self.capture_dir / filename
        data = json.loads(path.read_text())
        data["turn_responses"][0]["answer"] = "Jawaban hasil edit."
        path.write_text(json.dumps(data), encoding="utf-8")
        doc = e4.read_scorecard(self.name)
        row = next(r for r in doc["reviews"] if r["case_id"] == "fact_unknown_game")
        self.assertIsNone(exact.load_capture(doc, row, self.name))

    def test_existing_capture_is_never_overwritten(self):
        updated, _, artifact, _ = self._save()
        before = (self.capture_dir / exact.capture_name(
            self.name, "fact_unknown_game")).read_bytes()
        with self.assertRaises((OSError, ValueError)):
            exact.save_pair(self.name, self.card.read_bytes(), updated, artifact)
        self.assertEqual((self.capture_dir / exact.capture_name(
            self.name, "fact_unknown_game")).read_bytes(), before)

    def test_stale_scorecard_rolls_back_new_capture(self):
        original = self.card.read_bytes()
        updated, _, artifact = self._run()
        self.card.write_bytes(original + b" ")
        with self.assertRaises(ValueError):
            exact.save_pair(self.name, original, updated, artifact)
        self.assertFalse((self.capture_dir / exact.capture_name(
            self.name, "fact_unknown_game")).exists())
        self.assertEqual(self.card.read_bytes(), original + b" ")

    def test_truncated_context_stays_unreviewable(self):
        def short(_e, _p):
            return {"done_reason": "length", "message": {"content": "belum selesai"}}
        updated, result, artifact = self._run("context_task_resume", short)
        self.assertEqual(result["status"], "TRUNCATED")
        exact.save_pair(self.name, self.card.read_bytes(), updated, artifact)
        doc = e4.read_scorecard(self.name)
        row = next(r for r in doc["reviews"] if r["case_id"] == "context_task_resume")
        self.assertIsNone(exact.load_capture(doc, row, self.name))
        self.assertFalse(row["human_reviewed"])

    def test_completed_case_cannot_trigger_second_model_call(self):
        updated, _, _, _ = self._save()
        with self.assertRaises(ValueError):
            exact.capture_exact(updated, "fact_unknown_game",
                                lambda *_: self.fail("unexpected call"))

    def test_live_cli_with_mock_local_provider_saves_exact_capture(self):
        with patch("satou.providers.ollama.Ollama") as provider, \
                redirect_stdout(io.StringIO()) as output:
            provider.return_value._post.side_effect = self.reply
            code = exact.main([
                "--scorecard", self.name, "--case-id", "fact_unknown_game",
                "--run", "--save", "--save-answers"
            ])
        self.assertEqual(code, 0)
        provider.assert_called_once()
        self.assertIn('"exact_capture_saved": true', output.getvalue())
        card = e4.read_scorecard(self.name)
        row = next(r for r in card["reviews"] if r["case_id"] == "fact_unknown_game")
        self.assertEqual(exact.load_capture(card, row, self.name)[0][2],
                         "Jawaban publik.")

    def test_traversal_is_rejected(self):
        for name in ("../e4_review_outside.json", "e4_review_../unsafe.json"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                exact.capture_name(name, "fact_unknown_game")
        with self.assertRaises(ValueError):
            exact.capture_name(self.name, "../escape")


if __name__ == "__main__":
    unittest.main()
