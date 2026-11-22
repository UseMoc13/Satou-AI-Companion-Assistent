"""S13-D2D3H1: model cutover and opt-in timing diagnostics (offline)."""
import unittest
from pathlib import Path
from unittest.mock import patch

from satou.settings import ROOT, Settings
from satou.evaluation.natural_dialogue import (
    SCENARIOS, execute_cooldown_pair, execute_scenario,
)
from scripts.evaluate_natural_dialogue import DEFAULT_MODEL, main, make_parser


URL = "http://127.0.0.1:11434"
PROJECT = next(case for case in SCENARIOS if case.code == "project-gentle")


class GemmaBaselineLatencyTests(unittest.TestCase):
    def test_default_example_selects_gemma(self):
        example = (ROOT / ".env.example").read_text(encoding="utf-8")
        self.assertIn("\nSATOU_MODEL_CHAT=gemma3:4b\n", example)

    def test_evaluator_uses_configured_chat_model_by_default(self):
        self.assertEqual(DEFAULT_MODEL, Settings().chat_model)
        self.assertEqual(make_parser().parse_args([]).model, DEFAULT_MODEL)

    def test_explicit_model_override_is_preserved(self):
        args = make_parser().parse_args(["--model", "qwen3.5:4b-q4_K_M"])
        self.assertEqual(args.model, "qwen3.5:4b-q4_K_M")

    def test_original_and_shadow_latency_are_isolated(self):
        count = 0

        def fake_chat(_scenario, _messages):
            nonlocal count
            count += 1
            return ("Ada yang bisa aku bantu?" if count == 1 else
                    "Oh, kamu sedang mengerjakan proyek Python ya.")

        with patch(
            "satou.evaluation.natural_dialogue.perf_counter",
            side_effect=[10.0, 10.250, 11.0, 11.060],
        ):
            result = execute_scenario(
                PROJECT, url=URL, model="gemma3:4b",
                response_provider=fake_chat, shadow_retry=True,
            )

        self.assertEqual(count, 2)
        self.assertAlmostEqual(result["latency_ms"], 250, places=4)
        self.assertAlmostEqual(result["shadow_retry"]["latency_ms"], 60, places=4)
        self.assertEqual(result["response"], "Ada yang bisa aku bantu?")

    def test_cooldown_latencies_are_per_reply(self):
        with patch(
            "satou.evaluation.natural_dialogue.perf_counter",
            side_effect=[10.0, 10.1, 20.0, 20.3],
        ):
            pair = execute_cooldown_pair(
                url=URL, model="gemma3:4b",
                response_provider=lambda _scenario, _messages:
                    "Oke, semoga proyek Python-mu berjalan lancar.",
            )
        self.assertEqual(len(pair["steps"]), 2)
        self.assertAlmostEqual(pair["steps"][0]["latency_ms"], 100, places=4)
        self.assertAlmostEqual(pair["steps"][1]["latency_ms"], 300, places=4)

    def test_cli_latency_flag_remains_opt_in(self):
        self.assertFalse(make_parser().parse_args([]).latency)
        output = []
        def mocked_run(scenario, **kwargs):
            return execute_scenario(
                scenario,
                response_provider=lambda _case, _messages:
                    "Oke, semoga proyek Python-mu berjalan lancar.",
                **kwargs,
            )
        rc = main(
            ["--live-local", "--case", "project-gentle", "--latency",
             "--metrics-only", "--model", "gemma3:4b"],
            emit=output.append, run=mocked_run,
        )
        self.assertEqual(rc, 0)
        self.assertTrue(any("latency_reply_ms=" in line for line in output))
        self.assertTrue(any("Latensi reply: median=" in line for line in output))
        # The report header legitimately includes "Model: gemma3:4b".
        # --metrics-only suppresses response lines, not model metadata.
        self.assertTrue(any("Model: gemma3:4b" in line for line in output))
        self.assertFalse(any(line.startswith("  Model: ") for line in output))
        self.assertFalse(any("Oke, semoga proyek Python-mu" in line for line in output))


if __name__ == "__main__":
    unittest.main()
