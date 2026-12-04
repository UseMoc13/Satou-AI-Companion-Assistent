"""H39-B3.13: explicit distinct turn purpose for natural companion dialogue."""
import unittest
from types import SimpleNamespace

from satou.core.assistant import Assistant
from satou.core.personality_runtime import social_response_calibration


class TurnPurposeTests(unittest.TestCase):
    def setUp(self):
        self.ai = Assistant.__new__(Assistant)
        self.ai.settings = SimpleNamespace(
            personality_runtime_mode="experiment", character_id="capri",
            assistant_enabled=True, companion_enabled=True,
        )

    def test_boredom_turn_does_not_force_interrogation(self):
        cue = social_response_calibration("Aku lagi bosan.")
        self.assertIn("TUJUAN GILIRAN", cue)
        self.assertIn("tak perlu memberi pertanyaan", cue)
        self.assertNotIn("rekomendasikan Stardew", cue)

    def test_recommendation_choose_one_move_not_both(self):
        cue = social_response_calibration("Game apa yang seru?")
        self.assertIn("sebut satu game", cue)
        self.assertIn("ATAU ajukan satu pertanyaan", cue)
        self.assertIn("Jangan lakukan keduanya", cue)
        self.assertIn("Tidak perlu mengulang reaksi kebosanan", cue)

    def test_reason_is_followup_not_new_recommendation(self):
        cue = social_response_calibration("Kenapa kamu memilih game itu?")
        self.assertIn("Ini lanjutan", cue)
        self.assertIn("jelaskan alasan", cue)
        self.assertIn("tidak perlu menyarankan ulang", cue)
        self.assertIn("Bila belum ada pilihan", cue)

    def test_tool_and_legacy_paths_not_affected(self):
        self.assertEqual(
            self.ai._social_context_hint([], "Tolong cari game di web", "chat"), "")
        self.ai.settings.personality_runtime_mode = "legacy"
        self.assertEqual(
            self.ai._social_context_hint([], "Game apa yang seru?", "chat"), "")
        self.ai.settings.personality_runtime_mode = "experiment"
        self.assertEqual(
            self.ai._social_context_hint([], "Game apa yang seru?", "cloud"), "")


if __name__ == "__main__":
    unittest.main()
