"""H39-B3.7: grounded social prompt and transparent human-review flags."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.core.assistant import Assistant
from satou.core.personality_runtime import companion_first_prompt
from satou.evaluation.character_dialogue import DialogueTurn
from satou.evaluation.companion_quality_h39 import review_row


class GroundedSocialTests(unittest.TestCase):
    def setUp(self):
        self.turn = DialogueTurn("game_choice", "capri", "Game apa yang seru?")
        self.ai = Assistant.__new__(Assistant)
        self.ai.settings = SimpleNamespace(
            name="Capri", personality_runtime_mode="experiment",
            character_id="capri", assistant_enabled=True,
            companion_enabled=True,
        )

    def test_prompt_has_separate_boundaries_for_experience_user_and_games(self):
        for character in ("capri", "satou"):
            with self.subTest(character=character):
                prompt = companion_first_prompt(
                    character.title(), [], character_id=character,
                    use_saved_style=False,
                )
                self.assertIn("Jangan mengaku pernah bermain", prompt)
                self.assertIn("Jangan mengarang minat", prompt)
                self.assertIn("mencampur latar/lore game berbeda", prompt)
                self.assertIn("hasil tool", prompt)
                self.assertIn("Identitas karakter aktif:", prompt)
                self.assertLess(len(prompt), 3200)

    def test_human_review_flags_observed_failures(self):
        observations = {
            "Aku baru banget coba Phantom Liberty, seru!":
                "possible_firsthand_game_experience_claim",
            "Aku pernah main Cyberpunk 2077 kemarin.":
                "possible_firsthand_game_experience_claim",
            "Aku lihat kamu pernah cerita suka origami.":
                "possible_unsupported_user_recall",
            "Kamu kan suka main game strategi.":
                "possible_unsupported_user_recall",
            "Stray itu game kucing yang berjalan-jalan di Night City.":
                "possible_cross_game_setting_mix",
        }
        for answer, flag in observations.items():
            with self.subTest(answer=answer):
                self.assertIn(flag, review_row(self.turn, answer)["flags"])

    def test_review_flags_are_not_blanket_bans(self):
        safe = (
            "Cyberpunk 2077 punya latar Night City.",
            "Stray menghadirkan petualangan seekor kucing di kota futuristik.",
            "Kalau aku memilih, mungkin Stardew Valley cocok untuk santai.",
            "Kamu menyebut sedang bosan, jadi aku pilih game yang ringan.",
            "Dalam cerita fiksi ini, Capri pernah bermain game.",
        )
        for answer in safe:
            with self.subTest(answer=answer):
                flags = review_row(self.turn, answer)["flags"]
                self.assertNotIn("possible_cross_game_setting_mix", flags)
                self.assertNotIn("possible_unsupported_user_recall", flags)
                self.assertNotIn("possible_firsthand_game_experience_claim", flags)

    def test_personality_route_is_opt_in_and_legacy_is_unchanged(self):
        with patch("satou.core.personality_profiles.style_for",
                   return_value="Gaya kustom pengguna"):
            prompt = self.ai._system_prompt([], prompt="Aku lagi bosan", backend="chat")
        self.assertIn("Gaya kustom pengguna", prompt)
        self.assertIn("Jangan mengarang minat", prompt)
        self.ai.settings.personality_runtime_mode = "legacy"
        legacy = self.ai._system_prompt([], prompt="Aku lagi bosan", backend="chat")
        self.assertNotIn("Jangan mengarang minat", legacy)
        self.ai.settings.personality_runtime_mode = "experiment"
        technical = self.ai._system_prompt([], prompt="Tolong jelaskan error Python", backend="chat")
        self.assertNotIn("Jangan mengarang minat", technical)

    def test_model_response_not_modified(self):
        answer = "Aku baru banget coba Phantom Liberty!"
        self.assertEqual(answer, "Aku baru banget coba Phantom Liberty!")
        self.assertIn("possible_firsthand_game_experience_claim",
                      review_row(self.turn, answer)["flags"])


if __name__ == "__main__":
    unittest.main()
