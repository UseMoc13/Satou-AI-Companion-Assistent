"""S13-D2C3B2: referential game-title and contextual 'both games' tests.

Exercise the actual live dialogue with SQLite in TemporaryDirectory and
mock local model output only; no cloud, screenshots or device dependencies.
"""
from contextlib import closing
from dataclasses import replace
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.memory.conversational_game import current_game, prior_game_utterance
from satou.memory.game_titles import normalize_game_title
from satou.memory.suggestions import extract_suggestion
from satou.settings import Settings


class ReferentialGameTitleTests(unittest.TestCase):
    def test_temporal_suffix_is_not_part_of_game_name(self):
        for raw in ("Hollow Knight Sekarang", "Hollow Knight. Sekarang",
                    "hollow knight sekarang", "Hollow Knight saat ini"):
            with self.subTest(raw=raw):
                self.assertEqual(normalize_game_title(raw), "Hollow Knight")
        self.assertEqual(current_game("saya main hollow knight sekarang"),
                         "Hollow Knight")
        self.assertEqual(prior_game_utterance("aku main Hollow Knight sekarang"),
                         "Hollow Knight")

    def test_generic_reference_is_not_a_title(self):
        for raw in ("kedua gamenya", "kedua game tersebut", "kedua game",
                    "dua game", "dua game tersebut", "kedua permainan",
                    "dua-duanya", "keduanya", "game ini", "game tersebut",
                    "bermain game", "main game"):
            with self.subTest(raw=raw):
                self.assertIsNone(normalize_game_title(raw))
        self.assertIsNone(current_game("saya bermain kedua gamenya"))
        self.assertIsNone(prior_game_utterance("saya bermain kedua gamenya"))
        self.assertIsNone(prior_game_utterance("aku main dua-duanya"))

    def test_game_titles_still_preserve_real_game_names(self):
        for raw, expected in (
            ("hollow knight", "Hollow Knight"),
            ("game Hollow Knight", "Hollow Knight"),
            ("Arknights", "Arknights"),
            ("Game of Thrones", "Game of Thrones"),
            ("Celeste", "Celeste")
        ):
            with self.subTest(raw=raw):
                self.assertEqual(normalize_game_title(raw), expected)

    def test_never_propose_reference_as_game_preference(self):
        self.assertIsNone(extract_suggestion("aku suka bermain kedua gamenya"))
        self.assertIsNone(extract_suggestion("aku suka bermain dua-duanya"))


class BothGamesConversationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        conf = configure_character(Settings(
            data_dir=self.root, enable_cloud=False,
            memory_suggest_enabled=True, memory_conversational_enabled=True,
            memory_auto_save_enabled=True, companion_auto_capture=False,
            initiative_mode="off",  # Legacy clarification is intentionally OFF in Gentle.
            companion_memory=False, conversation_log=False,
            knowledge_enabled=False, profile=False), "satou")
        self.ai = Assistant(conf)
        self.ai.local = Mock()
        self.ai.local.chat.return_value = "Wah, seru! Kamu sudah sejauh mana?"
        self.ai.local.chat_stream.side_effect = lambda *a, **kw: iter(
            ("Wah, seru! ", "Kamu sudah sejauh mana?"))

    def start(self, voice=False):
        # Realistic old user history can contain a trailing time adverb.
        self.ai.history = [
            {"role": "user", "content": "Aku main Hollow Knight sekarang."},
        ]
        if voice:
            question = "".join(self.ai.reply_stream("Sekarang aku lagi main Arknights"))
        else:
            question, route = self.ai.reply("Sekarang aku lagi main Arknights")
            self.assertEqual(route, "companion-dialogue")
        self.assertIn("Hollow Knight", question)
        self.assertNotIn("Hollow Knight Sekarang", question)
        self.assertEqual(question.count("?"), 1)
        self.assertIsNotNone(self.ai._game_conversation.pending)
        return question

    def notes(self):
        return self.ai._structured_store.list_entries("shared", "satou")

    def test_explicit_both_games_saves_two_titles_automatically(self):
        self.start()
        response, backend = self.ai.reply("saya bermain kedua gamenya")
        self.assertEqual(backend, "companion-dialogue")
        self.assertIn("Hollow Knight", response)
        self.assertIn("Arknights", response)
        self.assertNotIn("Boleh kusimpan", response)
        notes = self.notes()
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]["title"], "Aktivitas: Arknights")
        self.assertEqual(notes[0]["content"],
                         "Sedang memainkan Hollow Knight dan Arknights.")
        with closing(sqlite3.connect(self.root / "satou.db")) as db:
            row = db.execute(
                "SELECT game,previous_game,activity,save_policy "
                "FROM confirmed_game_activity").fetchone()
        self.assertEqual(row, ("Arknights", "Hollow Knight",
                               "memainkan", "automatic"))
        self.assertIsNone(self.ai._game_conversation.pending)

    def test_conversational_variations_are_grounded_to_same_pair(self):
        for utterance in ("ya, aku bermain kedua game tersebut",
                          "aku masih main dua-duanya",
                          "saya main keduanya"):
            with self.subTest(utterance=utterance):
                self.ai._game_conversation = None
                # Each iteration uses clean separate DB to avoid collision.
                temp = tempfile.TemporaryDirectory()
                self.addCleanup(temp.cleanup)
                self.ai = Assistant(replace(self.ai.settings, data_dir=Path(temp.name)))
                self.ai.local = Mock()
                self.ai.local.chat.return_value = "Pertanyaan dari Qwen?"
                self.ai.local.chat_stream.side_effect = lambda *a, **kw: iter(("Qwen?",))
                self.start()
                answer, backend = self.ai.reply(utterance)
                self.assertEqual(backend, "companion-dialogue")
                self.assertIn("Hollow Knight dan Arknights", answer)
                self.assertEqual(len(self.notes()), 1)

    def test_plain_reference_without_pending_is_not_saved(self):
        self.ai.history = [{"role": "user",
                            "content": "Aku main Hollow Knight sekarang."}]
        answer, route = self.ai.reply("saya bermain kedua gamenya")
        self.assertEqual(route, "chat")
        self.assertEqual(answer, "Wah, seru! Kamu sudah sejauh mana?")
        self.assertEqual(self.notes(), [])

    def test_next_game_prompt_does_not_treat_anaphora_as_old_title(self):
        self.ai.history = [{"role": "user",
                            "content": "saya bermain kedua gamenya"}]
        # No concrete game title exists in any previously grounded source.
        answer, route = self.ai.reply("Sekarang aku lagi main Hollow Knight")
        self.assertEqual(route, "chat")
        self.assertNotIn("Kedua Gamenya", answer)
        self.assertEqual(self.notes(), [])

    def test_followup_after_unrelated_talk_never_links_old_two_games(self):
        self.start()
        self.ai.reply("halo")
        self.ai.reply("apa itu python")
        answer, backend = self.ai.reply("saya bermain kedua gamenya")
        self.assertEqual(backend, "chat")
        self.assertEqual(self.notes(), [])
        self.assertIsNone(self.ai._game_conversation.pending)

    def test_asking_what_both_games_means_keeps_grounded_pair(self):
        self.start()
        answer, backend = self.ai.reply("kedua gamenya apa yang kamu maksud ya?")
        self.assertEqual(backend, "companion-dialogue")
        self.assertIn("Hollow Knight dan Arknights", answer)
        self.assertEqual(self.notes(), [])
        self.assertEqual(self.ai._game_conversation.pending.stage, "clarify")
        confirmed, backend = self.ai.reply("ya, aku bermain kedua game tersebut")
        self.assertEqual(backend, "companion-dialogue")
        self.assertNotIn("Boleh kusimpan", confirmed)
        self.assertEqual(len(self.notes()), 1)
        self.assertEqual(self.notes()[0]["content"],
                         "Sedang memainkan Hollow Knight dan Arknights.")

    def test_user_explicit_veto_overrides_both_games(self):
        self.start()
        reply, backend = self.ai.reply(
            "saya bermain kedua gamenya tapi tidak perlu diingat")
        self.assertEqual(backend, "companion-dialogue")
        self.assertIn("tidak kusimpan", reply)
        self.assertEqual(self.notes(), [])
        self.assertIsNone(self.ai._game_conversation.pending)

    def test_manual_conversational_still_requests_explicit_consent(self):
        self.ai.settings = replace(self.ai.settings, memory_auto_save_enabled=False)
        # Manual mode asks question only after Qwen's answer has no question.
        self.ai.local.chat.return_value = "Wah, menarik."
        self.ai.history = [
            {"role": "user", "content": "Aku main Hollow Knight sekarang."},
        ]
        question, backend = self.ai.reply("Sekarang aku lagi main Arknights")
        self.assertIn("Hollow Knight", question)
        clarification, route = self.ai.reply("saya bermain kedua gamenya")
        self.assertEqual(route, "companion-dialogue")
        self.assertIn("Boleh kusimpan", clarification)
        self.assertEqual(self.notes(), [])
        response, route = self.ai.reply("ya simpan")
        self.assertIn("Sudah kusimpan", response)
        self.assertEqual(len(self.notes()), 1)

    def test_cancelled_clarification_stream_does_not_write(self):
        self.start(voice=True)
        stream = self.ai.reply_stream("saya bermain kedua gamenya")
        self.assertIn("Hollow Knight", next(stream))
        stream.close()
        self.assertEqual(self.notes(), [])
        self.assertIsNotNone(self.ai._game_conversation.pending)
        self.assertEqual(self.ai._game_conversation.pending.stage, "clarify")

    def test_consumed_clarification_stream_writes_both_games(self):
        self.start(voice=True)
        answer = "".join(self.ai.reply_stream("saya bermain kedua gamenya"))
        self.assertIn("Hollow Knight", answer)
        self.assertEqual(len(self.notes()), 1)
        self.ai.local.chat_stream.assert_not_called()


if __name__ == "__main__":
    unittest.main()
