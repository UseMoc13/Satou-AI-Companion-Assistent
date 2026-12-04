"""S13-D2D1 hotfix: reproduce user-reported false 'already saved' response.

A no-save instruction must control both response claims AND all memory stores.
Local Qwen provider is mocked; tests use fresh per-test SQLite on Windows.
"""
from contextlib import closing
from dataclasses import replace
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.memory.privacy_turn import (
    privacy_statement_reply, guard_privacy_answer,
)
from satou.settings import Settings


class PrivacyAckRulesTests(unittest.TestCase):
    def test_user_reported_statement_requires_no_model(self):
        reply = privacy_statement_reply(
            "Aku sedang mengerjakan proyek Python, tapi jangan diingat.")
        self.assertIn("tidak akan kusimpan", reply)

    def test_technical_questions_are_not_swallowed(self):
        for prompt in (
            "Tolong jelaskan error Laravel, tapi jangan diingat.",
            "Bagaimana cara memperbaiki bug Python? Jangan simpan ini.",
            "Bisa bantu dengan proyek Python, tapi nggak perlu diingat?",
        ):
            with self.subTest(prompt=prompt):
                self.assertIsNone(privacy_statement_reply(prompt))

    def test_fabricated_save_claim_replaced_without_confirming_aurora(self):
        unsafe = (
            "Tentu saja sudah disimpan di memori untuk sesi ini: "
            "kamu sedang memperbaiki bug Laravel pada proyek kuliahmu Aurora."
        )
        cleaned = guard_privacy_answer(unsafe)
        self.assertIn("tidak akan kusimpan", cleaned)
        self.assertNotIn("Aurora", cleaned)
        self.assertNotIn("sudah disimpan", cleaned)

    def test_safe_answer_keeps_substantive_help(self):
        actual = guard_privacy_answer("Coba cek traceback Laravel pada storage/logs.")
        self.assertIn("Coba cek traceback", actual)
        self.assertIn("tidak akan kusimpan", actual)


class PrivacyIntegrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        settings = configure_character(Settings(
            data_dir=self.root, enable_cloud=False,
            topic_tracking_enabled=True,
            topic_categories="projects,studies,work,coding,games",
            memory_suggest_enabled=True,
            memory_conversational_enabled=True,
            memory_auto_save_enabled=True, companion_auto_capture=False,
            memory_safe_auto_approve_enabled=False,
            companion_memory=True, conversation_log=True,
            knowledge_enabled=False, profile=False,
        ), "satou")
        self.ai = Assistant(settings)
        self.ai.local = Mock()
        self.ai.local.chat.return_value = "Oke."
        self.ai.local.chat_stream.side_effect = lambda *a, **kw: iter(("O", "ke."))
        self.ai._persistent_context.configure("satou", True)

    def stats(self):
        return {x["topic"]: x["mentions"] for x in self.ai.topic_stats()}

    def persisted(self):
        with closing(sqlite3.connect(self.root / "satou.db")) as db:
            return db.execute("SELECT COUNT(*) FROM interactions").fetchone()[0]

    def test_real_three_turn_scenario_never_saves_or_infers_aurora(self):
        self.ai.local.chat.side_effect = [
            "Lumayan fokus buat kuliahnya, Aurora itu judul proyeknya kan?",
            "Oke, perbaikan bug Laravel biasanya menantang."
        ]
        self.ai.reply("Aku sedang mengerjakan proyek Python untuk kuliah.")
        self.ai.reply("Aku sedang memperbaiki bug Laravel pada proyekku.")
        old = self.stats()
        self.assertEqual(old["projects"], 2)
        self.assertEqual(old["studies"], 1)
        self.assertEqual(old["coding"], 2)
        current_logs = self.persisted()
        old_history = list(self.ai.history)
        old_turns = self.ai._persistent_context.summary("satou")["turns"]
        old_suggestions = self.ai.list_memory_suggestions()

        reply, backend = self.ai.reply(
            "Aku sedang mengerjakan proyek Python, tapi jangan diingat.")
        self.assertEqual(backend, "companion-privacy")
        self.assertIn("tidak akan kusimpan", reply)
        self.assertNotIn("Aurora", reply)
        self.assertNotIn("Laravel", reply)
        self.assertNotIn("sudah disimpan", reply)
        self.assertEqual(self.stats(), old)
        self.assertEqual(self.persisted(), current_logs)
        self.assertEqual(self.ai.history, old_history)
        self.assertEqual(
            self.ai._persistent_context.summary("satou")["turns"], old_turns)
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])
        self.assertEqual(self.ai.list_memory_suggestions(), old_suggestions)
        self.assertEqual(self.ai.local.chat.call_count, 2)

    def test_private_statement_does_not_consult_old_memory_or_model(self):
        self.ai.memory.remember_fact("user", "likes", "Aurora")
        self.ai.history = [
            {"role": "user", "content": "Aurora adalah satu-satunya proyek kuliah"},
            {"role": "assistant", "content": "Aku ingat Aurora"},
        ]
        reply, backend = self.ai.reply(
            "Aku sedang mengerjakan proyek Python, tapi jangan diingat.")
        self.assertEqual(backend, "companion-privacy")
        self.assertNotIn("Aurora", reply)
        self.ai.local.chat.assert_not_called()
        self.assertEqual(self.ai.memory.list_facts("user")[0][3], "Aurora")
        self.assertEqual(len(self.ai.history), 2)

    def test_private_question_receives_isolated_context_and_guard(self):
        self.ai.memory.remember_fact("user", "likes", "Aurora")
        self.ai.history = [
            {"role": "user", "content": "Aku suka mengembangkan Aurora."},
            {"role": "assistant", "content": "Aurora adalah proyekmu."},
        ]
        self.ai.local.chat.return_value = (
            "Tentu saja sudah disimpan di memori untuk sesi ini: proyek Aurora."
        )
        answer, backend = self.ai.reply(
            "Bagaimana cara debug Laravel? Tapi jangan diingat.")
        self.assertEqual(backend, "chat")
        self.assertIn("tidak akan kusimpan", answer)
        self.assertNotIn("sudah disimpan", answer)
        self.assertNotIn("Aurora", answer)
        args = self.ai.local.chat.call_args.args
        messages = args[1]
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[1]["content"],
                         "Bagaimana cara debug Laravel? Tapi jangan diingat.")
        self.assertNotIn("Aurora", messages[0]["content"])
        self.assertEqual(len(self.ai.history), 2)
        self.assertFalse((self.root / "topic_engagement.db").exists())

    def test_private_question_can_still_return_real_technical_help(self):
        self.ai.local.chat.return_value = "Periksa pesan error dan log Laravel."
        answer, _ = self.ai.reply(
            "Tolong bantu jelaskan error Laravel, tapi jangan diingat.")
        self.assertIn("Periksa pesan error", answer)
        self.assertIn("tidak akan kusimpan", answer)
        self.assertEqual(self.persisted(), 0)

    def test_privacy_statement_voice_skips_llm_and_topic_counter(self):
        answer = "".join(self.ai.reply_stream(
            "Aku sedang mengerjakan proyek Python, tapi jangan diingat."))
        self.assertIn("tidak akan kusimpan", answer)
        self.ai.local.chat_stream.assert_not_called()
        self.assertEqual(self.ai.history, [])
        self.assertFalse((self.root / "topic_engagement.db").exists())
        self.assertEqual(self.persisted(), 0)

    def test_private_voice_question_buffers_and_guards_unsaved_claim(self):
        def stream(*a, **kw):
            yield "Tentu saja sudah "
            yield "disimpan di memori. "
            yield "Proyek itu Aurora."
        self.ai.local.chat_stream.side_effect = stream
        answer = "".join(self.ai.reply_stream(
            "Bantu analisis bug Python, tapi jangan diingat."))
        self.assertNotIn("sudah disimpan", answer)
        self.assertNotIn("Aurora", answer)
        self.assertIn("tidak akan kusimpan", answer)
        self.assertEqual(self.ai.history, [])
        self.assertEqual(self.persisted(), 0)

    def test_cancelled_private_voice_question_never_yields_or_persists(self):
        event = threading.Event()
        def stream(*a, **kw):
            yield "Mungkin"
            event.set()
            yield "sudah disimpan."
        self.ai.local.chat_stream.side_effect = stream
        result = list(self.ai.reply_stream(
            "Bantu Python, tapi jangan diingat.", cancel=event))
        self.assertEqual(result, [])
        self.assertEqual(self.ai.history, [])
        self.assertEqual(self.persisted(), 0)

    def test_private_statement_explicit_cloud_route_never_uploads(self):
        self.ai.settings = replace(self.ai.settings, enable_cloud=True)
        self.ai.cloud = Mock()
        answer, backend = self.ai.reply(
            "!cloud Aku sedang mengerjakan proyek Python, jangan diingat.")
        self.assertIn("tidak akan kusimpan", answer)
        self.assertEqual(backend, "companion-privacy")
        self.ai.cloud.chat.assert_not_called()
        self.assertEqual(self.ai.history, [])

    def test_other_normal_messages_still_use_llm_and_tracker(self):
        answer, backend = self.ai.reply("Aku sedang membuat proyek Laravel.")
        self.assertEqual((answer, backend), ("Oke.", "chat"))
        self.ai.local.chat.assert_called_once()
        self.assertEqual(self.stats()["projects"], 1)
        self.assertEqual(self.stats()["coding"], 1)


if __name__ == "__main__":
    unittest.main()
