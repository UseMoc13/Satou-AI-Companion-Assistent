"""S13-D2D3H2: offline-only prompt A/B integrity and CLI regression."""
import unittest

from satou.evaluation.prompt_ab import (
    CHARACTERS, SCRIPTS, VARIANTS, run_variant,
    script_ids, variant_messages,
)
from scripts.evaluate_prompt_ab import main, make_parser


URL = "http://127.0.0.1:11434"
MODEL = "gemma3:4b"


class PromptABTests(unittest.TestCase):
    def test_scripts_are_bounded_and_synthetic(self):
        self.assertEqual(len(script_ids()), len(set(script_ids())))
        self.assertIn("activity-repeat", script_ids())
        self.assertTrue(all(2 <= len(s.turns) <= 5 for s in SCRIPTS))
        self.assertTrue(all(1 <= len(t) <= 200 for s in SCRIPTS
                            for t in s.turns))

    def test_single_policy_keeps_identity_and_original_user_content(self):
        messages = [
            {"role": "system", "content": "ORIGINAL SYSTEM TEST"},
            {"role": "user", "content": "Aku sedang belajar Python."},
        ]
        before = [dict(row) for row in messages]
        current = variant_messages(messages, variant="current", character_id="satou")
        concise = variant_messages(
            messages, variant="single-policy", character_id="capri")
        self.assertEqual(messages, before)
        self.assertEqual(current, before)
        self.assertEqual(concise[-1], before[-1])
        self.assertIn("Capri", concise[0]["content"])
        self.assertIn("persetujuan", concise[0]["content"])
        self.assertIn("jangan", concise[0]["content"].casefold())
        self.assertNotIn("ORIGINAL SYSTEM TEST", concise[0]["content"])

    def test_runner_calls_mock_per_turn_and_does_not_mutate_source(self):
        scenario = next(s for s in SCRIPTS if s.code == "activity-repeat")
        calls = []

        def mock_response(model, messages, **kwargs):
            self.assertEqual(model, MODEL)
            self.assertEqual(messages[-1]["role"], "user")
            calls.append([dict(row) for row in messages])
            return "Oke, aku paham."

        original_turns = scenario.turns
        result = run_variant(
            scenario, variant="single-policy", character_id="satou",
            url=URL, model=MODEL, response_provider=mock_response,
        )
        self.assertEqual(len(calls), len(scenario.turns))
        self.assertEqual(len(result["rows"]), len(scenario.turns))
        self.assertEqual(scenario.turns, original_turns)
        self.assertTrue(all(x["reply"] == "Oke, aku paham."
                            for x in result["rows"]))
        self.assertTrue(all(x["latency_ms"] >= 0 for x in result["rows"]))
        self.assertEqual(len(result["adjacent_similarities"]), 2)
        self.assertTrue(all("Gaya komunikasi:" in call[0]["content"]
                            for call in calls))

    def test_current_variant_keeps_existing_production_prompt(self):
        scenario = next(s for s in SCRIPTS if s.code == "activity-repeat")
        system_prompts = []
        def mocked_chat(_model, messages, **_kwargs):
            system_prompts.append(messages[0]["content"])
            return "Baik, aku dengar."
        result = run_variant(
            scenario, variant="current", character_id="capri",
            url=URL, model=MODEL, response_provider=mocked_chat,
        )
        self.assertEqual(result["character"], "capri")
        self.assertEqual(len(system_prompts), len(scenario.turns))
        # The first two turns are activity updates; later turns may
        # legitimately use different contextual policy guidance.
        self.assertTrue(all("GAYA DIALOG NATURAL" in p for p in system_prompts[:2]))
        self.assertTrue(all("Identitas karakter aktif" in p for p in system_prompts))
        self.assertTrue(all("Capri" in p for p in system_prompts))

    def test_invalid_inputs_rejected_before_model_call(self):
        scenario = SCRIPTS[0]
        args = dict(script=scenario, variant="single-policy",
                    character_id="satou", url=URL, model=MODEL,
                    response_provider=lambda *_args, **_kwargs: "ok")
        with self.assertRaises(ValueError):
            run_variant(**{**args, "url": "https://example.com"})
        with self.assertRaises(ValueError):
            run_variant(**{**args, "model": "bad model id"})
        with self.assertRaises(ValueError):
            run_variant(**{**args, "character_id": "stranger"})
        with self.assertRaises(ValueError):
            variant_messages([], variant="current", character_id="satou")

    def test_cli_plan_is_offline_by_default(self):
        self.assertFalse(make_parser().parse_args([]).live_local)
        emitted = []
        def unexpected_call(*_args, **_kwargs):
            raise AssertionError("Should not call any provider in plan mode")
        code = main(["--script", "activity-repeat", "--character", "both"],
                    emit=emitted.append, runner=unexpected_call)
        self.assertEqual(code, 0)
        self.assertTrue(any("PLAN ONLY" in line for line in emitted))
        self.assertTrue(any("total model calls=12" in line for line in emitted))

    def test_live_cli_reports_both_variants_with_mock(self):
        scenario = next(s for s in SCRIPTS if s.code == "activity-repeat")
        outputs = []
        def mock_run(script, **kwargs):
            self.assertEqual(script, scenario)
            return run_variant(
                script,
                response_provider=lambda *_args, **_kw: "Oh, begitu ya.",
                **kwargs,
            )
        rc = main(["--live-local", "--script", "activity-repeat",
                   "--character", "satou", "--metrics-only"],
                  emit=outputs.append, runner=mock_run)
        self.assertEqual(rc, 0)
        self.assertEqual(sum("variant=current" in line for line in outputs), 1)
        self.assertEqual(sum("variant=single-policy" in line for line in outputs), 1)
        self.assertFalse(any(line.startswith("    AI: ") for line in outputs))


if __name__ == "__main__":
    unittest.main()
