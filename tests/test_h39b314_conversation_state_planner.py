"""H39-B3.14: one bounded dialogue purpose instead of stacked turn hints."""
import unittest
from types import SimpleNamespace

from satou.core.assistant import Assistant
from satou.core.conversation_state_planner import (
    SocialTurnPlan, plan_social_turn,
)


class ConversationStatePlannerTests(unittest.TestCase):
    def setUp(self):
        self.ai = Assistant.__new__(Assistant)
        self.ai.settings = SimpleNamespace(
            personality_runtime_mode="experiment", character_id="capri",
            assistant_enabled=True, companion_enabled=True,
        )
        self.prompt = "Kenapa kamu memilih game itu?"
        self.game_user = {"role": "user", "content": "Game apa yang seru?"}

    def test_single_turn_purpose_and_question_budgets(self):
        cases = (
            ("Halo", "greet", 0),
            ("Aku lagi bosan", "acknowledge_boredom", 0),
            ("Game apa yang seru?", "explore_game", 1),
            (self.prompt, "explain_game", 1),
            ("Jelaskan error Python", "none", 0),
        )
        for prompt, purpose, budget in cases:
            with self.subTest(prompt=prompt):
                plan = plan_social_turn([], prompt)
                self.assertEqual(plan.purpose, purpose)
                self.assertEqual(plan.question_budget, budget)

    def test_immediate_clarification_is_not_a_game_choice(self):
        history = [
            self.game_user,
            {"role": "assistant", "content":
             "Gimana kalau kita coba cari game seru? Kamu mau genre apa?"},
        ]
        plan = plan_social_turn(history, self.prompt)
        self.assertEqual(plan.last_choice, "clarification")
        self.assertIn("belum", plan.guidance())
        self.assertNotIn("Kamu mau genre apa", plan.guidance())

    def test_named_choice_is_observed_without_echoing_private_history(self):
        history = [
            self.game_user,
            {"role": "assistant", "content":
             "Kalau lagi bosan, coba Stardew Valley. Santai dan seru."},
        ]
        plan = plan_social_turn(history, self.prompt)
        self.assertEqual(plan.last_choice, "named_choice")
        self.assertIn("Jelaskan alasan", plan.guidance())
        self.assertNotIn("Stardew Valley", plan.guidance())

    def test_ambiguous_or_unsafe_references_are_unknown(self):
        samples = [
            "Aku sedang memproses database game",
            "Mau main game yang baru kita lihat di layar?",
            "Aku suka game indie aneh yang belum kamu tahu.",
        ]
        for sample in samples:
            with self.subTest(sample=sample):
                prior = [self.game_user, {"role": "assistant", "content": sample}]
                plan = plan_social_turn(prior, self.prompt)
                self.assertEqual(plan.last_choice, "unknown")
                self.assertIn("belum dapat dipastikan", plan.guidance())
        self.assertEqual(
            plan_social_turn([{"role": "assistant",
                              "content": "Stardew Valley"}], self.prompt).last_choice,
            "unknown",
        )

    def test_runtime_uses_one_plan_not_old_overlapping_prompts(self):
        history = [
            self.game_user,
            {"role": "assistant", "content": "Mau yang santai atau action?"},
        ]
        hint = self.ai._social_context_hint(history, self.prompt, "chat")
        self.assertEqual(hint.count("GILIRAN INI MEMINTA ALASAN"), 1)
        self.assertEqual(hint.count("KONTEKS REFERENSI"), 1)
        self.assertIn("belum", hint)
        self.assertNotIn("santai atau action", hint)

    def test_gated_without_mutating_history(self):
        history = [
            self.game_user, {"role": "assistant",
                             "content": "Mau yang santai atau action?"},
        ]
        unchanged = [dict(item) for item in history]
        self.assertEqual(self.ai._social_context_hint(
            history, "Tolong buka file", "chat"), "")
        self.ai.settings.personality_runtime_mode = "legacy"
        self.assertEqual(self.ai._social_context_hint(
            history, self.prompt, "chat"), "")
        self.ai.settings.personality_runtime_mode = "experiment"
        self.assertEqual(self.ai._social_context_hint(
            history, self.prompt, "cloud"), "")
        self.assertEqual(history, unchanged)


if __name__ == "__main__":
    unittest.main()
