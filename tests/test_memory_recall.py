"""Reliable local memory recall tests: direct facts must not depend on a 2B LLM."""
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.memory.store import MemoryStore
from satou.memory.recall import memory_recall_reply


class ReliableRecallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.memory = MemoryStore(Path(self.temp.name) / "satou.db")
        self.memory.remember_fact("user", "name", "William")
        self.memory.remember_fact("assistant", "name", "Satou")
        self.memory.remember_fact("user", "likes", "bermain game")
        self.settings = SimpleNamespace(
            enable_cloud=False, conversation_log=False,
            companion_memory=True, companion_auto_capture=False,
            name="Satou", chat_model="qwen3.5:2b",
            fast_model="qwen3.5:0.8b", profile=False,
            num_ctx=4096, max_tokens=128, voice_max_tokens=256,
            keep_alive="30m",
        )
        self.ai = Assistant.__new__(Assistant)
        self.ai.memory = self.memory
        self.ai.settings = self.settings
        self.ai.local = Mock()
        self.ai.local.chat.return_value = "Hallucinated response"
        self.ai.local.chat_stream.side_effect = lambda *a, **k: iter(["hallucinated"])
        self.ai.cloud = Mock()
        self.ai.history = []

    def test_user_name_is_not_companion_name(self):
        answer, backend = self.ai.reply("siapa nama saya")
        self.assertEqual(answer, "Nama kamu William.")
        self.assertEqual(backend, "companion-memory")
        self.ai.local.chat.assert_not_called()

    def test_assistant_name_is_not_user_name(self):
        self.assertEqual(self.ai.reply("Siapa nama kamu?"),
                         ("Namaku Satou.", "companion-memory"))
        self.ai.local.chat.assert_not_called()

    def test_profile_lists_only_stored_user_facts(self):
        reply, backend = self.ai.reply("Apa yang kamu ingat tentang saya?")
        self.assertEqual(backend, "companion-memory")
        self.assertIn("William", reply)
        self.assertIn("bermain game", reply)
        self.assertNotIn("Satou", reply)
        self.assertNotIn("emoji", reply)
        self.ai.local.chat.assert_not_called()

    def test_whisper_says_ingat_dengan_saya(self):
        answer, backend = self.ai.reply("Apa yang kamu ingat dengan saya?")
        self.assertEqual(backend, "companion-memory")
        self.assertIn("William", answer)
        self.assertIn("bermain game", answer)
        self.ai.local.chat.assert_not_called()

    def test_nonexact_voice_stream_receives_memory_context(self):
        list(self.ai.reply_stream("Ceritakan tentang bermain game.", threading.Event()))
        args = self.ai.local.chat_stream.call_args.args
        self.assertIn("user.likes: bermain game", args[1][0]["content"])

    def test_likes_are_read_directly(self):
        answer, _ = self.ai.reply("Apa yang saya suka?")
        self.assertIn("bermain game", answer)
        self.ai.local.chat.assert_not_called()

    def test_deleted_fact_is_not_recalled(self):
        ident = next(i for i, owner, key, value in self.memory.list_facts()
                     if owner == "user" and key == "likes")
        self.assertTrue(self.memory.forget_fact(ident))
        response, _ = self.ai.reply("Apa yang kamu ingat tentang saya?")
        self.assertNotIn("bermain game", response)

    def test_missing_user_name_is_not_invented(self):
        ident = next(i for i, owner, key, _ in self.memory.list_facts()
                     if owner == "user" and key == "name")
        self.memory.forget_fact(ident)
        answer, backend = self.ai.reply("Siapa nama saya?")
        self.assertIn("belum menyimpan", answer)
        self.assertNotIn("William", answer)
        self.assertEqual(backend, "companion-memory")
        self.ai.local.chat.assert_not_called()

    def test_voice_stream_uses_same_local_answer(self):
        answer = list(self.ai.reply_stream("Siapa nama saya?", threading.Event()))
        self.assertEqual(answer, ["Nama kamu William."])
        self.ai.local.chat_stream.assert_not_called()
        self.assertEqual(self.ai.history[-1]["content"], "Nama kamu William.")

    def test_cancelled_voice_does_not_commit_fact_answer(self):
        cancel = threading.Event()
        response = self.ai.reply_stream("Siapa nama saya?", cancel)
        self.assertEqual(next(response), "Nama kamu William.")
        cancel.set()
        self.assertEqual(list(response), [])
        self.assertEqual(self.ai.history, [])

    def test_explicit_override_retains_original_model_path(self):
        answer, backend = self.ai.reply("!local Siapa nama saya?")
        self.assertEqual(backend, "chat")
        self.assertEqual(answer, "Hallucinated response")
        self.ai.local.chat.assert_called_once()

    def test_unrelated_question_uses_llm(self):
        self.ai.reply("Jelaskan Python untuk pemula.")
        self.ai.local.chat.assert_called_once()

    def test_name_update_takes_effect_without_restart(self):
        self.memory.remember_fact("user", "name", "Budi")
        self.assertEqual(self.ai.reply("Siapa nama saya?")[0], "Nama kamu Budi.")

    def test_disabled_memory_skips_recall(self):
        self.settings.companion_memory = False
        self.assertIsNone(memory_recall_reply("Berapa 1 tambah 2?", self.memory))
        reply, backend = self.ai.reply("Siapa nama saya?")
        self.assertEqual((reply, backend), ("Hallucinated response", "chat"))


if __name__ == "__main__":
    unittest.main()
