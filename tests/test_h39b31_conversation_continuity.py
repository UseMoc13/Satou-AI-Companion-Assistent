"""H39-B3.1: bounded social continuity and strict no-tool routing."""
import unittest
from types import SimpleNamespace

from satou.core.assistant import Assistant
from satou.core.personality_runtime import (
    is_social_turn, social_context_guidance, recent_opener_guidance,
)


class H39B31ConversationTests(unittest.TestCase):
    def test_exact_owner_boredom_followup_uses_experimental_social_route(self):
        for message in (
            "halo", "kamu sedang apa", "kebetulan aku lagi bosan",
            "apa sesuatu yang menarik?", "aku sedang bosan",
        ):
            with self.subTest(message=message):
                self.assertTrue(is_social_turn(message))

    def test_social_classifier_preserves_tool_and_technical_boundaries(self):
        for message in (
            "apa sesuatu yang menarik? tolong screenshot layarku",
            "kebetulan aku lagi bosan, buka file rahasia",
            "apa sesuatu yang menarik tentang database?",
            "apa sesuatu yang menarik?\nSimpan catatan",
        ):
            with self.subTest(message=message):
                self.assertFalse(is_social_turn(message))

    def test_context_hint_only_follows_prior_boredom(self):
        history = [
            {"role": "user", "content": "kebetulan aku lagi bosan"},
            {"role": "assistant", "content": "Kita coba satu hal santai."},
        ]
        hint = social_context_guidance(history, "apa sesuatu yang menarik?")
        self.assertIn("KONTEKS SOSIAL", hint)
        self.assertIn("satu ide santai", hint)
        self.assertNotIn("kebetulan aku lagi bosan", hint)
        self.assertEqual(social_context_guidance([], "apa sesuatu yang menarik?"), "")
        self.assertEqual(social_context_guidance(history, "halo"), "")

    def test_game_hint_does_not_claim_personal_preferences(self):
        history = [
            {"role": "user", "content": "aku bosan"},
            {"role": "assistant", "content": "Mau ngobrol?"},
            {"role": "user", "content": "sesuatu tentang game"},
            {"role": "assistant", "content": "Kita bisa bahas satu game."},
        ]
        hint = social_context_guidance(history, "apa sesuatu yang menarik?")
        self.assertIn("satu ide game", hint)
        self.assertIn("tanpa mengklaim minat", hint)

    def test_no_leak_and_legacy_unchanged(self):
        history = [
            {"role": "user", "content": "TOP_SECRET aku bosan"},
            {"role": "assistant", "content": "Wah, coba main game."},
            {"role": "assistant", "content": "Aduh, pasti bosan."},
        ]
        hint = social_context_guidance(history, "apa sesuatu yang menarik?")
        self.assertIn("PANDUAN VARIASI", hint)
        self.assertNotIn("TOP_SECRET", hint)
        assistant = Assistant.__new__(Assistant)
        assistant.settings = SimpleNamespace(
            personality_runtime_mode="legacy", assistant_enabled=True,
            companion_enabled=True, character_id="capri",
        )
        self.assertEqual(assistant._social_context_hint(history, "apa sesuatu yang menarik?", "chat"), "")
        self.assertEqual(recent_opener_guidance(history).count("PANDUAN VARIASI"), 1)


if __name__ == "__main__":
    unittest.main()
