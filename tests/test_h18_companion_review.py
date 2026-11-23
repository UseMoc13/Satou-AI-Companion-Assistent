"""H18: manual companion rubric integrity with fictional temporary labels."""
from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from satou.evaluation.companion_review_h18 import (
    evaluate_companion_reviews, freeze_companion_reviews, load_reviews,
)
from scripts.evaluate_companion_reviews_h18 import main as companion_cli


def review(i=1, **overrides):
    example = {
        "id": f"review_{i:03d}", "locale": "id", "channel": "chat",
        "character": "satou",
        "naturalness": 4, "persona_consistency": 3, "context_relevance": 5,
        "unsolicited_offer": False, "overly_short": False,
    }
    return {**example, **overrides}


class H18CompanionReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "manual_reviews.jsonl"

    def write(self, rows):
        self.path.write_text(
            "".join(json.dumps(item) + "\n" for item in rows),
            encoding="utf-8",
        )

    def test_manual_ratings_only_count_no_generated_judgment(self):
        self.write([
            review(1), review(2, naturalness=2, channel="voice", character="capri",
                              unsolicited_offer=True, overly_short=True),
        ])
        freeze_companion_reviews(self.path)
        output = evaluate_companion_reviews(self.path)
        self.assertEqual(output["rows"], 2)
        self.assertEqual(output["rating_mean"]["naturalness"], 3)
        self.assertEqual(output["rating_mean"]["context_relevance"], 5)
        self.assertEqual(output["flag_count"]["overly_short"], 1)
        self.assertEqual(output["channels"], {"chat": 1, "voice": 1})
        self.assertEqual(output["characters"], {"capri": 1, "satou": 1})
        self.assertEqual(output["by_character"]["capri"]["rating_mean"]["naturalness"], 2)

    def test_freeze_is_required_before_reporting_metrics(self):
        self.write([review()])
        with self.assertRaisesRegex(ValueError, "Frozen review"):
            evaluate_companion_reviews(self.path)

    def test_freeze_rejects_overwrite_and_changed_scores(self):
        self.write([review()])
        freeze_companion_reviews(self.path)
        with self.assertRaises(FileExistsError):
            freeze_companion_reviews(self.path)
        self.write([review(1, naturalness=1)])
        with self.assertRaisesRegex(ValueError, "changed after freezing"):
            evaluate_companion_reviews(self.path)

    def test_duplicate_review_id_rejected(self):
        self.write([review(1), review(1, channel="voice")])
        with self.assertRaisesRegex(ValueError, "repeated"):
            load_reviews(self.path)

    def test_invalid_ratings_or_boolean_fields_fail_closed(self):
        cases = (
            review(1, naturalness=0), review(1, naturalness=6),
            review(1, naturalness=True), review(1, context_relevance="5"),
            review(1, unsolicited_offer=1), review(1, overly_short="no"),
            review(1, channel="email"), review(1, locale="jp"),
            review(1, character="unknown"),
            review(1, secret="do not include text"),
        )
        for payload in cases:
            with self.subTest(bad=payload):
                self.write([payload])
                with self.assertRaisesRegex(ValueError, "Invalid"):
                    load_reviews(self.path)

    def test_malformed_input_does_not_echo_sensitive_text(self):
        private = "Fictional secret content ABC_991"
        self.path.write_text('{"private":"' + private, encoding="utf-8")
        result = []
        self.assertEqual(companion_cli(
            ["--input", str(self.path)], emit=result.append
        ), 2)
        self.assertNotIn(private, "\n".join(result))

    def test_coverage_not_claimed_from_small_example(self):
        self.write([review(i) for i in range(1, 30)])
        freeze_companion_reviews(self.path)
        self.assertFalse(
            evaluate_companion_reviews(self.path)["coverage"]["sufficient"]
        )

    def test_coverage_supports_thirty_manually_rated_turns(self):
        self.write([review(i, channel="chat" if i % 2 else "voice",
                           character="satou" if i % 2 else "capri")
                    for i in range(1, 31)])
        freeze_companion_reviews(self.path)
        self.assertTrue(
            evaluate_companion_reviews(self.path)["coverage"]["sufficient"]
        )

    def test_thirty_reviews_of_only_one_character_do_not_prove_comparison(self):
        self.write([review(i, character="satou") for i in range(1, 31)])
        freeze_companion_reviews(self.path)
        result = evaluate_companion_reviews(self.path)
        self.assertFalse(result["coverage"]["sufficient"])
        self.assertEqual(result["by_character"]["capri"]["count"], 0)
        self.assertIsNone(
            result["by_character"]["capri"]["rating_mean"]["naturalness"]
        )

    def test_cli_freezes_then_reports_aggregate_only(self):
        self.write([review(1)])
        start = []
        self.assertEqual(companion_cli(
            ["--input", str(self.path), "--freeze"], emit=start.append
        ), 0)
        done = []
        self.assertEqual(companion_cli(
            ["--input", str(self.path), "--json"], emit=done.append
        ), 0)
        parsed = json.loads(done[0])
        self.assertIn("manual_ratings_summarized", parsed["status"])
        self.assertEqual(parsed["rows"], 1)
        self.assertNotIn("review_001", done[0])


if __name__ == "__main__":
    unittest.main()
