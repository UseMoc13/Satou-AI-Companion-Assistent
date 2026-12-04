"""Fresh synthetic evaluation of real owner conversation: no personal memory."""
import unittest
from unittest.mock import patch, MagicMock

from satou.core.personality_runtime import is_social_turn
from satou.evaluation.companion_quality_h39 import CHAT_SEQUENCE_OWNER
from scripts.evaluate_companion_quality_h39 import main


class OwnerConversationTests(unittest.TestCase):
    def test_exact_four_turns_are_social_and_connected(self):
        self.assertEqual(
            [turn.message for turn in CHAT_SEQUENCE_OWNER],
            ["Halo", "Kamu sedang apa?", "Kebetulan aku lagi bosan",
             "Apa sesuatu yang menarik?"],
        )
        self.assertTrue(all(is_social_turn(t.message) for t in CHAT_SEQUENCE_OWNER))

    def test_preview_never_contacts_ollama(self):
        output = []
        with patch("scripts.evaluate_companion_quality_h39.ReviewOllama") as model:
            self.assertEqual(main(["--conversation-owner", "--compare-runtime"],
                                  emit=output.append), 0)
        model.assert_not_called()
        self.assertIn("owner_idea_followup (capri)", "\n".join(output))

    def test_live_runs_both_modes_in_one_fresh_session_each(self):
        from unittest.mock import Mock
        provider = MagicMock()
        provider.installed_model.return_value = "gemma3:4b"
        calls = []

        def fake_eval(*, turns, independent_sessions, runtime_mode, **kwargs):
            self.assertFalse(independent_sessions)
            self.assertEqual(tuple(turns), CHAT_SEQUENCE_OWNER)
            calls.append(runtime_mode)
            return [
                {"turn": turn, "response": "Test reply",
                 "latency_ms": 10.0, "backend": "chat", "check_passed": True}
                for turn in turns
            ]
        with patch("scripts.evaluate_companion_quality_h39.ReviewOllama",
                   return_value=provider), patch(
                   "scripts.evaluate_companion_quality_h39.evaluate_character_dialogue",
                   side_effect=fake_eval):
            output = []
            self.assertEqual(main(["--live-local", "--model", "gemma3:4b",
                                   "--conversation-owner", "--compare-runtime"],
                                  emit=output.append), 0)
        self.assertEqual(calls, ["legacy", "experiment"])
        self.assertIn("route=personality-first", "\n".join(output))


if __name__ == "__main__":
    unittest.main()
