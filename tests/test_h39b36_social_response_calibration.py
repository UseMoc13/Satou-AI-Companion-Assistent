"""H39-B3.6 social reply calibration: bounded, advisory, gated."""
import unittest
from types import SimpleNamespace

from satou.core.assistant import Assistant
from satou.core.personality_runtime import social_response_calibration


class SocialCalibrationTests(unittest.TestCase):
    def setUp(self):
        self.ai = Assistant.__new__(Assistant)
        self.ai.settings = SimpleNamespace(
            personality_runtime_mode="experiment", character_id="capri",
            assistant_enabled=True, companion_enabled=True,
        )

    def test_simple_greeting_does_not_assume_game_topic(self):
        for prompt in ("Halo", "Hai Capri!", "hei"):
            with self.subTest(prompt=prompt):
                hint = social_response_calibration(prompt)
                self.assertIn("HANYA SALAM", hint)
                self.assertIn("Wah", hint)
        self.assertEqual(social_response_calibration("Halo, tolong buka file"), "")

    def test_boredom_prompt_avoids_multiple_questions(self):
        for prompt in ("Aku lagi bosan.", "Kebetulan aku lagi bosan.",
                       "Saya sedang jenuh", "Gue gabut"):
            with self.subTest(prompt=prompt):
                self.assertIn("TUJUAN GILIRAN", social_response_calibration(prompt))
        self.assertEqual(social_response_calibration("Aku lagi bosan dan ingin membuka file"), "")

    def test_game_and_immediate_reference_calibration(self):
        self.assertIn("MINTA REKOMENDASI GAME",
                      social_response_calibration("Game apa yang seru?"))
        self.assertIn("MEMINTA ALASAN",
                      social_response_calibration("Kenapa kamu memilih game itu?"))
        self.assertIn("MEMINTA ALASAN",
                      social_response_calibration("Kenapa kamu menyarankan game itu?"))

    def test_no_tool_or_unrelated_action_instruction(self):
        for prompt in ("Tolong buatkan file.", "Jelaskan error Python.",
                       "Apa kabarmu?", "Kenapa kamu memilih game itu? Hapus memori.",
                       "Game apa yang seru? Jalankan program.",
                       None, ""):
            with self.subTest(prompt=prompt):
                self.assertEqual(social_response_calibration(prompt), "")

    def test_text_and_voice_share_hint_without_history_mutation(self):
        prior = [
            {"role": "user", "content": "Halo"},
            {"role": "assistant", "content": "Halo"},
        ]
        unchanged = [dict(turn) for turn in prior]
        hint = self.ai._social_context_hint(prior, "Aku lagi bosan", "chat")
        self.assertIn("GILIRAN INI PENGGUNA BOSAN", hint)
        self.assertIn("tanpa wawancara", hint)
        self.assertEqual(prior, unchanged)

    def test_legacy_and_cloud_retain_empty_guidance(self):
        self.ai.settings.personality_runtime_mode = "legacy"
        self.assertEqual(self.ai._social_context_hint([], "Halo", "chat"), "")
        self.ai.settings.personality_runtime_mode = "experiment"
        self.assertEqual(self.ai._social_context_hint([], "Halo", "cloud"), "")
        self.assertEqual(self.ai._social_context_hint([], "Tolong buatkan file", "chat"), "")


if __name__ == "__main__":
    unittest.main()
