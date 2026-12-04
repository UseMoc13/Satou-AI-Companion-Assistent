"""H39-B3.11: grounded follow-up after actual local model clarification."""
import unittest

from satou.core.personality_runtime import (
    _safe_recent_game_clarification, scoped_social_history,
    social_reference_guidance,
)


class VisibleClarificationTests(unittest.TestCase):
    def setUp(self):
        self.question = "Kenapa kamu memilih game itu?"
        self.prior = {"role": "user", "content": "Game apa yang seru?"}

    def test_previous_question_with_coba_is_not_a_recommendation(self):
        clarification = (
            "Wah, bosan ya? Gimana kalau kita coba cari game yang asik? "
            "Kira-kira kamu lebih suka genre apa nih?"
        )
        history = [self.prior, {"role": "assistant", "content": clarification}]
        self.assertTrue(_safe_recent_game_clarification(clarification))
        self.assertIn("belum memilih judul",
                      social_reference_guidance(history, self.question))
        scoped = scoped_social_history(history, self.question)
        self.assertEqual(scoped[-1], history[-1])

    def test_simple_question_with_no_game_word_is_visible(self):
        reply = "Mau yang santai atau action?"
        history = [self.prior, {"role": "assistant", "content": reply}]
        self.assertTrue(_safe_recent_game_clarification(reply))
        self.assertEqual(scoped_social_history(history, self.question)[-1]["content"], reply)

    def test_named_recommendation_is_not_confused_with_clarification(self):
        for reply in (
            "Coba main Stardew Valley, santai banget.",
            "Menurutku Cyberpunk 2077 menarik, banyak pilihan cerita.",
        ):
            with self.subTest(reply=reply):
                history = [self.prior, {"role": "assistant", "content": reply}]
                self.assertFalse(_safe_recent_game_clarification(reply))
                self.assertIn("judul yang sama",
                              social_reference_guidance(history, self.question))

    def test_unrelated_or_unsafe_question_is_not_restored(self):
        for reply in (
            "Aku melihat layar kamu, mau game action?",
            "Aku lagi memproses database game, mau yang mana?",
            "Cek https://example.com/game?",
            "Mau aku membaca file game rahasia?",
            "Mau yang aksi?\nMau yang santai?",
            "Apa kabar?",
        ):
            with self.subTest(reply=reply):
                history = [self.prior, {"role": "assistant", "content": reply}]
                self.assertFalse(_safe_recent_game_clarification(reply))
                if not reply.startswith("Apa kabar?"):
                    self.assertEqual(
                        {item["role"] for item in scoped_social_history(history, self.question)},
                        {"user"},
                    )

    def test_no_distant_assistant_restoration(self):
        history = [
            self.prior,
            {"role": "assistant", "content": "Mau yang santai atau action?"},
            {"role": "user", "content": "Aku baru pulang."},
        ]
        self.assertEqual(
            {item["role"] for item in scoped_social_history(history, self.question)},
            {"user"},
        )


if __name__ == "__main__":
    unittest.main()
