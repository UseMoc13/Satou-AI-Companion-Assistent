"""Satou v5.8 offline regressions: opt-in knowledge, FTS5 and source provenance."""
import io
import sqlite3
import tempfile
import unittest
from contextlib import closing, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.core.assistant import Assistant
from satou.memory.knowledge import KnowledgeStore
from satou.tools.knowledge_manager import (
    knowledge_search, knowledge_stats, maybe_store_web_sources,
)
from satou.tools.web_search import SearchResult


A = SearchResult(
    "Arknights - original game", "https://example.org/arknights",
    "Arknights is a tower-defense video game released in May 2019."
)
B = SearchResult(
    "Arknights facts", "https://other.example.org/facts",
    "  ARKNIGHTS  is a tower-defense video game released in May 2019. "
)
CHANGE = SearchResult(
    "Arknights - original game", "https://example.org/arknights",
    "Arknights released worldwide in January 2020, following its China launch."
)


class KnowledgeDatabaseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.store = KnowledgeStore(self.directory)

    def test_independent_database_from_personal_memory_and_search_cache(self):
        self.assertEqual(self.store.path.name, "satou_knowledge.db")
        self.assertFalse((self.directory / "satou.db").exists())
        self.assertFalse((self.directory / "satou_search.db").exists())

    def test_exact_normalization_deduplicates_and_preserves_sources(self):
        self.assertEqual(self.store.add_sources([A, B], now=10000), (1, 2))
        self.assertEqual(self.store.stats(now=10001),
                         {"items": 1, "fresh": 1, "stale": 0, "sources": 2})
        hits = self.store.search("Arknights", now=10001)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].source_count, 2)

    def test_repeat_is_idempotent_and_never_refreshes_stale_evidence(self):
        self.assertEqual(self.store.add_sources([A], fresh_days=1, now=10000), (1, 1))
        self.assertEqual(self.store.add_sources([A], fresh_days=30, now=300000), (0, 0))
        self.assertEqual(self.store.stats(now=300000)["stale"], 1)
        self.assertEqual(self.store.search("Arknights", include_stale=False,
                                           now=300000), [])

    def test_changed_source_is_a_new_evidence_version(self):
        self.store.add_sources([A], now=10000)
        self.assertEqual(self.store.add_sources([CHANGE], now=20000), (1, 1))
        self.assertEqual(self.store.stats(now=20001)["items"], 2)

    def test_search_is_local_and_has_no_query_record(self):
        self.store.add_sources([A])
        self.assertTrue(self.store.search("Arknights released"))
        self.assertEqual(self.store.search("irrelevantunrelatedterm"), [])
        # Avoid interpreting raw FTS operators or injected SQL.
        self.assertEqual(self.store.search('") OR *; DROP TABLE knowledge_items;--'), [])
        self.assertEqual(self.store.stats()["items"], 1)
        # sqlite3.Connection.__exit__ commits transactions but does NOT
        # close the file handle. Windows otherwise keeps the temp DB locked.
        with closing(sqlite3.connect(self.store.path)) as db:
            contents = " ".join(str(v) for row in db.execute(
                "SELECT title,excerpt FROM knowledge_items"
            ) for v in row)
        self.assertNotIn("irrelevantunrelatedterm", contents)

    def test_invalid_urls_and_tiny_snippets_are_skipped(self):
        rows = [
            SearchResult("Bad HTTP", "http://site.invalid/", "An interesting game"),
            SearchResult("Credentials", "https://user:pw@site.test/", "An interesting game"),
            SearchResult("Short", "https://site.test/", "tiny"),
        ]
        self.assertEqual(self.store.add_sources(rows), (0, 0))
        self.assertEqual(self.store.stats()["sources"], 0)

    def test_freshness_is_labelled_in_context(self):
        self.store.add_sources([A], fresh_days=1, now=10000)
        with patch("satou.memory.knowledge.time.time", return_value=10001):
            self.assertIn("tersimpan", self.store.context("Arknights"))
        with patch("satou.memory.knowledge.time.time", return_value=200000):
            context = self.store.context("Arknights")
        self.assertIn("KEDALUWARSA", context)
        self.assertIn("tidak terverifikasi", context)
        self.assertIn("https://example.org/arknights", context)

    def test_empty_or_invalid_query_has_no_db_error(self):
        self.store.add_sources([A])
        self.assertEqual(self.store.search(""), [])
        self.assertEqual(self.store.search("x"*221), [])
        self.assertEqual(self.store.search("?!"), [])
        with self.assertRaises(ValueError):
            self.store.search("Arknights", limit=100)

    def test_does_not_store_more_than_five_results(self):
        rows = [
            SearchResult(f"Topic {i}", f"https://example.org/{i}",
                         f"Unique long enough source number {i} for test")
            for i in range(12)
        ]
        self.store.add_sources(rows)
        self.assertEqual(self.store.stats()["items"], 5)


class KnowledgeCliTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.settings = SimpleNamespace(
            data_dir=self.directory, knowledge_enabled=True,
            knowledge_auto_save=True, knowledge_context_enabled=True,
            knowledge_fresh_days=30, web_search_mode="manual",
            web_cache_enabled=False, search_provider="tavily",
            tavily_api_key="secret", tavily_depth="basic",
            web_fallback_provider="off", web_search_results=4,
            web_search_timeout=10, web_relevance_filter=False,
            web_monthly_request_limit=0, name="Satou",
        )

    def test_off_is_default_no_database_and_no_capture(self):
        self.settings.knowledge_enabled = False
        self.assertIsNone(maybe_store_web_sources(self.settings, [A]))
        self.assertFalse((self.directory / "satou_knowledge.db").exists())
        self.assertIn("nonaktif", " ".join(knowledge_stats(self.settings)))

    def test_auto_save_requires_two_opt_in_flags(self):
        self.settings.knowledge_auto_save = False
        self.assertIsNone(maybe_store_web_sources(self.settings, [A]))
        self.assertFalse((self.directory / "satou_knowledge.db").exists())
        self.settings.knowledge_auto_save = True
        self.assertEqual(maybe_store_web_sources(self.settings, [A]), (1, 1))

    def test_knowledge_stats_and_search_offline(self):
        maybe_store_web_sources(self.settings, [A])
        self.assertIn("Catatan unik: 1", " ".join(knowledge_stats(self.settings)))
        lines = knowledge_search(self.settings, "Arknights")
        self.assertIn("https://example.org/arknights", "\n".join(lines))
        self.assertIn("tidak memanggil", "\n".join(lines))

    def test_cli_denial_never_stores_web_knowledge(self):
        ai = Mock()
        ai.settings = self.settings
        with patch("builtins.input", return_value="tidak"), \
             patch("satou.cli.search_web") as fetch, \
             redirect_stdout(io.StringIO()):
            handle_command("/research Arknights", ai)
        fetch.assert_not_called()
        self.assertFalse((self.directory / "satou_knowledge.db").exists())

    def test_approved_search_can_save_without_extra_http_request(self):
        ai = Mock()
        ai.settings = self.settings
        with patch("builtins.input", return_value="YA"), \
             patch("satou.cli.search_web", return_value=[A]) as fetch, \
             redirect_stdout(io.StringIO()):
            handle_command("/search Arknights", ai)
        fetch.assert_called_once()
        self.assertEqual(KnowledgeStore(self.directory).stats()["items"], 1)

    def test_local_commands_never_prompt_or_use_network(self):
        maybe_store_web_sources(self.settings, [A])
        ai = Mock()
        ai.settings = self.settings
        buffer = io.StringIO()
        with patch("builtins.input") as approve, \
             patch("satou.cli.search_web") as fetch, \
             redirect_stdout(buffer):
            handle_command("/knowledge-stats", ai)
            handle_command("/knowledge-search Arknights", ai)
        self.assertIn("Catatan unik: 1", buffer.getvalue())
        approve.assert_not_called()
        fetch.assert_not_called()


class KnowledgeContextTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        KnowledgeStore(self.directory).add_sources([A])
        self.ai = Assistant.__new__(Assistant)
        self.ai.settings = SimpleNamespace(
            name="Satou", enable_cloud=False,
            companion_memory=False, conversation_log=False,
            knowledge_enabled=True, knowledge_context_enabled=True,
            data_dir=self.directory, chat_model="qwen3.5:2b",
            num_ctx=4096, max_tokens=128, voice_max_tokens=128,
            keep_alive="30m", profile=False,
        )
        self.ai.memory = Mock()
        self.ai.memory.search.return_value = []
        self.ai.local = Mock()
        self.ai.local.chat.return_value = "Jawaban lokal dengan sumber"
        self.ai.local.chat_stream.return_value = iter(["Jawaban", " lokal"])
        self.ai.history = []

    def test_opt_in_knowledge_reaches_local_qwen_with_untrusted_label(self):
        self.ai.reply("Jelaskan informasi tentang Arknights")
        messages = self.ai.local.chat.call_args.args[1]
        content = "\n".join(m["content"] for m in messages)
        self.assertIn("REFERENSI WEB LOKAL", content)
        self.assertIn("DATA", content.upper())
        self.assertIn("https://example.org/arknights", content)

    def test_opt_out_does_not_inject_knowledge(self):
        self.ai.settings.knowledge_context_enabled = False
        self.ai.reply("Jelaskan informasi tentang Arknights")
        messages = self.ai.local.chat.call_args.args[1]
        self.assertNotIn("REFERENSI WEB LOKAL", str(messages))

    def test_streaming_voice_receives_knowledge(self):
        output = "".join(self.ai.reply_stream("Jelaskan informasi Arknights"))
        self.assertIn("Jawaban", output)
        messages = self.ai.local.chat_stream.call_args.args[1]
        self.assertIn("REFERENSI WEB LOKAL", str(messages))

    def test_cloud_override_does_not_forward_stored_web_evidence(self):
        self.ai.settings.enable_cloud = True
        self.ai.settings.gemini_key = "test"
        # Test-only authorization; no network request is made (mock provider).
        self.ai.settings.gemini_model = "gemini-3.5-flash-lite"
        self.ai.settings.gemini_free_project_confirmed = True
        self.ai.cloud = Mock()
        self.ai.cloud.chat.return_value = "Cloud response"
        self.ai.reply("!cloud Jelaskan informasi Arknights")
        messages = self.ai.cloud.chat.call_args.args[0]
        self.assertNotIn("REFERENSI WEB LOKAL", str(messages))


if __name__ == "__main__":
    unittest.main()
