"""H39-B3.4: scoped model-view of stale assistant history."""
import unittest
from types import SimpleNamespace

from satou.core.assistant import Assistant
from satou.core.personality_runtime import scoped_social_history


class SocialHistoryScopingTests(unittest.TestCase):
    def setUp(self):
        self.ai = Assistant.__new__(Assistant)
        self.ai.settings = SimpleNamespace(
            personality_runtime_mode="experiment",
            assistant_enabled=True, companion_enabled=True,
            character_id="capri",
        )
        self.history = [
            {"role": "user", "content": "Halo"},
            {"role": "assistant", "content": "Halo!"},
            {"role": "user", "content": "Kamu sedang apa?"},
            {"role": "assistant", "content": "Aku lagi memproses data yang tidak ada."},
            {"role": "user", "content": "Aku bosan"},
            {"role": "assistant", "content": "Wah, ingin daftar aktivitas?"},
        ]

    def test_strips_assistant_guess_but_preserves_recent_users(self):
        result = scoped_social_history(self.history)
        self.assertEqual([x["content"] for x in result],
                         ["Halo", "Kamu sedang apa?", "Aku bosan"])
        self.assertEqual({x["role"] for x in result}, {"user"})
        self.assertEqual(len(self.history), 6)
        self.assertIn("memproses data", self.history[3]["content"])

    def test_bounded_and_defensive(self):
        long_history = [
            {"role": "user", "content": "Pesan " + str(index)}
            for index in range(10)
        ]
        self.assertEqual(len(scoped_social_history(long_history)), 4)
        self.assertEqual(scoped_social_history(long_history)[-1]["content"], "Pesan 9")
        self.assertEqual(scoped_social_history(None), [])

    def test_experimental_social_only(self):
        self.assertEqual(
            self.ai._social_model_history(self.history, "Apa sesuatu yang menarik?", "chat"),
            scoped_social_history(self.history),
        )
        self.assertIs(
            self.ai._social_model_history(self.history, "Tolong jelaskan database.", "chat"),
            self.history,
        )
        self.assertIs(
            self.ai._social_model_history(self.history, "Aku bosan", "cloud"),
            self.history,
        )

    def test_legacy_and_companion_off_keep_original(self):
        self.ai.settings.personality_runtime_mode = "legacy"
        self.assertIs(self.ai._social_model_history(self.history, "Aku bosan", "chat"),
                      self.history)
        self.ai.settings.personality_runtime_mode = "experiment"
        self.ai.settings.companion_enabled = False
        self.assertIs(self.ai._social_model_history(self.history, "Aku bosan", "chat"),
                      self.history)

    def test_context_guidance_still_reads_original_history(self):
        old = list(self.history)
        hint = self.ai._social_context_hint(old, "Apa sesuatu yang menarik?", "chat")
        self.assertIn("KONTEKS SOSIAL", hint)
        self.assertEqual(self.history, old)


if __name__ == "__main__":
    unittest.main()
