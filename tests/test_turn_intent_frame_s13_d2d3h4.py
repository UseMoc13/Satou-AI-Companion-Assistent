"""S13-D2D3H4: offline-only intent-framed prompt experiment regression."""
import unittest

from satou.evaluation.prompt_ab import (
    SCRIPTS, VARIANTS, run_variant, variant_messages,
)
from satou.evaluation.turn_intent_frame import turn_act, turn_frame
from scripts.evaluate_prompt_ab import main, make_parser

MODEL = "gemma3:4b"
URL = "http://127.0.0.1:11434"


class TurnIntentFrameTests(unittest.TestCase):
    def test_conservative_turn_intents_and_correction_examples(self):
        pairs = (
            ("Aku sedang belajar Python.", "activity_update"),
            ("Aku lagi mengerjakan proyek Python.", "activity_update"),
            ("Ini proyek baru, bukan proyek yang pernah kubahas sebelumnya.", "correction"),
            ("Ini bukan tugas yang kubahas sebelumnya.", "correction"),
            ("Aplikasi ini berbeda dari yang kubahas sebelumnya.", "correction"),
            ("Aku hanya ingin bercerita, belum meminta solusi.", "listening"),
            ("Bisa jelaskan cara membaca traceback Python?", "explicit_help"),
            ("Bisa jelaskan mengapa HTTP 404 muncul saat fetch API?", "explicit_help"),
        )
        for message, expected in pairs:
            with self.subTest(message=message):
                self.assertEqual(turn_act(message), expected)

    def test_quoted_or_oversized_input_does_not_get_special_intent(self):
        self.assertEqual(turn_act('"Aku sedang belajar Python."'), "other")
        self.assertEqual(turn_act("Aku sedang belajar Python." * 40), "other")
        self.assertEqual(turn_act(None), "other")

    def test_frame_is_fixed_not_interpolated_from_user_content(self):
        message = "Aku sedang belajar Python unikRahasiaXYZ."
        act, instruction = turn_frame(message)
        self.assertEqual(act, "activity_update")
        self.assertIn("laporan aktivitas", instruction)
        self.assertNotIn("unikRahasiaXYZ", instruction)
        self.assertLess(len(instruction), 850)

    def test_intent_framed_variant_adds_one_final_system_before_user(self):
        messages = [
            {"role": "system", "content": "BASELINE ORIGINAL"},
            {"role": "user", "content": "Pesan sebelumnya"},
            {"role": "assistant", "content": "Jawaban sebelumnya"},
            {"role": "user", "content": "Aku lagi mengerjakan proyek Python."},
        ]
        snapshot = [dict(item) for item in messages]
        result = variant_messages(
            messages, variant="intent-framed", character_id="satou"
        )
        self.assertEqual(messages, snapshot)
        self.assertEqual(len(result), len(messages) + 1)
        self.assertEqual(result[-1], messages[-1])
        self.assertEqual(result[-2]["role"], "system")
        self.assertIn("laporan aktivitas", result[-2]["content"])
        self.assertIn("Satou", result[0]["content"])
        self.assertNotIn("BASELINE ORIGINAL", result[0]["content"])
        self.assertEqual(result[1:3], messages[1:3])

    def test_h3_balanced_and_h2_current_remain_unchanged(self):
        messages = [
            {"role": "system", "content": "ORIGINAL"},
            {"role": "user", "content": "Aku sedang belajar Python."},
        ]
        self.assertEqual(
            variant_messages(messages, variant="current", character_id="capri"),
            messages,
        )
        balanced = variant_messages(
            messages, variant="balanced-policy", character_id="capri"
        )
        self.assertEqual(len(balanced), len(messages))
        self.assertEqual(balanced[-1], messages[-1])
        self.assertEqual(VARIANTS[:3], ("current", "single-policy", "balanced-policy"))

    def test_heldout_scripts_are_new_and_bounded(self):
        ids = {script.code for script in SCRIPTS}
        self.assertIn("holdout-study", ids)
        self.assertIn("holdout-debug", ids)
        self.assertEqual(len(ids), len(SCRIPTS))
        self.assertTrue(all(len(script.turns) == 3 for script in SCRIPTS))

    def test_mock_provider_sees_turn_specific_system_frame(self):
        script = next(s for s in SCRIPTS if s.code == "project-correction")
        acts = []
        replies = []
        def mocked_chat(model, messages, **_kwargs):
            self.assertEqual(model, MODEL)
            self.assertEqual(messages[-1]["role"], "user")
            self.assertEqual(messages[-2]["role"], "system")
            acts.append(turn_act(messages[-1]["content"]))
            replies.append(messages[-2]["content"])
            return "Oh, aku mengerti maksudmu."
        result = run_variant(
            script, variant="intent-framed", character_id="capri",
            url=URL, model=MODEL, response_provider=mocked_chat,
        )
        self.assertEqual(
            acts, ["activity_update", "correction", "listening"]
        )
        self.assertEqual(
            [row["turn_act"] for row in result["rows"]], acts
        )
        self.assertIn("mengoreksi", replies[1])
        self.assertIn("bercerita", replies[2])
        self.assertEqual(result["character"], "capri")
        self.assertEqual(len(result["rows"]), 3)

    def test_cli_plan_only_and_mocked_live_opt_in(self):
        parser = make_parser()
        self.assertFalse(parser.parse_args([]).live_local)
        self.assertIsNone(parser.parse_args([]).variant)
        output = []
        args = [
            "--script", "holdout-study", "--variant", "balanced-policy",
            "--variant", "intent-framed",
        ]
        self.assertEqual(main(args, emit=output.append), 0)
        self.assertTrue(any("total model calls=6" in line for line in output))
        self.assertTrue(any("PLAN ONLY" in line for line in output))
        seen = []
        def mocked_runner(script, **kwargs):
            seen.append(kwargs["variant"])
            return run_variant(
                script, response_provider=lambda *_args, **_kw: "Baik, kupahami.",
                **kwargs,
            )
        output = []
        self.assertEqual(
            main(["--live-local", *args, "--metrics-only"],
                 emit=output.append, runner=mocked_runner), 0
        )
        self.assertEqual(seen, ["balanced-policy", "intent-framed"])
        self.assertFalse(any(line.startswith("    AI: ") for line in output))


    def test_correction_and_listening_question_flags_cover_nonframed_variant(self):
        script = next(s for s in SCRIPTS if s.code == "project-correction")
        sample = iter(("Menarik.", "Proyek apa ini?", "Ada yang bisa aku bantu?"))
        result = run_variant(
            script, variant="balanced-policy", character_id="satou",
            url=URL, model=MODEL,
            response_provider=lambda *_args, **_kwargs: next(sample),
        )
        self.assertEqual(
            [row["review_act"] for row in result["rows"]],
            ["activity_update", "correction", "listening"],
        )
        self.assertEqual(
            [row["correction_question"] for row in result["rows"]],
            [False, True, False],
        )
        self.assertEqual(
            [row["listening_question"] for row in result["rows"]],
            [False, False, True],
        )
        # Adding manual-review flags must never rewrite the generated text.
        self.assertEqual(result["rows"][1]["reply"], "Proyek apa ini?")

    def test_cli_explicitly_reports_correction_and_listening_flags(self):
        output = []
        def mocked_runner(script, **kwargs):
            answers = iter(("Menarik.", "Proyek apa ini?", "Bisa kubantu?"))
            return run_variant(
                script, response_provider=lambda *_args, **_kwargs: next(answers),
                **kwargs,
            )
        code = main(
            ["--live-local", "--script", "project-correction",
             "--variant", "balanced-policy", "--metrics-only"],
            emit=output.append, runner=mocked_runner,
        )
        self.assertEqual(code, 0)
        self.assertTrue(any("correction_questions=1/1" in line for line in output))
        self.assertTrue(any("listening_questions=1/1" in line for line in output))
        self.assertFalse(any(line.startswith("    AI: ") for line in output))


if __name__ == "__main__":
    unittest.main()
