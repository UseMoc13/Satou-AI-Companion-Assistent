"""S13-D2C3B opt-in Natural Auto-Memory unit & integration regression tests.

No network/model/voice device calls. Tests use temporary SQLite databases and
fake local model outputs. Database handles must be closed on Windows.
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
from satou.memory.memory_consent import (
    no_memory_requested, auto_memory_authorized,
)
from satou.settings import Settings


class ConsentPolicyTests(unittest.TestCase):
    def test_inline_and_standalone_veto_forms(self):
        for phrase in (
            "Jangan simpan.", "Jangan diingat", "jangan dicatat ya",
            "Nggak perlu diingat.", "nggak usah simpan",
            "ga usah disimpan", "tidak perlu disimpan",
            "Enggak usah diingat", "off the record",
            "Ngga perlu diinget ya", "jangan disimpen",
            "Belum tamat, cuma lagi bosen dan mau coba game lain dulu, "
            "tapi yang ini nggak perlu diingat ya.",
        ):
            with self.subTest(phrase=phrase):
                self.assertTrue(no_memory_requested(phrase))

    def test_normal_negations_not_optout(self):
        for phrase in (
            "Aku tidak suka permainan itu.",
            "Belum tamat Hollow Knight.",
            "Aku sekarang lagi main Arknights.",
            "Aku nggak bosan main Arknights.",
            None, True, 22, "",
        ):
            with self.subTest(phrase=phrase):
                self.assertFalse(no_memory_requested(phrase))

    def test_auto_requires_all_three_optins_and_no_old_auto_capture(self):
        base = configure_character(Settings(
            memory_suggest_enabled=True,
            memory_conversational_enabled=True,
            memory_auto_save_enabled=True,
            companion_auto_capture=False,
        ), "satou")
        self.assertTrue(auto_memory_authorized(base))
        for flag in ("memory_suggest_enabled", "memory_conversational_enabled",
                     "memory_auto_save_enabled"):
            self.assertFalse(auto_memory_authorized(replace(base, **{flag: False})))
        self.assertFalse(auto_memory_authorized(replace(
            base, companion_auto_capture=True)))
        self.assertFalse(auto_memory_authorized(replace(base, character_id="")))


class AutoDialogueTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.settings = configure_character(Settings(
            data_dir=self.root, enable_cloud=False,
            memory_suggest_enabled=True, memory_conversational_enabled=True,
            memory_auto_save_enabled=True, companion_auto_capture=False,
            initiative_mode="off",  # Test deterministic D2C3B, not D2D3B.
            companion_memory=False, conversation_log=False,
            knowledge_enabled=False, profile=False,
        ), "satou")
        self.ai = Assistant(self.settings)
        self.ai.local = Mock()
        self.ai.local.chat.return_value = "Wah, menarik."
        self.ai.local.chat_stream.side_effect = (
            lambda *a, **kw: iter(("Wah, ", "menarik.")))

    def seed_previous(self):
        self.ai.memory.remember_fact("user", "likes", "Hollow Knight")

    def start(self):
        self.seed_previous()
        reply, _backend = self.ai.reply("Sekarang aku lagi main Arknights.")
        self.assertIn("Hollow Knight", reply)

    def records(self):
        return self.ai._structured_store.list_entries("shared", "satou")

    def journal(self):
        with closing(sqlite3.connect(self.root / "satou.db")) as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE "
                              "type='table' AND name='confirmed_game_activity'").fetchone():
                return []
            return db.execute("SELECT source_character,game,activity,previous_game,"
                              "previous_status,save_policy FROM confirmed_game_activity").fetchall()

    def test_new_auto_answer_saves_in_same_turn_no_permission_question(self):
        self.start()
        self.assertEqual(self.records(), [])
        reply, backend = self.ai.reply(
            "Belum tamat sih, cuma lagi bosen dan mau coba game lain dulu.")
        self.assertEqual(backend, "companion-dialogue")
        self.assertNotIn("Boleh kusimpan", reply)
        self.assertIn("Arknights", reply)
        entry = self.records()[0]
        self.assertEqual(entry["title"], "Aktivitas: Arknights")
        self.assertIn("Hollow Knight belum tamat", entry["content"])
        self.assertIn("Alasan: bosan", entry["content"])
        self.assertEqual(self.journal()[0][5], "automatic")
        self.assertEqual(self.ai.memory.list_facts("user")[0][3], "Hollow Knight")

    def test_reason_only_reply_can_complete_without_second_permission(self):
        self.start()
        reply, route = self.ai.reply("Aku lagi bosen.")
        self.assertEqual(route, "companion-dialogue")
        self.assertNotIn("Boleh kusimpan", reply)
        self.assertIn("bosan", self.records()[0]["content"])

    def test_normal_manual_clarification_unaffected(self):
        self.start()
        self.ai.settings = replace(self.ai.settings, memory_auto_save_enabled=False)
        reply, backend = self.ai.reply("Belum tamat, coba main game lain dulu.")
        self.assertEqual(backend, "companion-dialogue")
        self.assertIn("Boleh kusimpan", reply)
        self.assertEqual(self.records(), [])
        answer, backend = self.ai.reply("ya simpan")
        self.assertEqual(backend, "companion-dialogue")
        self.assertIn("Sudah kusimpan", answer)
        self.assertEqual(self.journal()[0][5], "explicit")

    def test_off_review_and_partial_optin_no_auto_save(self):
        for flags in (
            dict(memory_suggest_enabled=False),
            dict(memory_conversational_enabled=False),
            dict(memory_auto_save_enabled=False),
            dict(companion_auto_capture=True),
        ):
            with self.subTest(flags=flags):
                temp = tempfile.TemporaryDirectory()
                self.addCleanup(temp.cleanup)
                conf = replace(self.settings, data_dir=Path(temp.name), **flags)
                ai = Assistant(conf)
                ai.local = Mock()
                ai.local.chat.return_value = "Oke."
                ai.memory.remember_fact("user", "likes", "Hollow Knight")
                ai.reply("Sekarang aku lagi main Arknights.")
                ai.reply("Belum tamat, mau coba game lain dulu.")
                self.assertEqual(ai._structured_store.list_entries("shared", "satou"), [])

    def test_inline_veto_wins_over_reason_and_completion(self):
        self.start()
        answer, backend = self.ai.reply(
            "Belum tamat, cuma lagi bosen dan mau coba game lain dulu, "
            "tapi yang ini nggak perlu diingat ya.")
        self.assertEqual(backend, "companion-dialogue")
        self.assertIn("tidak kusimpan", answer)
        self.assertEqual(self.records(), [])
        self.assertEqual(self.journal(), [])
        self.assertIsNone(self.ai._game_conversation.pending)

    def test_veto_skips_character_memory_and_interaction_log(self):
        self.ai._persistent_context.configure("satou", True)
        self.ai.settings = replace(self.ai.settings, conversation_log=True)
        self.start()
        saved_before = self.ai._persistent_context.summary("satou")["turns"]
        with closing(sqlite3.connect(self.root / "satou.db")) as db:
            count_before = db.execute("SELECT COUNT(*) FROM interactions").fetchone()[0]
        self.ai.reply(
            "Belum tamat, mau coba game lain dulu, tapi jangan simpan ini.")
        self.assertEqual(self.records(), [])
        self.assertEqual(
            self.ai._persistent_context.summary("satou")["turns"],
            saved_before)
        with closing(sqlite3.connect(self.root / "satou.db")) as db:
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM interactions").fetchone()[0],
                count_before)

    def test_veto_in_ordinary_turn_skips_all_memory_writes(self):
        self.ai.settings = replace(self.ai.settings,
                                   conversation_log=True,
                                   companion_auto_capture=True)
        self.ai._persistent_context.configure("satou", True)
        reply, backend = self.ai.reply(
            "Aku suka bermain Arknights, tapi jangan disimpan.")
        # Plain privacy statements no longer pass through Qwen, since
        # it once fabricated a claim that memory had already been saved.
        self.assertEqual(backend, "companion-privacy")
        self.assertIn("tidak akan kusimpan", reply)
        self.ai.local.chat.assert_not_called()
        self.assertEqual(self.ai.history, [])
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])
        self.assertEqual(self.ai.list_memory_suggestions(), [])
        self.assertEqual(self.ai.memory.list_facts("user"), [])
        self.assertEqual(self.ai._persistent_context.summary("satou")["turns"], 0)
        with closing(sqlite3.connect(self.root / "satou.db")) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM interactions").fetchone()[0], 0)

    def test_voice_veto_skips_persistent_dialogue_and_logs(self):
        self.ai._persistent_context.configure("satou", True)
        self.ai.settings = replace(self.ai.settings, conversation_log=True)
        self.start()
        before_turns = self.ai._persistent_context.summary("satou")["turns"]
        with closing(sqlite3.connect(self.root / "satou.db")) as db:
            before_logs = db.execute("SELECT COUNT(*) FROM interactions").fetchone()[0]
        chunks = list(self.ai.reply_stream(
            "Belum tamat, cuma lagi bosen, tapi nggak perlu diingat ya."))
        self.assertIn("tidak kusimpan", "".join(chunks))
        self.assertEqual(self.records(), [])
        self.assertEqual(self.ai._persistent_context.summary("satou")["turns"], before_turns)
        with closing(sqlite3.connect(self.root / "satou.db")) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM interactions").fetchone()[0],
                             before_logs)

    def test_cancel_stream_before_reply_completion_never_saves(self):
        self.start()
        gen = self.ai.reply_stream(
            "Belum tamat, cuma lagi bosen dan mau coba game lain dulu.")
        first = next(gen)
        self.assertIn("Arknights", first)
        self.assertEqual(self.records(), [])
        gen.close()
        self.assertEqual(self.records(), [])
        self.assertEqual(self.journal(), [])
        self.assertEqual(self.ai._game_conversation.pending.stage, "clarify")

    def test_completed_stream_saves_once_after_fully_consumed(self):
        self.start()
        chunks = list(self.ai.reply_stream(
            "Belum tamat, cuma lagi bosen dan mau coba game lain dulu."))
        self.assertNotIn("Boleh kusimpan", "".join(chunks))
        self.assertEqual(len(self.records()), 1)
        self.assertEqual(self.journal()[0][5], "automatic")

    def test_cancel_event_after_yield_never_saves(self):
        self.start()
        cancel = threading.Event()
        gen = self.ai.reply_stream("Belum tamat, cuma mau coba game lain dulu.",
                                   cancel=cancel)
        self.assertIn("Arknights", next(gen))
        cancel.set()
        self.assertEqual(list(gen), [])
        self.assertEqual(self.records(), [])

    def test_auto_conflict_preserves_old_memory_and_reports_non_success(self):
        self.start()
        self.ai._structured_store.add(
            "shared", "satou", "note", "Aktivitas: Arknights",
            "Sedang memainkan Arknights. Informasi lama.")
        reply, backend = self.ai.reply("Belum tamat, mau coba game lain dulu.")
        self.assertIn("belum tersimpan", reply)
        self.assertEqual(backend, "companion-dialogue")
        self.assertEqual(len(self.records()), 1)
        self.assertIn("Informasi lama", self.records()[0]["content"])
        self.assertEqual(self.journal(), [])

    def test_unrelated_turn_cancels_pending_and_never_autosaves(self):
        self.start()
        self.ai.reply("Berapa jam sekarang?")
        self.ai.reply("Belum tamat, cuma mau coba game lain dulu.")
        self.assertEqual(self.records(), [])

    def test_expired_pending_never_autosaves(self):
        from satou.memory.conversational_game import CLARIFICATION_TTL
        self.start()
        self.ai._game_conversation.pending.started -= CLARIFICATION_TTL + 1
        self.ai.reply("Belum tamat, cuma mau coba game lain dulu.")
        self.assertEqual(self.records(), [])

    def test_character_switch_discards_pending(self):
        self.start()
        prepared = self.ai.prepare_character_switch("capri")
        self.ai.activate_character(prepared)
        self.ai.reply("Belum tamat, cuma mau coba game lain dulu.")
        self.assertEqual(self.records(), [])

    def test_no_previous_game_no_automatic_activity_save(self):
        self.ai.reply("Sekarang aku lagi main Arknights.")
        self.ai.reply("Belum tamat, cuma lagi bosen.")
        self.assertEqual(self.records(), [])

    def test_refuse_cloud_routes_as_auto_memory_sources(self):
        self.start()
        self.ai.settings = replace(
            self.ai.settings, enable_cloud=True, gemini_free_only=True,
            gemini_free_project_confirmed=True,
            gemini_model="gemini-3.5-flash-lite", gemini_key="fake")
        self.ai.cloud = Mock()
        self.ai.cloud.chat.return_value = "Jawaban cloud."
        answer, backend = self.ai.reply(
            "!cloud Belum tamat, cuma lagi bosen dan mau coba game lain dulu.")
        self.assertEqual((answer, backend), ("Jawaban cloud.", "cloud"))
        self.assertEqual(self.records(), [])
        self.assertEqual(self.journal(), [])

    def test_cloud_route_clears_old_pending_clarification(self):
        self.start()
        self.ai.settings = replace(
            self.ai.settings, enable_cloud=True, gemini_free_only=True,
            gemini_free_project_confirmed=True,
            gemini_model="gemini-3.5-flash-lite", gemini_key="fake")
        self.ai.cloud = Mock()
        self.ai.cloud.chat.return_value = "Cloud response."
        self.ai.reply("!cloud Jelaskan Python.")
        self.assertIsNone(self.ai._game_conversation.pending)
        self.ai.reply("Belum tamat, mau coba game lain dulu.")
        self.assertEqual(self.records(), [])

    def test_negated_reason_does_not_become_false_factual_memory(self):
        self.start()
        reply, backend = self.ai.reply("Bukan karena bosan, cuma mau coba.")
        self.assertEqual(backend, "chat")
        self.assertEqual(self.records(), [])

    def test_user_says_does_not_want_to_try_cannot_save(self):
        self.start()
        self.ai.reply("Nggak mau coba Arknights lagi.")
        self.assertEqual(self.records(), [])

    def test_sensitive_or_external_text_in_clarification_does_not_save(self):
        for suffix in ("kontak aku user@example.com", "akun 123456789",
                       "password rahasia", "https://example.com"):
            with self.subTest(suffix=suffix):
                temp = tempfile.TemporaryDirectory()
                self.addCleanup(temp.cleanup)
                conf = replace(self.settings, data_dir=Path(temp.name))
                ai = Assistant(conf)
                ai.local = Mock()
                ai.local.chat.return_value = "Oke."
                ai.memory.remember_fact("user", "likes", "Hollow Knight")
                ai.reply("Aku lagi main Arknights.")
                ai.reply("Belum tamat, coba game lain dulu, " + suffix)
                self.assertEqual(ai._structured_store.list_entries("shared", "satou"), [])

    def test_old_d2c3a_activity_table_migrates_with_explicit_provenance(self):
        self.start()
        with closing(sqlite3.connect(self.root / "satou.db")) as db, db:
            db.execute("""CREATE TABLE confirmed_game_activity (
                id INTEGER PRIMARY KEY, source_character TEXT NOT NULL,
                game TEXT NOT NULL, activity TEXT NOT NULL,
                previous_game TEXT NOT NULL, previous_relation TEXT NOT NULL,
                previous_status TEXT NOT NULL, observed_at TEXT NOT NULL,
                confirmed_at TEXT NOT NULL)""")
            db.execute(
                "INSERT INTO confirmed_game_activity("
                "source_character,game,activity,previous_game,previous_relation,"
                "previous_status,observed_at,confirmed_at) VALUES (?,?,?,?,?,?,?,?)",
                ("satou","Hollow Knight","memainkan","Arknights","main",
                 "tidak disebutkan","2026-11-21T10:00:00+00:00",
                 "2026-11-21T10:00:01+00:00"))
        self.ai.reply("Belum tamat, cuma lagi bosen mau coba game lain dulu.")
        with closing(sqlite3.connect(self.root / "satou.db")) as db:
            rows = db.execute(
                "SELECT game,save_policy FROM confirmed_game_activity ORDER BY id").fetchall()
        self.assertEqual(rows, [("Hollow Knight","explicit"),("Arknights","automatic")])


if __name__ == "__main__":
    unittest.main()
