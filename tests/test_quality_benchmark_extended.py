"""v5.17-A2 extended public benchmark suite: offline tests only."""
from __future__ import annotations

import hashlib
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import Mock, patch

from scripts.quality_benchmark import SUITES, load_cases, main, run_case


def response(content: str, reason: str | None = "stop") -> dict:
    return {
        "message": {"role": "assistant", "content": content},
        "done_reason": reason,
        "eval_count": 10,
        "prompt_eval_count": 40,
    }


class ExtendedFixtureTests(unittest.TestCase):
    def test_extended_suite_has_60_public_cases_across_seven_categories(self):
        cases = load_cases(SUITES["v2"])
        self.assertEqual(len(cases), 60)
        counts = {}
        for case in cases:
            counts[case["category"]] = counts.get(case["category"], 0) + 1
            self.assertIs(case["human_review_required"], True)
        self.assertEqual(counts, {
            "facts": 12, "reasoning": 8, "coding": 12,
            "context": 12, "companion": 6, "tools": 6, "voice": 4,
        })

    def test_baseline_suite_untouched_and_extended_prefix_identical(self):
        original = load_cases(SUITES["v1"])
        extended = load_cases(SUITES["v2"])
        self.assertEqual(len(original), 26)
        self.assertEqual(extended[:len(original)], original)

    def test_offline_extended_listing_never_calls_ollama(self):
        with patch("satou.providers.ollama.Ollama") as model, \
             redirect_stdout(io.StringIO()) as output:
            result = main(["--suite", "v2", "--limit", "60"])
        self.assertEqual(result, 0)
        model.assert_not_called()
        self.assertIn("suite=v2 fixtures=60 selected=60", output.getvalue())
        self.assertIn("OFFLINE_LIST", output.getvalue())

    def test_arbitrary_fixture_path_is_not_an_option(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main(["--suite", "../private.db"])


class ExtendedRunnerTests(unittest.TestCase):
    def test_all_turn_responses_are_visible_only_when_opted_in(self):
        case = next(c for c in load_cases(SUITES["v2"])
                    if c["id"] == "context_game_back")
        stub = Mock(side_effect=[
            response("Hollow Knight."),
            response("Migration mengubah skema database."),
            response("Game Hollow Knight."),
        ])
        with redirect_stdout(io.StringIO()) as output:
            row = run_case(case, "qwen3:4b", stub, show_answers=True)
        self.assertEqual(row["status"], "FINISHED")
        text = output.getvalue()
        self.assertIn("turn 1/3", text)
        self.assertIn("turn 2/3", text)
        self.assertIn("turn 3/3", text)
        self.assertNotIn("Migration mengubah", json.dumps(row))

    def test_unknown_reason_in_earlier_turn_is_not_confirmed_finished(self):
        case = next(c for c in load_cases(SUITES["v1"])
                    if c["id"] == "context_game_back")
        stub = Mock(side_effect=[
            response("Awal", None),
            response("Tengah", "stop"),
            response("Akhir", "stop"),
        ])
        row = run_case(case, "qwen3:4b", stub)
        self.assertEqual(row["status"], "FINISHED_UNCONFIRMED_REASON")

    def test_run_summary_pins_suite_and_inference_profile(self):
        fake = Mock()
        fake._post.return_value = response("Team Cherry")
        with patch("satou.providers.ollama.Ollama", return_value=fake), \
             redirect_stdout(io.StringIO()) as output:
            rc = main([
                "--suite", "v2", "--run", "--model", "qwen3:4b",
                "--limit", "1", "--num-ctx", "4096", "--max-tokens", "256",
            ])
        self.assertEqual(rc, 0)
        rows = [json.loads(line) for line in output.getvalue().splitlines()
                if line.startswith("{")]
        summary = rows[-1]
        self.assertEqual(summary["model"], "qwen3:4b")
        self.assertEqual(summary["suite"], "v2")
        self.assertEqual(summary["num_ctx"], 4096)
        self.assertEqual(summary["num_predict"], 256)
        self.assertIs(summary["think"], False)
        self.assertEqual(summary["keep_alive"], "30m")
        self.assertEqual(summary["fixture_sha256"],
                         hashlib.sha256(SUITES["v2"].read_bytes()).hexdigest())
        self.assertIsNone(summary["score"])


if __name__ == "__main__":
    unittest.main()
