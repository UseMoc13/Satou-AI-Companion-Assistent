"""D2C3B1: live Auto-Memory question ownership and game-label grounding.

Reproduces a Windows user test with changed Arknights legacy fact and
'saya suka bermain game hollow knight' while Qwen asks its own question.
All LLM calls are mocked; SQLite stays isolated in TemporaryDirectory.
"""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.memory.conversational_game import current_game, prior_game_utterance
from satou.memory.game_titles import normalize_game_title
from satou.memory.suggestions import extract_suggestion, _approved_title
from satou.settings import Settings


class GameTitleTests(unittest.TestCase):
    def test_actual_three_user_utterances_are_understood(self):
        self.assertEqual(current_game("sekarang saya lagi bermain hollow knight"),
                         "Hollow Knight")
        self.assertEqual(prior_game_utterance("saya suka bermain game hollow knight"),
                         "Hollow Knight")
        self.assertEqual(current_game("Sekarang aku lagi main Arknights"),
                         "Arknights")
        self.assertEqual(prior_game_utterance("Sekarang saya lagi bermain Hollow Knight"),
                         "Hollow Knight")

    def test_filler_game_is_not_a_new_game_title(self):
        self.assertEqual(normalize_game_title("game hollow knight"), "Hollow Knight")
        self.assertEqual(normalize_game_title("game Arknights"), "Arknights")
        self.assertEqual(normalize_game_title("Game of Thrones"), "Game of Thrones")
        self.assertIsNone(normalize_game_title("game"))
        self.assertIsNone(normalize_game_title("bermain game"))
        self.assertIsNone(normalize_game_title("main game"))

    def test_new_and_pending_legacy_suggestions_have_clean_titles(self):
        proposal = extract_suggestion("saya suka bermain game hollow knight")
        self.assertEqual(proposal.category, "preference")
        self.assertEqual(proposal.content, "Suka bermain Hollow Knight.")
        # Previously queued candidate is not silently rewritten in SQLite.
        self.assertEqual(_approved_title("Game", "Suka bermain game hollow knight."),
                         "Game: Hollow Knight")


class LiveQuestionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        conf = configure_character(Settings(
            data_dir=self.root, enable_cloud=False,
            memory_suggest_enabled=True, memory_conversational_enabled=True,
            memory_auto_save_enabled=True, companion_auto_capture=False,
            memory_safe_auto_approve_enabled=False,
            initiative_mode="off",  # Isolate fixed game followup from user .env.
            companion_memory=False, conversation_log=False,
            knowledge_enabled=False, profile=False), "satou")
        self.ai = Assistant(conf)
        self.ai.local = Mock()
        self.ai.local.chat.return_value = (
            "Seru! Apakah sudah menemukan area rahasia terbaru?")
        self.ai.local.chat_stream.side_effect = lambda *args, **kw: iter(
            ("Seru! ", "Kamu sudah sejauh mana?"))

    def seed_legacy(self):
        self.ai.memory.remember_fact("user", "likes", "bermain game Arknights")
        self.ai.memory.remember_fact("user", "likes", "bermain game")

    def test_legacy_arknights_is_valid_grounding_not_generic_bermain_game(self):
        self.seed_legacy()
        answer, backend = self.ai.reply("sekarang saya lagi bermain hollow knight")
        self.assertEqual(backend, "companion-dialogue")
        self.assertEqual(answer.count("?"), 1)
        self.assertIn("Arknights", answer)
        self.assertIn("Hollow Knight", answer)
        self.assertIsNotNone(self.ai._game_conversation.pending)
        self.ai.local.chat.assert_not_called()

    def test_no_prior_game_does_not_make_up_a_change(self):
        answer, backend = self.ai.reply("Sekarang aku lagi main Arknights")
        self.assertEqual(backend, "chat")
        self.assertEqual(answer, "Seru! Apakah sudah menemukan area rahasia terbaru?")
        self.assertIsNone(self.ai._game_conversation.pending)
        self.ai.local.chat.assert_called_once()

    def test_actual_three_turn_user_sequence(self):
        self.seed_legacy()
        a, _ = self.ai.reply("sekarang saya lagi bermain hollow knight")
        self.assertIn("Arknights", a)
        # This is a new explicit preference, not the earlier clarification.
        self.ai.reply("saya suka bermain game hollow knight")
        self.assertIsNone(self.ai._game_conversation.pending)
        self.assertTrue(any("Hollow Knight" in row["content"]
                            for row in self.ai.list_memory_suggestions()))
        q, backend = self.ai.reply("Sekarang aku lagi main Arknights")
        self.assertEqual(backend, "companion-dialogue")
        self.assertIn("pernah bilang suka Hollow Knight", q)
        self.assertEqual(q.count("?"), 1)
        self.assertEqual(self.ai._game_conversation.pending.previous, "Hollow Knight")
        answer, backend = self.ai.reply(
            "Belum tamat sih, cuma lagi bosan dan mau coba game lain dulu.")
        self.assertEqual(backend, "companion-dialogue")
        self.assertNotIn("Boleh kusimpan", answer)
        rows = self.ai._structured_store.list_entries("shared", "capri")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["title"], "Aktivitas: Arknights")
        self.assertIn("Hollow Knight belum tamat", rows[0]["content"])
        self.assertIn("Alasan: bosan", rows[0]["content"])
        self.assertEqual(len(self.ai.memory.list_facts("user")), 2)

    def test_new_topic_may_follow_an_unanswered_question_but_not_spam(self):
        self.seed_legacy()
        self.ai.reply("sekarang saya lagi bermain hollow knight")
        self.ai.reply("saya suka bermain game hollow knight")
        q, _ = self.ai.reply("Sekarang aku lagi main Arknights")
        self.assertEqual(q.count("?"), 1)
        self.assertEqual(len(self.ai._game_conversation._recent_games), 2)
        # A third new title in the same 180-second window is ordinary
        # Qwen chat, not another automatic cross-game prompt.
        self.ai.reply("Aku suka bermain game Celeste")
        answer, route = self.ai.reply("Sekarang aku lagi main Celeste")
        self.assertEqual(route, "chat")
        self.assertEqual(answer.count("?"), 1)

    def test_repeat_same_game_is_throttled(self):
        self.seed_legacy()
        self.ai.reply("sekarang saya lagi bermain hollow knight")
        self.ai.reply("Aku suka bermain game Hollow Knight")
        answer, route = self.ai.reply("Sekarang aku lagi main Hollow Knight")
        self.assertEqual(route, "chat")
        self.assertEqual(answer.count("?"), 1)
        self.assertIsNone(self.ai._game_conversation.pending)

    def test_proactive_mode_is_optin_and_cannot_trigger_manual_review(self):
        self.seed_legacy()
        self.ai.settings = replace(self.ai.settings, memory_auto_save_enabled=False)
        answer, backend = self.ai.reply("Sekarang aku lagi main Hollow Knight")
        self.assertEqual((answer, backend),
                         ("Seru! Apakah sudah menemukan area rahasia terbaru?", "chat"))
        self.assertIsNone(self.ai._game_conversation.pending)

    def test_no_proactive_memory_if_prior_is_only_generic_bermain_game(self):
        self.ai.memory.remember_fact("user", "likes", "bermain game")
        answer, backend = self.ai.reply("Sekarang aku lagi main Arknights")
        self.assertEqual(backend, "chat")
        self.assertEqual(answer.count("?"), 1)
        self.assertNotIn("bermain game", answer)

    def test_cancelled_voice_question_does_not_start_a_memory_session(self):
        self.seed_legacy()
        gen = self.ai.reply_stream("Sekarang aku lagi main Hollow Knight")
        first = next(gen)
        self.assertIn("Arknights", first)
        self.assertEqual(first.count("?"), 1)
        self.assertIsNone(self.ai._game_conversation.pending)
        gen.close()
        self.assertIsNone(self.ai._game_conversation.pending)
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])
        self.ai.local.chat_stream.assert_not_called()

    def test_fully_consumed_voice_question_can_receive_clarification(self):
        self.seed_legacy()
        chunks = list(self.ai.reply_stream("Sekarang aku lagi main Hollow Knight"))
        self.assertIn("Arknights", "".join(chunks))
        self.assertEqual(self.ai._game_conversation.pending.game, "Hollow Knight")
        reply = "".join(self.ai.reply_stream(
            "Belum tamat, cuma mau coba game lain dulu."))
        self.assertNotIn("Boleh kusimpan", reply)
        rows = self.ai._structured_store.list_entries("shared", "satou")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["title"], "Aktivitas: Hollow Knight")
        self.ai.local.chat_stream.assert_not_called()

    def test_inline_opt_out_stops_preflight(self):
        self.seed_legacy()
        previous = self.ai.memory.list_facts("user")
        reply, backend = self.ai.reply(
            "Sekarang aku lagi main Hollow Knight, tapi jangan diingat.")
        # S13-D2D1 privacy hotfix intentionally handles this locally
        # instead of forwarding the explicit opt-out to Qwen.
        self.assertEqual(backend, "companion-privacy")
        self.assertIn("tidak akan kusimpan", reply)
        self.assertNotIn("Arknights", reply)
        self.assertIsNone(self.ai._game_conversation.pending)
        self.ai.local.chat.assert_not_called()
        self.assertEqual(self.ai.history, [])
        self.assertEqual(self.ai.memory.list_facts("user"), previous)
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])
        self.assertEqual(self.ai.list_memory_suggestions(), [])


if __name__ == "__main__":
    unittest.main()
