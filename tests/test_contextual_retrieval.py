"""v5.3 contextual, lexical-only retrieval with no network or embedding model."""
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from satou.memory.store import MemoryStore
from satou.memory.retrieval import contextual_facts
from satou.core.assistant import Assistant


class ContextualRetrievalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = MemoryStore(Path(self.temp.name) / "satou.db")
        self.store.remember_fact("user", "name", "William")
        self.store.remember_fact("assistant", "name", "Satou")
        self.store.remember_fact("user", "likes", "Hollow Knight")
        self.store.remember_fact("user", "project", "CRM medical device")

    def test_game_alias_finds_preference_without_title(self):
        facts = contextual_facts(self.store, "Rekomendasikan permainan yang cocok buatku")
        self.assertIn("user.likes: Hollow Knight", facts)

    def test_project_synonyms_retrieve_project(self):
        facts = contextual_facts(self.store, "Ada saran untuk proyek yang saya kerjakan?")
        self.assertIn("user.project: CRM medical device", facts)

    def test_name_owners_are_not_mixed(self):
        user = contextual_facts(self.store, "Siapa nama saya?")
        assistant = contextual_facts(self.store, "Siapa nama kamu?")
        self.assertEqual(user, ["user.name: William"])
        self.assertEqual(assistant, ["assistant.name: Satou"])

    def test_followup_uses_only_previous_user_question(self):
        history = [
            {"role": "user", "content": "Rekomendasikan permainan berdasarkan kesukaanku"},
            {"role": "assistant", "content": "Maaf aku punya sandi rahasia."},
        ]
        facts = contextual_facts(self.store, "Yang mirip itu apa?", history)
        self.assertIn("user.likes: Hollow Knight", facts)

    def test_unrelated_query_does_not_dump_facts(self):
        self.assertEqual(contextual_facts(self.store, "Jelaskan fotosintesis"), [])

    def test_deleted_fact_no_longer_retrieved(self):
        ident = next(i for i, owner, key, value in self.store.list_facts()
                     if owner == "user" and key == "likes")
        self.store.forget_fact(ident)
        self.assertNotIn("user.likes: Hollow Knight",
                         contextual_facts(self.store, "Rekomendasikan permainan"))

    def test_budget_and_argument_validation(self):
        self.store.remember_fact("user", "likes", "bermain game")
        result = contextual_facts(self.store, "Apa yang kamu ingat tentang saya?",
                                  limit=2, char_budget=50)
        self.assertLessEqual(sum(len(x) + 1 for x in result), 50)
        self.assertLessEqual(len(result), 2)
        with self.assertRaises(ValueError):
            contextual_facts(self.store, "halo", limit=0)
        with self.assertRaises(ValueError):
            contextual_facts(self.store, "halo", char_budget=10)

    def test_text_and_voice_forward_same_relevant_context(self):
        settings = SimpleNamespace(
            enable_cloud=False, conversation_log=False, companion_memory=True,
            companion_auto_capture=False, memory_response_mode="model",
            memory_retrieval_mode="contextual", memory_fact_limit=5,
            memory_fact_budget=700, name="Satou",
            chat_model="qwen3.5:2b", fast_model="qwen3.5:0.8b",
            num_ctx=4096, max_tokens=128, voice_max_tokens=256,
            keep_alive="30m", profile=False,
        )
        ai = Assistant.__new__(Assistant)
        ai.settings = settings
        ai.memory = self.store
        ai.history = []
        ai.local = Mock()
        ai.local.chat.return_value = "Rekomendasi dari AI."
        ai.local.chat_stream.side_effect = lambda *a, **kw: iter(["Rekomendasi ", "AI."])
        ai.cloud = Mock()
        question = "Rekomendasikan permainan berdasarkan seleraku"
        ai.reply(question)
        chat_prompt = ai.local.chat.call_args.args[1][0]["content"]
        self.assertIn("user.likes: Hollow Knight", chat_prompt)
        list(ai.reply_stream(question, threading.Event()))
        voice_prompt = ai.local.chat_stream.call_args.args[1][0]["content"]
        self.assertIn("user.likes: Hollow Knight", voice_prompt)

    def test_auto_capture_remains_off(self):
        settings = SimpleNamespace(
            enable_cloud=False, conversation_log=False, companion_memory=True,
            companion_auto_capture=False, memory_response_mode="model",
            memory_retrieval_mode="contextual", name="Satou",
            chat_model="qwen3.5:2b", fast_model="qwen3.5:0.8b",
            num_ctx=4096, max_tokens=128, voice_max_tokens=256,
            keep_alive="30m", profile=False,
        )
        ai = Assistant.__new__(Assistant)
        ai.settings = settings
        ai.memory = self.store
        ai.history = []
        ai.local = Mock()
        ai.local.chat.return_value = "Baik"
        ai.cloud = Mock()
        before = self.store.list_facts()
        ai.reply("Saya suka musik.")
        self.assertEqual(before, self.store.list_facts())


if __name__ == "__main__":
    unittest.main()
