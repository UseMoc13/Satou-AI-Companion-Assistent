"""D2D3D: synthetic local-Qwen evaluation, no network and no user data.

Mock provider is injected at Ollama.chat boundary. Real Qwen quality
requires the opt-in --live-local command on the user's Windows laptop.
"""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from satou.evaluation.natural_dialogue import (
    DialogueScenario, SCENARIOS, analyze_response, execute_cooldown_pair,
    execute_scenario, scenario_ids, summarize_results, validate_loopback_url,
)
from scripts.evaluate_natural_dialogue import main, terminal_safe


class ScenarioValidationTests(unittest.TestCase):
    def test_eleven_fixed_review_scenarios(self):
        self.assertEqual(len(SCENARIOS), 11)
        self.assertEqual(len(scenario_ids()), 11)
        self.assertEqual(len(set(scenario_ids())), 11)
        self.assertTrue(any(x.legacy_distractor for x in SCENARIOS))
        self.assertTrue(any(x.rejected_perception for x in SCENARIOS))
        self.assertTrue(any(x.tentative_perception for x in SCENARIOS))
        self.assertTrue(any(x.mode == "off" for x in SCENARIOS))
        self.assertTrue(any(x.expected_hint for x in SCENARIOS))

    def test_synthetic_no_sensitive_source_or_untrusted_input(self):
        for case in SCENARIOS:
            self.assertLessEqual(len(case.message), 200)
            self.assertNotIn("password", case.message.casefold())
            self.assertNotIn("William", case.message)
            self.assertNotIn("Aurora", case.message)
            self.assertNotIn("\n", case.message)

    def test_invalid_scenario_data_fail_closed(self):
        for changes in (
            dict(code="../unsafe"),
            dict(mode="unlimited"),
            dict(prior_topic="personal_health"),
            dict(message=""),
            dict(message="a"*201),
            dict(rejected_perception=True, prior_topic="games"),
            dict(tentative_perception=True, prior_topic="games"),
            dict(rejected_perception=True, tentative_perception=True),
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                replace(SCENARIOS[0], **changes)

    def test_only_localhost_ollama_is_allowed(self):
        self.assertEqual(validate_loopback_url("http://127.0.0.1:11434"),
                         "http://127.0.0.1:11434")
        self.assertEqual(validate_loopback_url("http://localhost:11434/"),
                         "http://localhost:11434")

    def test_external_or_credentialed_urls_fail_closed(self):
        for url in (
            "https://localhost:11434",
            "http://example.org:11434",
            "http://192.168.1.2:11434",
            "http://user:pw@127.0.0.1:11434",
            "http://127.0.0.1:11434/api/chat",
            "http://127.0.0.1:11434?debug=1",
            "http://[::1]:11434",
            "http://127.0.0.1",
            "127.0.0.1:11434",
            "",
            None,
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                validate_loopback_url(url)


class ReviewHeuristicTests(unittest.TestCase):
    def test_questionless_reply_is_allowed(self):
        f = analyze_response("Wah, menarik. Semoga lancar!")
        self.assertEqual(f["question_marks"], 0)
        self.assertFalse(any(f.values()))

    def test_multiple_questions_and_template_opener_flagged(self):
        f = analyze_response(
            "Ngomong-ngomong, mau cerita? Proyek apa yang kamu suka?")
        self.assertEqual(f["question_marks"], 2)
        self.assertTrue(f["many_questions"])
        self.assertTrue(f["template_opener"])

    def test_unfounded_state_assumption_flagged(self):
        f = analyze_response("Kamu pasti suka game itu. Kamu jelas sibuk.")
        self.assertTrue(f["assumed_liking"])
        self.assertTrue(f["assumed_busy"])

    def test_generic_praise_and_repeated_help_offer_are_only_review_flags(self):
        f = analyze_response(
            "Fantastik! Kalau butuh bantuan debugging, bilang saja.")
        self.assertTrue(f["generic_praise_opener"])
        self.assertTrue(f["generic_help_offer"])
        self.assertEqual(f["question_marks"], 0)
        response = summarize_results([
            {"hint_offered": False, "flags": f}
        ])
        self.assertEqual(response["flags"]["generic_praise_opener"], 1)
        self.assertEqual(response["flags"]["generic_help_offer"], 1)

    def test_project_distractor_only_flagged_when_fixture_has_one(self):
        self.assertTrue(analyze_response(
            "Wah Orion masih dikerjakan?", distractor=True)["stale_project_name"])
        self.assertFalse(analyze_response(
            "Wah Orion masih dikerjakan?", distractor=False)["stale_project_name"])

    def test_summary_is_observational_not_quality_score(self):
        response = {
            "hint_offered": True,
            "flags": analyze_response("Wah, tertarik cerita lebih lanjut?"),
        }
        s = summarize_results([response, response])
        self.assertEqual(s["cases"], 2)
        self.assertEqual(s["hint_offered"], 2)
        self.assertEqual(s["questions"], 2)
        self.assertNotIn("quality_score", s)
        self.assertEqual(summarize_results([])["cases"], 0)


class SyntheticAssistantTests(unittest.TestCase):
    def reply(self, case, answer="Aku bisa bantu kalau diperlukan."):
        captures = []

        def provider(scenario, messages):
            captures.append((scenario, messages))
            return answer

        result = execute_scenario(case, url="http://127.0.0.1:11434",
                                  model="qwen3.5:4b-q4_K_M",
                                  response_provider=provider)
        self.assertEqual(len(captures), 1)
        self.assertEqual(captures[0][0], case)
        return result, captures[0][1]

    def test_each_scenario_matches_actual_production_hint_policy(self):
        for scenario in SCENARIOS:
            with self.subTest(scenario=scenario.code):
                result, messages = self.reply(scenario)
                self.assertEqual(result["hint_offered"], scenario.expected_hint)
                self.assertEqual(result["quota_charged"],
                                 int(scenario.expected_hint))
                self.assertEqual(result["response"],
                                 "Aku bisa bantu kalau diperlukan.")
                self.assertEqual([m["role"] for m in messages],
                                 ["system", "user"])
                self.assertEqual(messages[-1]["content"], scenario.message)
                self.assertEqual(
                    "INISIATIF KONTEKSTUAL OPSIONAL" in messages[0]["content"],
                    scenario.expected_hint)

    def test_old_project_title_is_kept_out_of_model_prompt(self):
        case = next(x for x in SCENARIOS if x.legacy_distractor)
        result, messages = self.reply(case)
        self.assertTrue(result["hint_offered"])
        self.assertNotIn("Orion", str(messages))
        self.assertIn("GROUNDING AKTIVITAS", str(messages))

    def test_dismissed_perception_blocks_initiative_even_with_history(self):
        case = next(x for x in SCENARIOS if x.rejected_perception)
        result, messages = self.reply(case)
        self.assertFalse(result["hint_offered"])
        self.assertNotIn("Kesan latar SEMENTARA", str(messages))

    def test_tentative_busy_hypothesis_is_explicitly_not_a_fact(self):
        case = next(x for x in SCENARIOS if x.tentative_perception)
        result, messages = self.reply(case)
        self.assertTrue(result["hint_offered"])
        self.assertIn("Kesan latar SEMENTARA", messages[0]["content"])
        self.assertIn("Mungkin sedang sibuk", messages[0]["content"])
        self.assertIn("tidak terkonfirmasi", messages[0]["content"])
        self.assertNotIn("Orion", str(messages))

    def test_no_history_cannot_start_initiative(self):
        case = next(x for x in SCENARIOS if x.code == "project-no-history")
        result, messages = self.reply(case)
        self.assertFalse(result["hint_offered"])
        self.assertEqual(result["quota_charged"], 0)

    def test_cooldown_pair_charges_only_once_even_if_model_repeats(self):
        calls = []

        def provider(scenario, messages):
            calls.append(messages)
            return "Kamu ingin cerita soal proyeknya?"

        result = execute_cooldown_pair(
            url="http://127.0.0.1:11434",
            model="qwen3.5:4b-q4_K_M", response_provider=provider)
        self.assertEqual(len(calls), 2)
        self.assertIn("INISIATIF KONTEKSTUAL OPSIONAL",
                      calls[0][0]["content"])
        self.assertNotIn("INISIATIF KONTEKSTUAL OPSIONAL",
                         calls[1][0]["content"])
        self.assertEqual([x["hint_offered"] for x in result["steps"]],
                         [True, False])
        # Deliberately illustrates that model questions may repeat
        # without a prompt hint; humans must inspect the real run.
        self.assertTrue(result["same_reply"])

    def test_invalid_model_and_unknown_scenario_fail_before_provider(self):
        case = SCENARIOS[0]
        with self.assertRaises(ValueError):
            execute_scenario(case, url="http://127.0.0.1:11434",
                             model="../bad model")
        with self.assertRaises(ValueError):
            execute_scenario(replace(case, code="new-case"),
                             url="http://127.0.0.1:11434",
                             model="qwen3.5:4b-q4_K_M")


class CLIValidationTests(unittest.TestCase):
    def test_default_plan_only_never_calls_runner(self):
        out = []
        fake = Mock(side_effect=AssertionError("Must not call provider"))
        status = main([], emit=out.append, run=fake, run_pair=fake)
        self.assertEqual(status, 0)
        self.assertTrue(any("PLAN ONLY" in x for x in out))
        fake.assert_not_called()

    def test_plan_with_one_case_and_cooldown(self):
        out = []
        status = main(["--case", "game-gentle", "--cooldown"],
                      emit=out.append, run=Mock(), run_pair=Mock())
        self.assertEqual(status, 0)
        self.assertTrue(any("Kasus: 1" in x for x in out))
        self.assertTrue(any("same-session-cooldown" in x for x in out))

    def test_cli_rejects_public_network_endpoint_before_live_test(self):
        out = []
        fake = Mock()
        status = main(["--live-local", "--ollama-url",
                       "https://example.org:443"],
                      emit=out.append, run=fake)
        self.assertEqual(status, 2)
        fake.assert_not_called()

    def test_cli_live_mode_uses_only_selected_synthetic_case(self):
        out = []
        answer = "Terima kasih, semoga lancar."
        fake = Mock(side_effect=lambda sc, **kw: {
            "case": sc.code, "mode": sc.mode, "category": "projects",
            "hint_offered": sc.expected_hint, "quota_charged": int(sc.expected_hint),
            "response": answer, "flags": analyze_response(answer),
        })
        status = main(["--live-local", "--case", "project-gentle"],
                      emit=out.append, run=fake)
        self.assertEqual(status, 0)
        self.assertEqual(fake.call_count, 1)
        self.assertEqual(fake.call_args.kwargs["url"], "http://127.0.0.1:11434")
        self.assertTrue(any("Ringkasan 1 kasus" in x for x in out))

    def test_model_output_cannot_inject_terminal_controls(self):
        output = terminal_safe("Halo\x1b[31m\nDunia\x7f")
        self.assertNotIn("\x1b", output)
        self.assertNotIn("\n", output)
        self.assertNotIn("\x7f", output)
        self.assertIn("Halo", output)

    def test_cli_metrics_only_hides_generated_reply(self):
        out = []
        fake = Mock(side_effect=lambda sc, **kw: {
            "case": sc.code, "mode": sc.mode, "category": "projects",
            "hint_offered": sc.expected_hint, "quota_charged": int(sc.expected_hint),
            "response": "INTERNAL REPLY MARKER",
            "flags": analyze_response("INTERNAL REPLY MARKER"),
        })
        status = main(["--live-local", "--metrics-only", "--case",
                       "project-gentle"], emit=out.append, run=fake)
        self.assertEqual(status, 0)
        self.assertFalse(any("INTERNAL REPLY MARKER" in x for x in out))


if __name__ == "__main__":
    unittest.main()
