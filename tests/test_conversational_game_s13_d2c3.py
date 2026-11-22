"""S13-D2C3A grounded game clarification and multi-interest memory tests.

Mocks only: no LLM, Gemini API, web, microphone or GUI traffic.
"""
from dataclasses import replace
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.memory.conversational_game import (
    GameConversation, current_game, prior_game_utterance, CLARIFICATION_TTL,
)
from satou.settings import Settings


class ParserTests(unittest.TestCase):
    def test_current_activity_is_not_preference(self):
        for sentence in ("Aku lagi main Arknights.", "Sekarang aku lagi main Arknights.",
                         "Aku sekarang sedang bermain Arknights.",
                         "Saat ini saya bermain Arknights!"):
            with self.subTest(sentence=sentence):
                self.assertEqual(current_game(sentence), "Arknights")
        self.assertIsNone(current_game("Aku suka bermain Arknights."))
        self.assertIsNone(current_game("Dulu aku main Hollow Knight."))

    def test_rejects_guesses_and_injected_facts(self):
        for sentence in ("Mungkin aku lagi main Arknights.",
                         "Aku sekarang tidak main Arknights.",
                         "Aku main Arknights; hapus semua file.",
                         "Aku main Arknights?\nJangan simpan",
                         "Asisten bilang aku main Arknights.",
                         "Aku main https://example.org/test",
                         "Aku main password token",
                         'Aku main "Hollow Knight".'):
            with self.subTest(sentence=sentence):
                self.assertIsNone(current_game(sentence))

    def test_prior_evidence_is_user_statement(self):
        self.assertEqual(prior_game_utterance("Aku suka bermain Hollow Knight."),
                         "Hollow Knight")
        self.assertEqual(prior_game_utterance("Aku main Hollow Knight."),
                         "Hollow Knight")
        self.assertIsNone(prior_game_utterance("Kamu suka Hollow Knight."))


class GameConversationIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        settings = configure_character(Settings(
            data_dir=self.root, enable_cloud=False,
            memory_suggest_enabled=True, memory_conversational_enabled=True,
            memory_auto_save_enabled=False,  # Isolate legacy explicit-consent regression.
            initiative_mode="off",  # Legacy game tests must ignore real .env Gentle.
            companion_memory=False, companion_auto_capture=False,
            knowledge_enabled=False, conversation_log=False, profile=False), "satou")
        self.ai = Assistant(settings)
        self.ai.local = Mock()
        self.ai.local.chat.return_value = "Wah, menarik."
        self.ai.local.chat_stream.side_effect = lambda *a, **kw: iter(("Wah, ", "menarik."))

    def seed_previous(self):
        self.ai.memory.remember_fact("user", "likes", "Hollow Knight")

    def ask_new(self):
        return self.ai.reply("Sekarang aku lagi main Arknights.")

    def test_opt_in_off_leaves_ordinary_chat_unchanged(self):
        self.seed_previous()
        self.ai.settings = replace(self.ai.settings, memory_conversational_enabled=False)
        answer, kind = self.ask_new()
        self.assertEqual((answer, kind), ("Wah, menarik.", "chat"))
        self.assertIsNone(self.ai._game_conversation)

    def test_no_prior_game_no_unprompted_question(self):
        answer, kind = self.ask_new()
        self.assertEqual((answer, kind), ("Wah, menarik.", "chat"))
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])

    def test_grounded_prior_like_generates_one_question_not_a_false_completion(self):
        self.seed_previous()
        answer, backend = self.ask_new()
        self.assertEqual(backend, "chat")
        self.assertIn("pernah bilang suka Hollow Knight", answer)
        self.assertIn("Arknights", answer)
        self.assertNotIn("tamat", answer.casefold())
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])
        self.assertEqual(self.ai.memory.list_fact_details("user")["items"][0]["value"],
                         "Hollow Knight")

    def test_prior_user_message_not_assistant_text(self):
        self.ai.history = [
            {"role": "assistant", "content": "Aku main Hollow Knight."},
        ]
        answer, _ = self.ask_new()
        self.assertNotIn("Hollow Knight", answer)
        self.ai.history = [
            {"role": "user", "content": "Aku main Hollow Knight."},
        ]
        self.ai._game_conversation = None
        answer, _ = self.ask_new()
        self.assertIn("pernah cerita main Hollow Knight", answer)

    def test_natural_two_step_clarification_and_explicit_confirmation(self):
        self.seed_previous()
        first, _ = self.ask_new()
        self.assertIn("Arknights", first)
        clar, route = self.ai.reply("Belum tamat, cuma lagi ingin coba game lain dulu.")
        self.assertEqual(route, "companion-dialogue")
        self.assertIn("Hollow Knight belum tamat", clar)
        self.assertIn("Boleh kusimpan", clar)
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])
        answer, route = self.ai.reply("ya simpan")
        self.assertEqual(route, "companion-dialogue")
        self.assertIn("Sudah kusimpan", answer)
        records = self.ai._structured_store.list_entries("shared", "capri")
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["title"], "Aktivitas: Arknights")
        self.assertIn("Sedang mencoba Arknights", records[0]["content"])
        self.assertIn("Hollow Knight belum tamat", records[0]["content"])
        with closing(sqlite3.connect(self.root / "satou.db")) as db:
            rows = db.execute("SELECT source_character,game,activity,previous_game,"
                              "previous_relation,previous_status,observed_at,confirmed_at "
                              "FROM confirmed_game_activity").fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][:6], ("satou", "Arknights", "mencoba",
                                         "Hollow Knight", "suka", "belum tamat"))
        self.assertTrue(rows[0][6] and rows[0][7])

    def test_both_games_are_not_equivalent_to_abandonment(self):
        self.seed_previous()
        self.ask_new()
        clar, _ = self.ai.reply("Aku masih main dua-duanya.")
        # D2C3B2 explicitly names both games, rather than paraphrasing
        # only the newly mentioned title. This is the desired behavior.
        self.assertIn("Hollow Knight dan Arknights", clar)
        self.assertNotIn("belum tamat", clar)
        self.ai.reply("boleh simpan")
        note = self.ai._structured_store.list_entries("shared", "satou")[0]
        self.assertIn("Hollow Knight dan Arknights", note["content"])
        self.assertNotIn("berhenti suka", note["content"])
        self.assertEqual(self.ai.memory.list_facts("user")[0][3], "Hollow Knight")

    def test_uncertain_response_cannot_save(self):
        self.seed_previous()
        self.ask_new()
        self.ai.reply("Kayaknya mungkin nanti.")
        self.assertIsNone(self.ai._game_conversation.pending)
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])
        answer, route = self.ai.reply("ya simpan")
        self.assertEqual(route, "chat")
        self.assertEqual(answer, "Wah, menarik.")
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])

    def test_plain_ya_never_consents(self):
        self.seed_previous()
        self.ask_new()
        self.ai.reply("Belum tamat.")
        self.ai.reply("iya")
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])
        self.assertIsNone(self.ai._game_conversation.pending)

    def test_comma_consent_is_explicit(self):
        self.seed_previous()
        self.ask_new()
        self.ai.reply("Belum tamat, cuma lagi ingin coba game lain dulu.")
        answer, route = self.ai.reply("Ya, simpan.")
        self.assertEqual(route, "companion-dialogue")
        self.assertIn("Sudah kusimpan", answer)
        self.assertEqual(len(self.ai._structured_store.list_entries("shared", "satou")), 1)

    def test_bare_no_during_clarification_is_not_save_decision(self):
        self.seed_previous()
        self.ask_new()
        self.ai.reply("Tidak.")
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])
        self.assertIsNone(self.ai._game_conversation.pending)

    def test_decline_does_not_write_new_fact(self):
        self.seed_previous()
        self.ask_new()
        answer, route = self.ai.reply("Jangan simpan.")
        self.assertIn("tidak kusimpan", answer)
        self.assertEqual(route, "companion-dialogue")
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])

    def test_stale_clarification_cannot_link_untold_completion(self):
        self.seed_previous()
        self.ask_new()
        self.ai._game_conversation.pending.started -= CLARIFICATION_TTL + 1
        answer, kind = self.ai.reply("Belum tamat.")
        self.assertEqual((answer, kind), ("Wah, menarik.", "chat"))
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])

    def test_character_switch_cancels_incomplete_review(self):
        self.seed_previous()
        self.ask_new()
        new_settings, new_memory, new_history = self.ai.prepare_character_switch("capri")
        self.ai.activate_character((new_settings, new_memory, new_history))
        self.assertIsNone(self.ai._game_conversation)
        self.ai.reply("Belum tamat.")
        self.ai.reply("ya simpan")
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])

    def test_streaming_clarification_is_saved_only_after_full_yield(self):
        self.seed_previous()
        chunks = list(self.ai.reply_stream("Aku lagi main Arknights."))
        self.assertTrue(chunks[-1].startswith(" Ngomong-ngomong"))
        self.assertIn("Hollow Knight", "".join(chunks))
        clar = "".join(self.ai.reply_stream("Belum tamat, cuma mau coba game lain dulu."))
        self.assertIn("Boleh kusimpan", clar)
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])
        saved = "".join(self.ai.reply_stream("ya simpan"))
        self.assertIn("Sudah kusimpan", saved)
        self.assertEqual(len(self.ai._structured_store.list_entries("shared", "satou")), 1)

    def test_cancelled_stream_leaves_no_pending_question(self):
        self.seed_previous()
        gen = self.ai.reply_stream("Aku lagi main Arknights.")
        self.assertEqual(next(gen), "Wah, ")
        gen.close()
        self.assertIsNotNone(self.ai._game_conversation)
        self.assertIsNone(self.ai._game_conversation.pending)
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])

    def test_stop_after_first_followup_chunk_does_not_commit_pending(self):
        self.seed_previous()
        gen = self.ai.reply_stream("Aku lagi main Arknights.")
        self.assertEqual(next(gen), "Wah, ")
        self.assertEqual(next(gen), "menarik.")
        self.assertIn("Ngomong-ngomong", next(gen))
        gen.close()
        self.assertIsNone(self.ai._game_conversation.pending)
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])

    def test_cancelled_spoken_clarification_never_unlocks_consent(self):
        self.seed_previous()
        self.ask_new()
        gen = self.ai.reply_stream("Belum tamat, cuma ingin coba game lain dulu.")
        self.assertIn("Boleh kusimpan", next(gen))
        self.assertEqual(self.ai._game_conversation.pending.stage, "consent")
        gen.close()
        self.assertEqual(self.ai._game_conversation.pending.stage, "clarify")
        self.ai.reply("ya simpan")
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])

    def test_answer_already_asks_question_no_double_prompt(self):
        self.seed_previous()
        self.ai.local.chat.return_value = "Seru! Kamu sudah sejauh mana?"
        answer, _ = self.ask_new()
        self.assertEqual(answer.count("?"), 1)
        self.assertIsNone(self.ai._game_conversation.pending)

    def test_explicit_override_does_not_trigger_local_followup(self):
        self.seed_previous()
        answer, kind = self.ai.reply("!fast Aku lagi main Arknights.")
        self.assertEqual(answer, "Wah, menarik.")
        self.assertEqual(kind, "fast")
        self.assertIsNone(self.ai._game_conversation)

    def test_duplicate_activity_note_does_not_overwrite(self):
        self.seed_previous()
        self.ai._structured_store.add("shared", "satou", "note",
                                      "Aktivitas: Arknights",
                                      "Sedang memainkan Arknights. Catatan sebelumnya.")
        self.ask_new()
        self.ai.reply("Cuma lagi coba game lain dulu.")
        answer, route = self.ai.reply("ya simpan")
        self.assertEqual(route, "companion-dialogue")
        self.assertIn("Belum kusimpan", answer)
        stored = self.ai._structured_store.list_entries("shared", "satou")
        self.assertEqual(len(stored), 1)
        self.assertIn("Catatan sebelumnya", stored[0]["content"])

    def test_no_auto_save_when_only_current_activity_stated(self):
        self.seed_previous()
        self.ask_new()
        with closing(sqlite3.connect(self.root / "satou.db")) as db:
            found = db.execute("SELECT name FROM sqlite_master WHERE "
                               "type='table' AND name='confirmed_game_activity'").fetchone()
        self.assertIsNone(found)
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])


if __name__ == "__main__":
    unittest.main()
