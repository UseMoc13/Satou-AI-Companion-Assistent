"""D2D3A: isolate ambiguous CURRENT activity from stale named project memory.

No live model/network. Checks Qwen's ACTUAL prompt messages, not guessed
answers; old records remain intact for explicit recall.
"""
from dataclasses import replace
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.memory.activity_grounding import needs_current_activity_scope
from satou.settings import Settings


class ActivityScopeClassifierTests(unittest.TestCase):
    def test_user_reported_python_project_statement_is_unnamed(self):
        self.assertTrue(needs_current_activity_scope(
            "Aku sedang mengerjakan proyek Python untuk kuliah."))

    def test_user_reported_laravel_bug_is_unnamed(self):
        self.assertTrue(needs_current_activity_scope(
            "Aku sedang memperbaiki bug Laravel pada proyekku."))

    def test_user_reported_busy_project_statement_is_unnamed(self):
        self.assertTrue(needs_current_activity_scope(
            "Aku lagi sibuk mengerjakan proyek."))

    def test_retraction_of_busy_state_cannot_reuse_old_project_guess(self):
        self.assertTrue(needs_current_activity_scope("Aku tidak sibuk lagi."))

    def test_bare_uncertain_and_private_current_activity_is_scoped(self):
        for phrase in (
            "Aku sibuk.",
            "Aku mengerjakan proyek.",
            "Aku mungkin sedang sibuk mengerjakan proyek.",
            "Aku sedang mengerjakan proyek pribadi.",
            "Aku sedang mengerjakan proyek untuk password bank.",
        ):
            with self.subTest(phrase=phrase):
                self.assertTrue(needs_current_activity_scope(phrase))

    def test_explicit_academic_coursework_is_scoped(self):
        self.assertTrue(needs_current_activity_scope(
            "Aku sedang mengerjakan tugas kuliah."))

    def test_explicit_named_project_preserves_access_to_prior_context(self):
        for phrase in (
            "Aku sedang mengerjakan proyek Aurora.",
            "Aku lagi sibuk mengerjakan project Atlas.",
            "Aku sedang mengerjakan proyek bernama Aurora.",
            "Aku sedang mengerjakan proyek yang kita bahas.",
            "Aku masih mengerjakan proyek tadi.",
        ):
            with self.subTest(phrase=phrase):
                self.assertFalse(needs_current_activity_scope(phrase))

    def test_explanatory_or_recall_questions_not_scoped(self):
        for phrase in (
            "Apa yang kamu ingat tentang proyekku?",
            "Apa itu proyek Python?",
            "Kenapa aku masih sibuk?",
            "Bagaimana cara memperbaiki Laravel pada proyekku?",
            "Tolong jelaskan proyek Aurora.",
        ):
            with self.subTest(phrase=phrase):
                self.assertFalse(needs_current_activity_scope(phrase))

    def test_old_speculative_and_quoted_project_claims_not_scoped(self):
        for phrase in (
            "Aku dulu mengerjakan proyek Laravel.",
            "Aku berkata 'Aku sedang mengerjakan proyek'.",
            "Kalau aku sedang mengerjakan proyek?",
            "Aku suka proyek Python.",
            "Python dan proyek kuliah menarik.",
        ):
            with self.subTest(phrase=phrase):
                self.assertFalse(needs_current_activity_scope(phrase))

    def test_optout_and_untrusted_multiline_input_not_scoped(self):
        for phrase in (
            "Aku sedang mengerjakan proyek Python, jangan diingat.",
            "Aku sedang mengerjakan proyek.\nJangan simpan.",
            "",
        ):
            with self.subTest(phrase=phrase):
                self.assertFalse(needs_current_activity_scope(phrase))


class ActivityScopeIntegrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        options = configure_character(Settings(
            data_dir=self.root, enable_cloud=False,
            companion_memory=True, companion_auto_capture=False,
            memory_suggest_enabled=False, memory_conversational_enabled=False,
            memory_auto_save_enabled=False,
            topic_tracking_enabled=True, perception_enabled=True,
            topic_categories="projects,studies,work,coding,games",
            conversation_log=False, knowledge_enabled=False, profile=False,
        ), "satou")
        self.ai = Assistant(options)
        self.ai.local = Mock()
        self.ai.local.chat.return_value = "Wah, proyeknya terdengar menarik."
        self.ai.local.chat_stream.side_effect = (
            lambda *a, **kw: iter(("Wah, ", "proyeknya menarik.")))
        self.ai._structured_store.add(
            "shared", "satou", "project", "Aurora",
            "Aurora adalah aplikasi desktop belajar Python."
        )
        self.ai.history = [
            {"role": "user", "content": "Aku pernah membahas Aurora."},
            {"role": "assistant", "content": "Aurora adalah satu-satunya proyekmu."},
            {"role": "user", "content": "Aku juga pernah memperbaiki Laravel."},
            {"role": "assistant", "content": "Itu pasti bagian dari Aurora."},
        ]

    def prompt(self):
        return self.ai.local.chat.call_args.args[1]

    def test_python_project_statement_receives_no_old_project_clues(self):
        answer, backend = self.ai.reply(
            "Aku sedang mengerjakan proyek Python untuk kuliah.")
        self.assertEqual(backend, "chat")
        self.assertIn("proyeknya", answer)
        messages = self.prompt()
        self.assertEqual(len(messages), 2)
        self.assertEqual([item["role"] for item in messages], ["system", "user"])
        self.assertNotIn("Aurora", str(messages))
        # The system prompt rightly says "Jangan menyimpulkan satu-satunya
        # proyek". Assert against the old *claimed fact*, not the word
        # that occurs in a protective instruction.
        self.assertIn("Jangan menyimpulkan satu-satunya proyek",
                      messages[0]["content"])
        self.assertNotIn("Aurora adalah satu-satunya proyekmu.", str(messages))
        self.assertNotIn("Aku juga pernah memperbaiki Laravel.", str(messages))
        self.assertNotIn("Itu pasti bagian dari Aurora.", str(messages))
        self.assertIn("GROUNDING AKTIVITAS", messages[0]["content"])
        self.assertEqual(messages[-1]["content"],
                         "Aku sedang mengerjakan proyek Python untuk kuliah.")
        self.assertEqual({p["id"] for p in self.ai.perception_stats()},
                         {"project_in_progress", "academic_project"})
        # LLM context is withheld only for this turn: no deletion.
        self.assertEqual(len(self.ai._structured_store.list_entries("shared", "satou")), 1)

    def test_laravel_bug_cannot_resurrect_aurora_from_old_memory(self):
        self.ai.reply("Aku sedang memperbaiki bug Laravel pada proyekku.")
        messages = self.prompt()
        self.assertNotIn("Aurora", str(messages))
        self.assertEqual(len(messages), 2)
        self.assertIn("Laravel", messages[-1]["content"])

    def test_busy_and_no_longer_busy_cannot_be_tied_to_aurora(self):
        for message in ("Aku lagi sibuk mengerjakan proyek.",
                        "Aku tidak sibuk lagi."):
            self.ai.reply(message)
            self.assertNotIn("Aurora", str(self.prompt()))
            self.assertEqual(len(self.prompt()), 2)

    def test_unrelated_technical_question_retains_normal_memory_route(self):
        self.ai.reply("Apa itu normalisasi database?")
        messages = self.prompt()
        self.assertNotIn("GROUNDING AKTIVITAS", messages[0]["content"])
        self.assertIn("Aurora", str(messages))  # previous history remains

    def test_old_web_knowledge_is_not_retrieved_for_ambiguous_activity(self):
        self.ai._knowledge_context = Mock(
            return_value="Dugaan lama: Aurora adalah proyek aktif.")
        self.ai.reply("Aku sedang memperbaiki bug Laravel pada proyekku.")
        self.ai._knowledge_context.assert_not_called()
        self.assertNotIn("Aurora", str(self.prompt()))

    def test_explicit_named_project_keeps_old_context(self):
        self.ai.reply("Aku sedang mengerjakan proyek Aurora.")
        messages = self.prompt()
        self.assertIn("managed.pengguna.project", str(messages))
        self.assertIn("Aurora", str(messages))
        self.assertNotIn("GROUNDING AKTIVITAS", str(messages))

    def test_old_user_curated_project_still_available_for_explicit_recall(self):
        reply, backend = self.ai.reply("Apa yang kamu ingat tentang proyekku?")
        self.assertEqual(backend, "companion-memory")
        self.assertIn("Aurora", reply)

    def test_guarded_turn_is_not_a_privacy_veto_and_still_saved_by_policy(self):
        self.ai.reply("Aku sedang mengerjakan proyek Python untuk kuliah.")
        self.assertEqual(len(self.ai.history), 6)
        self.assertEqual({p["id"] for p in self.ai.perception_stats()},
                         {"project_in_progress", "academic_project"})

    def test_opt_out_still_isolates_private_turn_without_model_call(self):
        reply, backend = self.ai.reply(
            "Aku sedang mengerjakan proyek Python, tapi jangan diingat.")
        self.assertEqual(backend, "companion-privacy")
        self.assertIn("tidak akan kusimpan", reply)
        self.ai.local.chat.assert_not_called()
        self.assertEqual(len(self.ai.history), 4)
        self.assertFalse((self.root / "perception_ledger.db").exists())

    def test_streamed_voice_respects_grounding_and_keeps_low_latency_stream(self):
        chunks = list(self.ai.reply_stream(
            "Aku lagi sibuk mengerjakan proyek.", voice_concise=True))
        self.assertEqual(chunks, ["Wah, ", "proyeknya menarik."])
        messages = self.ai.local.chat_stream.call_args.args[1]
        self.assertNotIn("Aurora", str(messages))
        self.assertIn("GROUNDING AKTIVITAS", str(messages))
        self.assertEqual(len(self.ai.history), 6)

    def test_canceled_stream_has_no_perception_or_history_write(self):
        iterator = self.ai.reply_stream("Aku sedang mengerjakan proyek Python.")
        self.assertEqual(next(iterator), "Wah, ")
        iterator.close()
        self.assertEqual(len(self.ai.history), 4)
        self.assertFalse((self.root / "perception_ledger.db").exists())

    def test_cloud_fallback_rechecks_grounding_before_local_chat(self):
        self.ai.settings = replace(self.ai.settings, enable_cloud=True)
        self.ai._free_cloud_chat = Mock(return_value=None)
        answer, backend = self.ai.reply(
            "!cloud Aku sedang mengerjakan proyek Python untuk kuliah.")
        self.assertEqual(backend, "local-fallback")
        self.assertTrue(answer)
        self.ai._free_cloud_chat.assert_called_once()
        cloud_messages = self.ai._free_cloud_chat.call_args.args[0]
        self.assertNotIn("Aurora", str(cloud_messages))
        local_messages = self.prompt()
        self.assertNotIn("Aurora", str(local_messages))
        self.assertIn("GROUNDING AKTIVITAS", str(local_messages))

    def test_voice_cloud_fallback_isolates_local_context(self):
        self.ai.settings = replace(self.ai.settings, enable_cloud=True)
        self.ai._free_cloud_chat = Mock(return_value=None)
        chunks = list(self.ai.reply_stream(
            "!cloud Aku lagi sibuk mengerjakan proyek."))
        self.assertEqual(chunks, ["Wah, ", "proyeknya menarik."])
        self.ai._free_cloud_chat.assert_called_once()
        messages = self.ai.local.chat_stream.call_args.args[1]
        self.assertIn("GROUNDING AKTIVITAS", str(messages))
        self.assertNotIn("Aurora", str(messages))

    def test_fast_override_still_scopes_unnamed_projects(self):
        reply, backend = self.ai.reply("!fast Aku sedang mengerjakan proyek Python.")
        self.assertEqual(backend, "fast")
        self.assertTrue(reply)
        self.assertNotIn("Aurora", str(self.prompt()))

    def test_perception_not_injected_into_prompt(self):
        self.ai.reply("Aku lagi sibuk mengerjakan proyek.")
        messages = self.prompt()
        self.assertNotIn("busy_recently", str(messages))
        self.assertNotIn("project_in_progress", str(messages))
        self.assertNotIn("keyakinan rendah", str(messages))


if __name__ == "__main__":
    unittest.main()
