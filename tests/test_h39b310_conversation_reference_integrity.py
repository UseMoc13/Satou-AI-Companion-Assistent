"""H39-B3.10: a clarifying question must not become an invented game choice."""
import unittest
from types import SimpleNamespace

from satou.core.assistant import Assistant
from satou.core.personality_runtime import (
    social_reference_guidance, social_response_calibration,
    scoped_social_history,
)


class ConversationReferenceIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.ai = Assistant.__new__(Assistant)
        self.ai.settings = SimpleNamespace(
            character_id="capri", personality_runtime_mode="experiment",
            assistant_enabled=True, companion_enabled=True,
        )
        self.clarification = [
            {"role": "user", "content": "Game apa yang seru?"},
            {"role": "assistant", "content":
             "Kamu lagi pengin game santai atau action?"},
        ]

    def test_clarification_cannot_be_reported_as_prior_selection(self):
        hint = social_reference_guidance(
            self.clarification, "Kenapa kamu memilih game itu?")
        self.assertIn("belum memilih judul", hint)
        self.assertIn("jangan mengarang", hint)
        self.assertNotIn("santai atau action", hint)
        self.assertEqual(
            self.ai._social_context_hint(
                self.clarification, "Kenapa kamu memilih game itu?", "chat"
            ).count("KONTEKS REFERENSI"), 1,
        )

    def test_named_recommendation_remains_available_as_dialogue_reference(self):
        history = [
            {"role": "user", "content": "Game apa yang seru?"},
            {"role": "assistant", "content":
             "Coba Stardew Valley, game bertani yang santai."},
        ]
        hint = social_reference_guidance(history, "Kenapa kamu memilih game itu?")
        self.assertIn("judul yang sama", hint)
        selected = scoped_social_history(history, "Kenapa kamu memilih game itu?")
        self.assertEqual(selected[-1]["role"], "assistant")
        self.assertIn("Stardew Valley", selected[-1]["content"])

    def test_no_context_or_risky_context_does_not_invent_choice(self):
        self.assertIn(
            "Belum ada rekomendasi",
            social_reference_guidance([], "Kenapa kamu memilih game itu?"),
        )
        risky = [
            {"role": "user", "content": "Game apa yang seru?"},
            {"role": "assistant", "content":
             "Aku sedang memproses database game untukmu."},
        ]
        self.assertIn("jangan mengarang", social_reference_guidance(
            risky, "Kenapa kamu memilih game itu?"))
        self.assertEqual({x["role"] for x in scoped_social_history(
            risky, "Kenapa kamu memilih game itu?")}, {"user"})

    def test_question_is_not_forced_into_game_recommendation(self):
        hint = social_response_calibration("Game apa yang seru?")
        self.assertIn("tepat satu pertanyaan", hint)
        self.assertNotIn("harus menyebut game", hint)
        self.assertEqual(social_reference_guidance(
            self.clarification, "Halo"), "")

    def test_legacy_tool_and_cloud_not_modified(self):
        self.ai.settings.personality_runtime_mode = "legacy"
        self.assertEqual(
            self.ai._social_context_hint(
                self.clarification, "Kenapa kamu memilih game itu?", "chat"), "")
        self.ai.settings.personality_runtime_mode = "experiment"
        for backend in ("cloud", "fast"):
            self.assertEqual(
                self.ai._social_context_hint(
                    self.clarification, "Kenapa kamu memilih game itu?", backend), "")
        self.assertEqual(
            self.ai._social_context_hint(
                self.clarification, "Tolong carikan game", "chat"), "")


if __name__ == "__main__":
    unittest.main()
