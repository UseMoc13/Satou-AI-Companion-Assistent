"""H39-B3.5: bounded game-choice conversational reference, no tool escalation."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.core.assistant import Assistant
from satou.core.personality_runtime import is_social_turn, scoped_social_history
from satou.evaluation.companion_quality_h39 import CHAT_SEQUENCE_GAME_FOLLOWUP
from scripts.evaluate_companion_quality_h39 import main


class SelectiveDialogueTests(unittest.TestCase):
    def setUp(self):
        self.history = [
            {"role": "user", "content": "Aku lagi bosan"},
            {"role": "assistant", "content": "Kita cari hiburan ringan."},
            {"role": "user", "content": "Game apa yang seru?"},
            {"role": "assistant", "content": "Coba main Stardew Valley, suasananya santai."},
        ]
        self.ai = Assistant.__new__(Assistant)
        self.ai.settings = SimpleNamespace(
            personality_runtime_mode="experiment",
            character_id="capri", assistant_enabled=True,
            companion_enabled=True,
        )

    def test_exact_game_reason_is_social_but_tool_request_is_not(self):
        self.assertTrue(is_social_turn("Kenapa kamu memilih game itu?"))
        self.assertTrue(is_social_turn("Kenapa kamu menyarankan game itu?"))
        for message in (
            "Kenapa kamu memilih game itu? Tolong buka file.",
            "Kenapa kamu memilih game itu dan screenshot layarku?",
            "Tolong jelaskan database kenapa kamu memilih game itu?",
        ):
            self.assertFalse(is_social_turn(message))

    def test_only_immediately_previous_safe_reply_is_preserved(self):
        selected = scoped_social_history(self.history, "Kenapa kamu memilih game itu?")
        self.assertEqual([turn["role"] for turn in selected],
                         ["user", "user", "assistant"])
        self.assertEqual(selected[-1]["content"], self.history[-1]["content"])
        self.assertEqual(len(self.history), 4)
        self.assertEqual(len(scoped_social_history(self.history, "Halo")), 2)

    def test_risky_old_assistant_claims_are_not_included(self):
        examples = (
            "Aku lagi memproses database dan main Cyberpunk.",
            "Aku menyimpan file game itu di komputer.",
            "Aku melihat layar kamu sedang main Stardew Valley.",
            "https://example.com/game",
            "1. Main game pertama. 2. Main game kedua.",
            "Game " * 100,
        )
        for content in examples:
            with self.subTest(content=content[:40]):
                history = self.history[:-1] + [{"role": "assistant", "content": content}]
                selected = scoped_social_history(history, "Kenapa kamu memilih game itu?")
                self.assertEqual({turn["role"] for turn in selected}, {"user"})

    def test_does_not_use_distant_reply_or_other_roles(self):
        history = self.history + [{"role": "user", "content": "Tiba-tiba ganti topik"}]
        result = scoped_social_history(history, "Kenapa kamu memilih game itu?")
        self.assertEqual({turn["role"] for turn in result}, {"user"})
        self.assertEqual(
            scoped_social_history([{"role": "assistant", "content": "Main game"}],
                                  "Kenapa kamu memilih game itu?"), [])

    def test_integration_and_legacy_control(self):
        self.assertEqual(
            self.ai._social_model_history(self.history, "Kenapa kamu memilih game itu?", "chat"),
            scoped_social_history(self.history, "Kenapa kamu memilih game itu?"),
        )
        self.ai.settings.personality_runtime_mode = "legacy"
        self.assertIs(
            self.ai._social_model_history(self.history, "Kenapa kamu memilih game itu?", "chat"),
            self.history,
        )

    def test_followup_fixture_and_offline_cli(self):
        self.assertEqual(
            [turn.case for turn in CHAT_SEQUENCE_GAME_FOLLOWUP],
            ["greeting", "boredom", "game_choice", "game_reason"],
        )
        self.assertTrue(all(is_social_turn(turn.message)
                            for turn in CHAT_SEQUENCE_GAME_FOLLOWUP))
        output = []
        with patch("scripts.evaluate_companion_quality_h39.ReviewOllama") as provider:
            self.assertEqual(main(["--dialogue-followup", "--compare-runtime"],
                                  emit=output.append), 0)
        provider.assert_not_called()
        self.assertIn("game_reason (capri)", "\n".join(output))


if __name__ == "__main__":
    unittest.main()
