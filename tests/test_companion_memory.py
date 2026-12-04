"""Satou Companion Memory v5 regression tests; no network or live AI required."""
import io
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from satou.memory.store import MemoryStore
from satou.memory.extraction import Fact, extract_fact
from satou.cli import handle_command
from satou.core.assistant import Assistant


class MemoryExtractionTests(unittest.TestCase):
    def test_clear_user_facts(self):
        self.assertEqual(extract_fact("Nama saya Budi."), Fact("user", "name", "Budi"))
        self.assertEqual(extract_fact("Saya suka Hollow Knight."), Fact("user", "likes", "Hollow Knight"))
        self.assertEqual(extract_fact("Saya sedang mengerjakan proyek CRM."), Fact("user", "project", "CRM"))

    def test_assistant_identity_separate(self):
        self.assertEqual(extract_fact("Nama kamu adalah Satou."), Fact("assistant", "name", "Satou"))

    def test_uncertain_and_sensitive_are_rejected(self):
        for text in (
            "Apakah nama saya Budi?", "Nama saya mungkin Budi.",
            "Saya suka politik.", "Saya suka password saya 12345.",
            "Jangan ingat nama saya Budi.", "Saya tidak suka Python.",
            "Saya suka penyakit tertentu.", "Halo Satou."
        ):
            with self.subTest(text=text):
                self.assertIsNone(extract_fact(text))

    def test_no_unrestricted_summary(self):
        self.assertIsNone(extract_fact("Tolong ingat semua isi percakapan ini."))
        self.assertIsNone(extract_fact("Saya menyukai " + "x" * 160))


class MemoryDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "memory.db"
        self.store = MemoryStore(self.path)

    def test_user_and_assistant_partition(self):
        self.assertTrue(self.store.remember_fact("user", "name", "Budi"))
        self.assertTrue(self.store.remember_fact("assistant", "name", "Satou"))
        self.assertEqual(len(self.store.list_facts("user")), 1)
        self.assertEqual(len(self.store.list_facts("assistant")), 1)
        self.assertEqual(self.store.relevant_facts("Siapa nama saya?"),
                         ["user.name: Budi"])
        self.assertEqual(self.store.relevant_facts("Siapa nama kamu?"),
                         ["assistant.name: Satou"])

    def test_deduplication_and_name_replacement(self):
        self.assertTrue(self.store.remember_fact("user", "name", "Budi"))
        self.assertFalse(self.store.remember_fact("user", "name", "budi"))
        self.assertTrue(self.store.remember_fact("user", "name", "Andi"))
        self.assertEqual(self.store.list_facts("user")[0][3], "Andi")
        self.assertEqual(len(self.store.list_facts("user")), 1)
        self.assertTrue(self.store.remember_fact("user", "likes", "Python"))
        self.assertFalse(self.store.remember_fact("user", "likes", "python"))

    def test_relevance_and_delete(self):
        self.store.remember_fact("user", "likes", "Hollow Knight")
        self.store.remember_fact("user", "project", "CRM")
        self.assertIn("user.likes: Hollow Knight", self.store.relevant_facts("Kamu ingat saya suka apa?"))
        ident = self.store.list_facts()[0][0]
        self.assertTrue(self.store.forget_fact(ident))
        self.assertFalse(self.store.forget_fact(ident))

    def test_general_user_recall(self):
        self.store.remember_fact("user", "name", "Budi")
        self.store.remember_fact("user", "likes", "Hollow Knight")
        self.store.remember_fact("assistant", "name", "Satou")
        items = self.store.relevant_facts("Apa yang kamu ingat tentang saya?")
        self.assertIn("user.name: Budi", items)
        self.assertIn("user.likes: Hollow Knight", items)
        self.assertNotIn("assistant.name: Satou", items)

    def test_legacy_memories_preserved(self):
        self.store.remember("Saya suka coding")
        self.store.remember_fact("user", "name", "Budi")
        reopened = MemoryStore(self.path)
        self.assertEqual(reopened.all_memories()[0][1], "Saya suka coding")
        self.assertEqual(reopened.list_facts()[0][3], "Budi")

    def test_invalid_fact_rejected(self):
        with self.assertRaises(ValueError):
            self.store.remember_fact("other", "name", "Budi")
        with self.assertRaises(ValueError):
            self.store.remember_fact("user", "name", "Kata sandi rahasia")
        with self.assertRaises(ValueError):
            self.store.forget_fact(-1)


class MemoryIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = MemoryStore(Path(self.tmp.name) / "memory.db")
        self.settings = SimpleNamespace(
            enable_cloud=False, conversation_log=False, companion_memory=True,
            companion_auto_capture=False, name="Satou", chat_model="qwen3.5:2b",
            fast_model="qwen3.5:0.8b", num_ctx=4096, max_tokens=128,
            voice_max_tokens=256, keep_alive="30m", profile=False,
        )
        self.ai = Assistant.__new__(Assistant)
        self.ai.settings = self.settings
        self.ai.memory = self.store
        self.ai.history = []
        self.ai.local = Mock()
        self.ai.local.chat.return_value = "Halo"
        self.ai.local.chat_stream.side_effect = lambda *a, **k: iter(["Baik."])
        self.ai.cloud = Mock()

    def test_manual_fact_cli_then_context(self):
        with redirect_stdout(io.StringIO()):
            handle_command("/remember-fact Nama saya Budi.", self.ai)
            handle_command("/facts", self.ai)
        self.assertEqual(self.store.list_facts("user")[0][3], "Budi")
        # Direct recall deliberately bypasses Qwen's unreliable paraphrase.
        self.assertEqual(self.ai.reply("Siapa nama saya?"),
                         ("Nama kamu Budi.", "companion-memory"))
        self.ai.local.chat.assert_not_called()
        # A non-exact question still uses relevant memory as model context.
        self.ai.reply("Ceritakan tentang Budi.")
        messages = self.ai.local.chat.call_args.args[1]
        self.assertIn("user.name: Budi", messages[0]["content"])

    def test_auto_capture_disabled_by_default(self):
        self.ai.reply("Saya suka Python.")
        self.assertEqual(self.store.list_facts(), [])

    def test_auto_capture_opt_in(self):
        self.settings.companion_auto_capture = True
        self.ai.reply("Saya suka Python.")
        self.assertEqual(self.store.list_facts()[0][3], "Python")

    def test_cancelled_stream_does_not_capture(self):
        self.settings.companion_auto_capture = True
        cancel = threading.Event()
        def stream(*_args, **_kwargs):
            yield "Baik"
            cancel.set()
            yield " ya."
        self.ai.local.chat_stream.side_effect = stream
        self.assertEqual(list(self.ai.reply_stream("Saya suka Python.", cancel)), ["Baik"])
        self.assertEqual(self.store.list_facts(), [])

    def test_complete_stream_may_capture_if_opted_in(self):
        self.settings.companion_auto_capture = True
        list(self.ai.reply_stream("Saya suka Python.", threading.Event()))
        self.assertEqual(self.store.list_facts()[0][3], "Python")

    def test_forget_fact_cli(self):
        self.store.remember_fact("user", "name", "Budi")
        ident = self.store.list_facts()[0][0]
        with redirect_stdout(io.StringIO()):
            handle_command(f"/forget-fact {ident}", self.ai)
        self.assertEqual(self.store.list_facts(), [])


if __name__ == "__main__":
    unittest.main()
