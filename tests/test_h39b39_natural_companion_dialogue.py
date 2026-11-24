"""H39-B3.9: conversational freedom without forced lore or invented preference."""
import unittest
from types import SimpleNamespace

from satou.core.assistant import Assistant
from satou.core.personality_runtime import (
    companion_first_prompt, social_response_calibration,
)


class NaturalCompanionDialogueTests(unittest.TestCase):
    def setUp(self):
        self.ai = Assistant.__new__(Assistant)
        self.ai.settings = SimpleNamespace(
            name="Capri", personality_runtime_mode="experiment",
            assistant_enabled=True, companion_enabled=True,
            character_id="capri",
        )

    def test_game_prompt_allows_either_suggestion_or_one_clarification(self):
        hint = social_response_calibration("Game apa yang seru?")
        self.assertIn("MINTA REKOMENDASI GAME", hint)
        self.assertIn("satu pertanyaan", hint)
        self.assertIn("Jangan lakukan keduanya", hint)
        self.assertNotIn("menutup dengan pertanyaan", hint)

    def test_default_personality_not_forced_to_cyberpunk(self):
        for character in ("capri", "satou"):
            with self.subTest(character=character):
                prompt = companion_first_prompt(
                    character.title(), [], character_id=character,
                    use_saved_style=False,
                )
                self.assertIn("Basa-basi singkat", prompt)
                self.assertIn("satu preferensi dulu", prompt)
                self.assertIn("Jangan memaksakan Night City atau Cyberpunk", prompt)
                self.assertIn("hasil tool", prompt)
                self.assertLess(len(prompt), 3200)

    def test_game_recommendation_hint_remains_opt_in(self):
        hint = self.ai._social_context_hint([], "Game apa yang seru?", "chat")
        self.assertIn("satu preferensi", hint)
        self.assertIn("Jangan menggabungkan keduanya", hint)
        self.assertEqual(
            self.ai._social_context_hint([], "Tolong carikan game di web", "chat"), "")
        self.ai.settings.personality_runtime_mode = "legacy"
        self.assertEqual(
            self.ai._social_context_hint([], "Game apa yang seru?", "chat"), "")

    def test_no_automatic_user_preference_or_tool_approval(self):
        hint = social_response_calibration("Game apa yang seru?")
        self.assertIn("Jangan", hint)
        self.assertNotIn("aku sudah mencari", hint.casefold())
        self.assertEqual(social_response_calibration(
            "Game apa yang seru? Hapus catatan."), "")


if __name__ == "__main__":
    unittest.main()
