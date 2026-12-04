"""v5.2 opt-in model-mediated memory retrieval regression tests."""
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.memory.store import MemoryStore


class ModelMediatedMemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.memory = MemoryStore(Path(self.temp.name) / "satou.db")
        self.memory.remember_fact("user", "name", "William")
        self.memory.remember_fact("assistant", "name", "Satou")
        self.memory.remember_fact("user", "likes", "Hollow Knight")
        self.settings = SimpleNamespace(
            enable_cloud=False, conversation_log=False,
            companion_memory=True, companion_auto_capture=False,
            memory_response_mode="model",
            name="Satou", chat_model="qwen3.5:2b", fast_model="qwen3.5:0.8b",
            num_ctx=4096, max_tokens=128, voice_max_tokens=256,
            keep_alive="30m", profile=False,
        )
        self.ai = Assistant.__new__(Assistant)
        self.ai.settings = self.settings
        self.ai.memory = self.memory
        self.ai.history = []
        self.ai.local = Mock()
        self.ai.local.chat.return_value = "Namamu William."
        self.ai.local.chat_stream.side_effect = lambda *a, **k: iter(["Namamu ", "William."])
        self.ai.cloud = Mock()

    def test_name_question_uses_qwen_with_correct_sqlite_fact(self):
        answer, backend = self.ai.reply("Siapa nama saya?")
        self.assertEqual((answer, backend), ("Namamu William.", "chat"))
        prompt = self.ai.local.chat.call_args.args[1][0]["content"]
        self.assertIn("user.name: William", prompt)
        self.assertNotIn("assistant.name: Satou", prompt)

    def test_profile_question_provides_relevant_facts_to_model(self):
        self.ai.reply("Apa yang kamu ingat tentang saya?")
        prompt = self.ai.local.chat.call_args.args[1][0]["content"]
        self.assertIn("user.name: William", prompt)
        self.assertIn("user.likes: Hollow Knight", prompt)
        self.assertNotIn("assistant.name: Satou", prompt)

    def test_voice_stream_calls_model_and_receives_memory(self):
        tokens = list(self.ai.reply_stream("Siapa nama saya?", threading.Event()))
        self.assertEqual(tokens, ["Namamu ", "William."])
        self.ai.local.chat_stream.assert_called_once()
        system = self.ai.local.chat_stream.call_args.args[1][0]["content"]
        self.assertIn("user.name: William", system)
        self.assertEqual(self.ai.history[-1]["content"], "Namamu William.")

    def test_direct_mode_retains_reliable_fallback(self):
        self.settings.memory_response_mode = "direct"
        answer, backend = self.ai.reply("Siapa nama saya?")
        self.assertEqual((answer, backend), ("Nama kamu William.", "companion-memory"))
        self.ai.local.chat.assert_not_called()

    def test_unrelated_math_shortcut_unchanged(self):
        answer, backend = self.ai.reply("Satu tambah dua berapa?")
        self.assertEqual((answer, backend), ("1 + 2 = 3.", "arithmetic"))
        self.ai.local.chat.assert_not_called()

    def test_disabled_memory_does_not_inject_facts(self):
        self.settings.companion_memory = False
        self.ai.reply("Siapa nama saya?")
        system = self.ai.local.chat.call_args.args[1][0]["content"]
        self.assertNotIn("user.name: William", system)

    def test_deleted_fact_not_forwarded_to_model(self):
        ident = next(i for i, owner, key, value in self.memory.list_facts()
                     if owner == "user" and key == "likes")
        self.memory.forget_fact(ident)
        self.ai.reply("Apa yang kamu ingat tentang saya?")
        system = self.ai.local.chat.call_args.args[1][0]["content"]
        self.assertNotIn("Hollow Knight", system)


if __name__ == "__main__":
    unittest.main()
