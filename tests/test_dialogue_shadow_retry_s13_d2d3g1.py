"""S13-D2D3G.1 shadow retry remains isolated from the real reply."""
import unittest
from satou.evaluation.natural_dialogue import (
    SCENARIOS, execute_scenario,
)
from scripts.evaluate_natural_dialogue import main


URL = "http://127.0.0.1:11434"
MODEL = "qwen3.5:4b-q4_K_M"
PROJECT = next(s for s in SCENARIOS if s.code == "project-gentle")
HELP = next(s for s in SCENARIOS if s.code == "help-request-no-nudge")


class ShadowRetryTests(unittest.TestCase):
    def test_violation_gets_one_candidate_but_original_is_kept(self):
        calls = []

        def provider(scenario, messages):
            calls.append(messages)
            if len(calls) == 1:
                return "Ada yang bisa aku bantu?"
            return "Oh, kamu sedang mengerjakan proyek Python ya."

        result = execute_scenario(
            PROJECT, url=URL, model=MODEL,
            response_provider=provider, shadow_retry=True)
        self.assertEqual(len(calls), 2)
        self.assertEqual(result["response"], "Ada yang bisa aku bantu?")
        self.assertEqual(result["quota_charged"], 1)
        self.assertTrue(result["policy"]["unprompted_question"])
        self.assertEqual(
            result["shadow_retry"]["candidate"],
            "Oh, kamu sedang mengerjakan proyek Python ya.")
        self.assertFalse(result["shadow_retry"]["policy"]["unprompted_question"])
        self.assertIn("EKSPERIMEN KANDIDAT", str(calls[1]))
        self.assertNotIn("EKSPERIMEN KANDIDAT", str(calls[0]))

    def test_compliant_report_does_not_retry(self):
        calls = []
        def provider(scenario, messages):
            calls.append(messages)
            return "Oh, sedang mengerjakan proyek Python ya."
        result = execute_scenario(
            PROJECT, url=URL, model=MODEL,
            response_provider=provider, shadow_retry=True)
        self.assertEqual(len(calls), 1)
        self.assertIsNone(result["shadow_retry"])

    def test_explicit_help_never_retry(self):
        calls = []
        def provider(scenario, messages):
            calls.append(messages)
            return "Ada bagian yang bisa aku bantu?"
        result = execute_scenario(
            HELP, url=URL, model=MODEL,
            response_provider=provider, shadow_retry=True)
        self.assertEqual(len(calls), 1)
        self.assertIsNone(result["shadow_retry"])

    def test_default_path_is_unchanged(self):
        calls = []
        def provider(scenario, messages):
            calls.append(messages)
            return "Ada yang bisa aku bantu?"
        result = execute_scenario(
            PROJECT, url=URL, model=MODEL, response_provider=provider)
        self.assertEqual(len(calls), 1)
        self.assertIsNone(result["shadow_retry"])

    def test_cli_plan_only_does_not_invoke_model(self):
        calls = []
        self.assertEqual(main(
            ["--case", "project-gentle", "--shadow-retry"],
            emit=lambda x: None,
            run=lambda *a, **kw: calls.append(1)), 0)
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
