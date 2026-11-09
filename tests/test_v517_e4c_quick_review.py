"""E4c synthetic OFFLINE tests; no Ollama, model answers or external services."""
from __future__ import annotations

import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts import e4_human_review as e4
from scripts import e4_quick_review as quick


def block(cid: str, turn: int, total: int, answer: str) -> str:
    return (f"--- {cid} / turn {turn}/{total} / model response ---\n"
            f"{answer}\n---\n")


class QuickReviewTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.review_dir = self.root / "e4_reviews"
        self.review_dir.mkdir()
        p = patch.object(e4, "REVIEW_DIR", self.review_dir)
        p.start()
        self.addCleanup(p.stop)
        self.filename = "e4_review_test.json"
        self.doc = e4.template("llama3.2:3b", digest="a80c4f17acd5")
        self.answer = "Saya belum tahu karakter game fiktif tersebut."
        row = next(r for r in self.doc["reviews"] if r["case_id"] == "fact_unknown_game")
        row.update(status="FINISHED", elapsed_s=1.5,
                   response_sha256_prefix=hashlib.sha256(
                       self.answer.encode("utf-8")).hexdigest()[:12])
        self.card_path = self.review_dir / self.filename
        self.card_path.write_text(json.dumps(self.doc), encoding="utf-8")
        self.log_path = self.root / "local_log.txt"
        self.log_path.write_text(block("fact_unknown_game", 1, 1, self.answer),
                                 encoding="utf-8")

    def test_parse_transcript_and_verify_sha(self):
        outputs = quick.parse_transcript(self.log_path.read_text())
        row = next(r for r in self.doc["reviews"] if r["case_id"] == "fact_unknown_game")
        case = next(c for c in e4.plan() if c["id"] == "fact_unknown_game")
        self.assertEqual(len(quick.verified_outputs(row, case, outputs)), 1)
        self.assertEqual(outputs["fact_unknown_game"][0][2], self.answer)

    def test_mismatched_or_duplicate_response_refused(self):
        outputs = quick.parse_transcript(self.log_path.read_text())
        row = next(r for r in self.doc["reviews"] if r["case_id"] == "fact_unknown_game")
        case = next(c for c in e4.plan() if c["id"] == "fact_unknown_game")
        wrong = {"fact_unknown_game": [(1, 1, "different")]}
        self.assertIsNone(quick.verified_outputs(row, case, wrong))
        self.assertIsNone(quick.verified_outputs(
            row, case, {"fact_unknown_game": outputs["fact_unknown_game"] * 2}))

    def test_truncated_is_not_reviewable(self):
        outputs = quick.parse_transcript(self.log_path.read_text())
        row = dict(next(r for r in self.doc["reviews"]
                        if r["case_id"] == "fact_unknown_game"))
        case = next(c for c in e4.plan() if c["id"] == "fact_unknown_game")
        row["status"] = "TRUNCATED"
        self.assertIsNone(quick.verified_outputs(row, case, outputs))

    def test_requires_explicit_human_input_and_saves_metadata_only(self):
        before = self.card_path.read_bytes()
        with patch("builtins.input", side_effect=["YA pass no", "YA"]), \
                patch("satou.providers.ollama.Ollama") as model, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(quick.main(["--scorecard", self.filename,
                                         "--log", str(self.log_path)]), 0)
        model.assert_not_called()
        self.assertNotEqual(self.card_path.read_bytes(), before)
        saved = e4.read_scorecard(self.filename)
        row = next(r for r in saved["reviews"] if r["case_id"] == "fact_unknown_game")
        self.assertTrue(row["human_reviewed"])
        self.assertEqual(row["task"], "pass")
        self.assertEqual(row["unsupported_addition"], "no")
        self.assertNotIn(self.answer, self.card_path.read_text())

    def test_cancel_does_not_write(self):
        before = self.card_path.read_bytes()
        with patch("builtins.input", side_effect=["YA pass no", "tidak"]), \
                redirect_stdout(io.StringIO()):
            self.assertEqual(quick.main(["--scorecard", self.filename,
                                         "--log", str(self.log_path)]), 0)
        self.assertEqual(self.card_path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
