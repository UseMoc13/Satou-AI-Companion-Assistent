"""H39-NE1E.7A: synthetic-only auto-approval acceptance tests.

No real profile, network, Qwen, Groq, desktop session or user memory.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from threading import Event
import sqlite3
import unittest

from satou.core.assistant import Assistant
from satou.memory.safe_auto_approve_h39ne1e7a import (
    approve_fresh_explicit_user_fact,
)
from satou.memory.store import MemoryStore
from satou.memory.structured_memory import StructuredMemory


class SafeAutoMemoryTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.memory = MemoryStore(self.directory / "satou.db", character_id="capri")
        self.structured = StructuredMemory(self.directory / "satou.db")
        # Only exercise the existing in-process memory path; do not initialize
        # any real Ollama/Groq provider, microphone or avatar.
        self.assistant = object.__new__(Assistant)
        self.assistant.settings = SimpleNamespace(
            character_id="capri",
            data_dir=self.directory,
            companion_enabled=True,
            memory_suggest_enabled=True,
            memory_safe_auto_approve_enabled=True,
            companion_auto_capture=False,
            profile=False,
            enable_cloud=False,
            conversation_log=False,
            topic_tracking_enabled=False,
        )
        self.assistant._suggestion_store = None
        self.assistant.history = []

    @property
    def suggestions(self):
        return self.assistant._memory_suggestions()

    def observe(self, utterance, *, backend="chat", ordinary=True):
        self.assistant._maybe_suggest_memory(
            utterance, backend=backend, allow_auto=ordinary)

    def shared(self):
        return self.structured.list_entries("shared", "capri")

    def test_explicit_project_saved_automatically_when_opted_in(self):
        self.observe("Saya sedang mengerjakan proyek Atlas.")
        items = self.shared()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["category"], "project")
        self.assertEqual(items[0]["content"], "Sedang mengembangkan proyek Atlas.")
        self.assertEqual(self.suggestions.pending("capri"), [])
        with self.memory.connect() as db:
            status = db.execute("SELECT status FROM memory_suggestions").fetchone()[0]
        self.assertEqual(status, "approved")

    def test_preference_saved_to_shared_memory(self):
        self.observe("Saya suka bermain Arknights.")
        self.assertEqual(len(self.shared()), 1)
        self.assertEqual(self.shared()[0]["category"], "preference")

    def test_no_setting_means_review_only(self):
        self.assistant.settings.memory_safe_auto_approve_enabled = False
        self.observe("Saya sedang mengerjakan proyek Atlas.")
        self.assertEqual(self.shared(), [])
        self.assertEqual(len(self.suggestions.pending("capri")), 1)

    def test_suggestions_disabled_means_no_writes(self):
        self.assistant.settings.memory_suggest_enabled = False
        self.observe("Saya sedang mengerjakan proyek Atlas.")
        self.assertEqual(self.shared(), [])
        with self.memory.connect() as db:
            self.assertIsNone(db.execute(
                "SELECT 1 FROM sqlite_master WHERE name='memory_suggestions'"
            ).fetchone())

    def test_legacy_auto_capture_disables_curated_auto_approval(self):
        self.assistant.settings.companion_auto_capture = True
        self.observe("Saya sedang mengerjakan proyek Atlas.")
        self.assertEqual(self.shared(), [])
        self.assertEqual(len(self.suggestions.pending("capri")), 1)

    def test_not_an_ordinary_local_turn_is_review_only(self):
        self.observe("Saya sedang mengerjakan proyek Atlas.", ordinary=False)
        self.assertEqual(self.shared(), [])
        self.assertEqual(len(self.suggestions.pending("capri")), 1)

    def test_explicit_cloud_no_candidate(self):
        self.observe("Saya sedang mengerjakan proyek Atlas.", backend="cloud")
        self.assertEqual(self.shared(), [])
        self.assertEqual(self.suggestions.pending("capri"), [])

    def test_privacy_veto_never_writes(self):
        self.observe("Saya suka bermain Arknights. Jangan simpan.")
        self.assertEqual(self.shared(), [])
        self.assertEqual(self.suggestions.pending("capri"), [])

    def test_uncertainty_hypothetical_and_negation_rejected(self):
        for text in (
            "Sepertinya saya suka bermain Arknights.",
            "Misalnya saya suka bermain Arknights.",
            "Saya tidak suka bermain Arknights.",
            "Dulu saya suka bermain Arknights.",
            "Teman saya sedang mengerjakan proyek Atlas.",
            "Saya suka Arknights, tapi bercanda.",
            "Saya sedang mengerjakan proyek Atlas?",
            'Dia berkata "Saya suka bermain Arknights."',
        ):
            with self.subTest(text=text):
                self.observe(text)
        self.assertEqual(self.shared(), [])
        self.assertEqual(self.suggestions.pending("capri"), [])

    def test_sensitivity_filter_rejects_password_or_private_details(self):
        for text in (
            "Saya suka password rahasia.",
            "Saya sedang mengerjakan proyek dengan api key 12345.",
            "Saya suka https://example.test/private.",
        ):
            with self.subTest(text=text):
                self.observe(text)
        self.assertEqual(self.shared(), [])
        self.assertEqual(self.suggestions.pending("capri"), [])

    def test_repeat_utterance_does_not_duplicate(self):
        text = "Saya sedang mengerjakan proyek Atlas."
        self.observe(text)
        self.observe(text)
        self.assertEqual(len(self.shared()), 1)
        with self.memory.connect() as db:
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM memory_suggestions").fetchone()[0], 1)

    def test_manual_delete_does_not_relearn_same_utterance(self):
        text = "Saya sedang mengerjakan proyek Atlas."
        self.observe(text)
        item = self.shared()[0]
        self.structured.delete("shared", "capri", item["id"])
        self.observe(text)
        self.assertEqual(self.shared(), [])
        self.assertEqual(self.suggestions.pending("capri"), [])

    def test_conflicting_curated_title_remains_pending(self):
        self.structured.add("shared", "capri", "project", "Proyek",
                            "Sedang mengembangkan proyek Atlas versi lama.")
        # The new suggestion uses the same generic title "Proyek", so it
        # must not silently replace the existing curated entry.
        self.observe("Saya sedang mengerjakan proyek Atlas.")
        self.assertEqual(len(self.shared()), 1)
        self.assertEqual(len(self.suggestions.pending("capri")), 1)

    def test_existing_legacy_fact_is_not_rewritten(self):
        self.memory.remember_fact("user", "project", "Atlas")
        before = self.memory.list_facts("user")
        self.observe("Saya sedang mengerjakan proyek Atlas.")
        self.assertEqual(self.memory.list_facts("user"), before)
        self.assertEqual(self.shared(), [])
        self.assertEqual(len(self.suggestions.pending("capri")), 1)

    def test_legacy_preference_subject_is_review_only(self):
        self.memory.remember_fact("user", "likes", "Suka Arknights sejak lama.")
        self.observe("Saya suka bermain Arknights.")
        self.assertEqual(self.shared(), [])
        self.assertEqual(len(self.suggestions.pending("capri")), 1)

    def test_legacy_prefix_collision_does_not_block_distinct_project(self):
        self.memory.remember_fact("user", "project", "Proyek AtlasII masih berjalan.")
        self.observe("Saya sedang mengerjakan proyek Atlas.")
        self.assertEqual(len(self.shared()), 1)

    def test_cross_character_shared_candidate_does_not_duplicate(self):
        self.observe("Saya sedang mengerjakan proyek Atlas.")
        self.assistant.settings.character_id = "satou"
        self.observe("Saya sedang mengerjakan proyek Atlas.")
        self.assertEqual(len(self.shared()), 1)

    def test_without_companion_no_auto_or_suggestions(self):
        self.assistant.settings.companion_enabled = False
        self.observe("Saya sedang mengerjakan proyek Atlas.")
        self.assertEqual(self.shared(), [])
        self.assertEqual(self.suggestions.pending("capri"), [])

    def test_forged_id_cannot_approve_old_pending_item(self):
        self.assistant.settings.memory_safe_auto_approve_enabled = False
        self.observe("Saya sedang mengerjakan proyek Atlas.")
        previous = self.suggestions.pending("capri")[0]["id"]
        self.assertFalse(approve_fresh_explicit_user_fact(
            self.suggestions, "capri", "Saya suka bermain Arknights.", previous))
        self.assertEqual(self.shared(), [])

    def test_other_character_cannot_approve_item(self):
        self.assistant.settings.memory_safe_auto_approve_enabled = False
        self.observe("Saya sedang mengerjakan proyek Atlas.")
        previous = self.suggestions.pending("capri")[0]["id"]
        self.assertFalse(approve_fresh_explicit_user_fact(
            self.suggestions, "satou", "Saya sedang mengerjakan proyek Atlas.", previous))
        self.assertEqual(self.shared(), [])

    def test_invalid_pending_identifiers_rejected(self):
        store = self.suggestions
        for ident in (None, True, -1, "1", 0):
            self.assertFalse(approve_fresh_explicit_user_fact(
                store, "capri", "Saya sedang mengerjakan proyek Atlas.", ident))

    def _stub_direct_local_turn(self):
        # Test real reply/voice lifecycle without starting either model.
        from contextlib import ExitStack
        stack = ExitStack()
        self.addCleanup(stack.close)
        for method, value in (
            ("_conversational_control", None),
            ("_proactive_game_followup", None),
            ("_direct_reply", ("Respons sintetis.", "companion-memory")),
            ("_observe_direct_recall_shadow", None),
            ("_persist_turn", None),
        ):
            stack.enter_context(patch.object(self.assistant, method, return_value=value))

    def test_real_reply_direct_path_auto_saves_after_success(self):
        self._stub_direct_local_turn()
        answer, _ = self.assistant.reply("Saya sedang mengerjakan proyek Atlas.")
        self.assertEqual(answer, "Respons sintetis.")
        self.assertEqual(len(self.shared()), 1)

    def test_real_reply_stream_saves_only_after_completed_yield(self):
        self._stub_direct_local_turn()
        chunks = self.assistant.reply_stream("Saya sedang mengerjakan proyek Atlas.")
        self.assertEqual(next(chunks), "Respons sintetis.")
        self.assertEqual(self.shared(), [])
        self.assertEqual(list(chunks), [])
        self.assertEqual(len(self.shared()), 1)

    def test_cancel_or_close_stream_never_auto_saves(self):
        self._stub_direct_local_turn()
        stopped = Event()
        stopped.set()
        self.assertEqual(list(self.assistant.reply_stream(
            "Saya sedang mengerjakan proyek Atlas.", cancel=stopped)), [])
        self.assertEqual(self.shared(), [])
        chunks = self.assistant.reply_stream("Saya sedang mengerjakan proyek Atlas.")
        self.assertEqual(next(chunks), "Respons sintetis.")
        chunks.close()
        self.assertEqual(self.shared(), [])

    def test_no_model_inference_or_network_dependency(self):
        from satou.memory import safe_auto_approve_h39ne1e7a as module
        self.assertNotIn("Ollama", module.__dict__)
        self.assertNotIn("Groq", module.__dict__)
        self.assertNotIn("Gemini", module.__dict__)
        self.assertNotIn("requests", module.__dict__)
        self.assertNotIn("httpx", module.__dict__)


if __name__ == "__main__":
    unittest.main()
