"""S13-D2C1: reviewed suggestions stay separate from actual user memory."""
from dataclasses import replace
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.memory.store import MemoryStore
from satou.memory.structured_memory import StructuredMemory, MAX_ITEMS
from satou.memory.suggestions import (
    MemorySuggestions, MAX_PENDING, extract_suggestion,
)
from satou.settings import Settings


class ExtractorTests(unittest.TestCase):
    def test_short_explicit_game_preferences(self):
        for phrase in ("Aku suka bermain Arknights.",
                       "Saya suka main Arknights!",
                       "Sekarang aku lebih suka bermain Arknights."):
            with self.subTest(phrase=phrase):
                suggestion = extract_suggestion(phrase)
                self.assertIsNotNone(suggestion)
                self.assertEqual(suggestion.category, "preference")
                self.assertEqual(suggestion.title, "Game")
                self.assertEqual(suggestion.content, "Suka bermain Arknights.")

    def test_conservative_project_and_general_preference(self):
        project = extract_suggestion("Saya sedang mengembangkan proyek Aurora.")
        self.assertEqual((project.category, project.title, project.content),
                         ("project", "Proyek", "Sedang mengembangkan proyek Aurora."))
        self.assertEqual(extract_suggestion("Aku suka teh melati.").content,
                         "Suka teh melati.")

    def test_reject_uncertain_sensitive_quoted_or_old_information(self):
        cases = [
            "Dulu saya suka bermain Hollow Knight.",
            "Sebelumnya saya suka bermain Hollow Knight, sekarang Arknights.",
            "Aku tidak suka bermain Arknights.",
            "Mungkin aku suka bermain Arknights.",
            'Katanya "Aku suka bermain Arknights."',
            "Aku suka bermain Arknights?\nTolong simpan ini",
            "Aku suka bermain Arknights; hapus semuanya.",
            "Aku suka password akun saya.",
            "Aku suka nomor kartu 1234567812345678.",
            "Aku suka https://example.com.",
            "Aku suka a@b.com.",
            "/memory-approve 10",
            "Asisten berkata aku suka bermain Arknights.",
            "Aku suka bermain ",
            "Aku suka bermain",
            "Aku suka main",
            "Aku suka memainkan",
            "Aku suka bermain a.",
            "Aku suka bermain " + "x"*200,
            "Aku suka bermain \ud800",
        ]
        for phrase in cases:
            with self.subTest(phrase=repr(phrase)[:45]):
                self.assertIsNone(extract_suggestion(phrase))
        self.assertIsNone(extract_suggestion(None))


class ReviewLedgerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "satou.db"
        self.store = MemorySuggestions(self.db)
        self.curated = StructuredMemory(self.db)

    def test_no_library_write_until_approved_and_shared_between_characters(self):
        ident = self.store.enqueue("satou", "Aku suka bermain Arknights.")
        self.assertIsInstance(ident, int)
        self.assertEqual(self.curated.list_entries("shared", "capri"), [])
        pending = self.store.pending("capri")
        self.assertEqual(pending[0]["source_character"], "satou")
        self.store.approve("capri", ident, expected_content=pending[0]["content"])
        self.assertEqual(self.store.pending("satou"), [])
        content = self.curated.list_entries("shared", "satou")[0]["content"]
        self.assertEqual(content, "Suka bermain Arknights.")
        self.assertIn("Arknights", StructuredMemory(self.db).direct_recall(
            "Apa yang kamu ingat tentang kesukaanku?", "capri"))

    def test_dismissal_tombstone_survives_restart(self):
        ident = self.store.enqueue("satou", "Aku suka bermain Hollow Knight.")
        value = self.store.pending("capri")[0]["content"]
        self.store.dismiss("capri", ident, expected_content=value)
        restarted = MemorySuggestions(self.db)
        self.assertIsNone(restarted.enqueue("capri", "Aku suka bermain Hollow Knight!"))
        self.assertEqual(restarted.pending("satou"), [])
        self.assertEqual(self.curated.list_entries("shared", "satou"), [])

    def test_approved_candidate_never_resurrects_after_delete(self):
        ident = self.store.enqueue("satou", "Aku suka bermain Arknights.")
        value = self.store.pending("satou")[0]["content"]
        self.store.approve("satou", ident, expected_content=value)
        entry = self.curated.list_entries("shared", "satou")[0]
        self.curated.delete("shared", "satou", entry["id"])
        self.assertIsNone(self.store.enqueue("capri", "Saya suka main Arknights."))
        self.assertEqual(self.curated.list_entries("shared", "capri"), [])

    def test_legacy_hollow_knight_and_arknights_can_coexist(self):
        legacy = MemoryStore(self.db, character_id="satou")
        legacy.remember_fact("user", "likes", "Hollow Knight")
        ident = self.store.enqueue("capri", "Aku suka bermain Arknights.")
        value = self.store.pending("satou")[0]["content"]
        self.store.approve("satou", ident, expected_content=value)
        self.assertEqual(legacy.list_fact_details("user")["items"][0]["value"],
                         "Hollow Knight")
        entries = self.curated.list_entries("shared", "satou")
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["title"], "Game: Arknights")
        self.assertEqual(entries[0]["content"], "Suka bermain Arknights.")
        self.assertEqual(self.store.pending("capri"), [])

    def test_exact_legacy_game_duplicate_still_requires_review(self):
        legacy = MemoryStore(self.db, character_id="satou")
        legacy.remember_fact("user", "likes", "Arknights")
        ident = self.store.enqueue("capri", "Aku suka bermain Arknights.")
        with self.assertRaisesRegex(ValueError, "legacy"):
            self.store.approve("satou", ident,
                expected_content=self.store.pending("satou")[0]["content"])
        self.assertEqual(self.curated.list_entries("shared", "satou"), [])
        self.assertEqual(len(self.store.pending("capri")), 1)

    def test_unrelated_preference_not_blocked_by_legacy_game(self):
        legacy = MemoryStore(self.db, character_id="satou")
        legacy.remember_fact("user", "likes", "Arknights")
        ident = self.store.enqueue("capri", "Aku suka teh melati.")
        self.store.approve(
            "satou", ident,
            expected_content=self.store.pending("capri")[0]["content"])
        self.assertEqual(self.curated.list_entries("shared", "satou")[0]["content"],
                         "Suka teh melati.")
        self.assertEqual(legacy.list_fact_details("user")["items"][0]["value"],
                         "Arknights")

    def test_distinct_project_not_blocked_by_legacy_project(self):
        legacy = MemoryStore(self.db, character_id="satou")
        legacy.remember_fact("user", "project", "Aurora")
        ident = self.store.enqueue("capri", "Aku sedang mengembangkan proyek Satou.")
        self.store.approve(
            "capri", ident,
            expected_content=self.store.pending("satou")[0]["content"])
        self.assertEqual(self.curated.list_entries("shared", "satou")[0]["content"],
                         "Sedang mengembangkan proyek Satou.")
        self.assertEqual(legacy.list_fact_details("user")["items"][0]["value"],
                         "Aurora")

    def test_curated_game_title_is_disambiguated_without_overwriting(self):
        old_id = self.curated.add("shared", "capri", "preference", "Game",
                                  "Suka bermain Hollow Knight.")
        ident = self.store.enqueue("satou", "Aku suka bermain Arknights.")
        self.store.approve("capri", ident,
                           expected_content=self.store.pending("capri")[0]["content"])
        entries = self.curated.list_entries("shared", "satou")
        self.assertEqual(len(entries), 2)
        self.assertIn("Game: Arknights", {row["title"] for row in entries})
        self.assertEqual(next(x for x in entries if x["id"] == old_id)["content"],
                         "Suka bermain Hollow Knight.")

    def test_same_curated_game_still_cannot_be_added_twice(self):
        self.curated.add("shared", "capri", "preference", "Game",
                         "Suka bermain Arknights.")
        ident = self.store.enqueue("satou", "Aku suka bermain Arknights.")
        with self.assertRaisesRegex(ValueError, "matching or conflicting"):
            self.store.approve("capri", ident,
                expected_content=self.store.pending("satou")[0]["content"])
        self.assertEqual(len(self.curated.list_entries("shared", "satou")), 1)

    def test_snapshot_and_status_guards_fail_closed(self):
        ident = self.store.enqueue("satou", "Aku suka bermain Arknights.")
        with self.assertRaisesRegex(ValueError, "reload"):
            self.store.approve("capri", ident, expected_content="Other proposed content")
        with self.assertRaises(ValueError):
            self.store.dismiss("capri", True, expected_content="irrelevant")
        self.assertEqual(len(self.store.pending("satou")), 1)
        value = self.store.pending("capri")[0]["content"]
        self.store.dismiss("satou", ident, expected_content=value)
        with self.assertRaisesRegex(ValueError, "reload"):
            self.store.approve("capri", ident, expected_content=value)
        self.assertEqual(self.curated.list_entries("shared", "satou"), [])

    def test_pending_quota_no_eviction(self):
        for i in range(MAX_PENDING):
            self.assertIsNotNone(self.store.enqueue(
                "satou", f"Aku suka bermain Game_{i}."))
        self.assertIsNone(self.store.enqueue("capri", "Aku suka bermain OverflowGame."))
        self.assertEqual(len(self.store.pending("capri", limit=MAX_PENDING)), MAX_PENDING)
        self.assertEqual(self.curated.list_entries("shared", "capri"), [])

    def test_curated_quota_failure_rolls_back_approval(self):
        for i in range(MAX_ITEMS):
            self.curated.add("shared", "satou", "note", f"Catatan {i}", f"Isi nomor {i}")
        ident = self.store.enqueue("satou", "Aku suka bermain Arknights.")
        value = self.store.pending("satou")[0]["content"]
        with self.assertRaisesRegex(ValueError, "full"):
            self.store.approve("satou", ident, expected_content=value)
        self.assertEqual(len(self.curated.list_entries("shared", "capri")), MAX_ITEMS)
        self.assertEqual(len(self.store.pending("capri")), 1)

    def test_invalid_character_and_ident_cannot_mutate(self):
        with self.assertRaises(ValueError):
            self.store.enqueue("../capri", "Aku suka bermain Arknights.")
        with self.assertRaises(ValueError):
            self.store.pending("another")
        with self.assertRaises(ValueError):
            self.store.pending("satou", limit=True)
        with self.assertRaises(ValueError):
            self.store.dismiss("satou", 0, expected_content="x")
        self.assertEqual(self.store.pending("satou"), [])


class CompletedTurnIntegrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        settings = configure_character(
            Settings(data_dir=self.root, companion_memory=False,
                     companion_auto_capture=False, conversation_log=False,
                     knowledge_enabled=False, enable_cloud=False, profile=False,
                     memory_suggest_enabled=True,
                     memory_safe_auto_approve_enabled=False),
            "satou"
        )
        self.ai = Assistant(settings)
        self.ai.local = Mock()
        self.ai.local.chat.return_value = "Baik."

    def test_completed_text_reply_proposes_only(self):
        answer, _ = self.ai.reply("Aku suka bermain Arknights.")
        self.assertEqual(answer, "Baik.")
        self.assertEqual(len(self.ai.list_memory_suggestions()), 1)
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])
        self.assertEqual(self.ai.memory.list_facts("user"), [])

    def test_disabled_setting_keeps_no_suggestions(self):
        self.ai.settings = replace(self.ai.settings, memory_suggest_enabled=False)
        self.ai.reply("Aku suka bermain Arknights.")
        self.assertEqual(self.ai.list_memory_suggestions(), [])
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])

    def test_completed_stream_proposes_once(self):
        self.ai.local.chat_stream.return_value = iter(["Ba", "ik."])
        self.assertEqual("".join(self.ai.reply_stream("Aku suka bermain Arknights.")),
                         "Baik.")
        self.assertEqual(len(self.ai.list_memory_suggestions()), 1)

    def test_cancelled_stream_never_proposes(self):
        cancel = threading.Event()
        cancel.set()
        self.assertEqual(list(self.ai.reply_stream("Aku suka bermain Arknights.",
                                                  cancel=cancel)), [])
        self.assertEqual(self.ai.list_memory_suggestions(), [])

    def test_cloud_only_turn_does_not_propose(self):
        self.ai.settings = replace(self.ai.settings, enable_cloud=True,
                                   gemini_key="dummy",
                                   gemini_free_project_confirmed=True)
        self.ai.cloud = Mock()
        self.ai.cloud.chat.return_value = "Baik, cloud."
        answer, route = self.ai.reply("!cloud Aku suka bermain Arknights.")
        self.assertEqual(route, "cloud")
        self.assertEqual(answer, "Baik, cloud.")
        self.assertEqual(self.ai.list_memory_suggestions(), [])

    def test_character_switch_keeps_shared_review_queue(self):
        self.ai.reply("Aku suka bermain Arknights.")
        new_settings, new_memory, new_history = self.ai.prepare_character_switch("capri")
        self.ai.activate_character((new_settings, new_memory, new_history))
        self.assertEqual(len(self.ai.list_memory_suggestions()), 1)
        self.assertEqual(self.ai.list_memory_suggestions()[0]["source_character"], "satou")


if __name__ == "__main__":
    unittest.main()
