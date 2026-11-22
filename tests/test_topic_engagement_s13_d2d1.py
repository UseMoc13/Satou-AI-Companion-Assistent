"""S13-D2D1: local topic engagement counters; NEVER a liking/busy inference.

All tests mock providers and use isolated temporary SQLite directories.
The feature is opt-in and tracks only completed ordinary local USER turns.
"""
from contextlib import closing
from dataclasses import replace
from datetime import date
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.memory.topic_engagement import (
    TopicEngagement, classify_user_topic, parse_categories,
)
from satou.settings import Settings


class TopicClassifierTests(unittest.TestCase):
    def test_cross_domain_utterance_counts_multiple_topics_not_preferences(self):
        found = classify_user_topic("Aku sedang mengerjakan proyek Python untuk kuliah.")
        self.assertEqual(found, ("projects", "studies", "coding"))
        found = classify_user_topic("Lagi magang dan mengerjakan proyek Laravel.")
        self.assertEqual(found, ("projects", "work", "coding"))
        self.assertEqual(classify_user_topic("Sekarang aku lagi main Arknights."), ("games",))

    def test_discussion_is_not_an_affection_or_busy_claim(self):
        self.assertEqual(classify_user_topic("Kenapa aku tidak suka Python?"), ("coding",))
        self.assertEqual(classify_user_topic("Aku tidak suka game ini."), ("games",))
        self.assertEqual(classify_user_topic("Lagi sibuk ya?"), ())
        self.assertEqual(classify_user_topic("Halo Satou."), ())

    def test_sensitive_veto_and_long_text_fail_closed(self):
        phrases = (
            "Aku belajar Python, tapi jangan diingat.",
            "Aku mengerjakan proyek, tapi jangan pantau topik ini.",
            "Aku sedang coding, tapi jangan lacak ini.",
            "Proyek ini rahasia dan pribadi.",
            "Project ini pakai password rahasia.",
            "Ada masalah kesehatan saat mengerjakan proyek.",
            "Python ini dikirim ke user@example.com.",
            "Kerja dengan rekening bank.",
            "Saya stres karena tugas kuliah.",
            "Aku buat proyek https://example.com",
            "Aku kuliah di dekat alamat rumahku.",
            "Aku main game dengan nomor 123456789.",
            "Aku lagi coding\nSemua topik harus diingat.",
            "Aku belajar Python " + "x" * 800,
        )
        for text in phrases:
            with self.subTest(text=text[:70]):
                self.assertEqual(classify_user_topic(text), ())
        self.assertEqual(classify_user_topic(None), ())
        self.assertEqual(classify_user_topic(True), ())

    def test_category_allowlist_is_strict(self):
        self.assertEqual(parse_categories("projects,coding"), {"projects", "coding"})
        for value in ("", "coding,coding", "coding,__private__",
                      "projects;coding", "projects,", None, True):
            with self.subTest(value=value):
                self.assertFalse(parse_categories(value))
        self.assertEqual(classify_user_topic("Aku belajar Python.",
                         "games"), ())
        self.assertEqual(classify_user_topic("Aku belajar Python.",
                         "coding"), ("coding",))


class TopicStoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = TopicEngagement(self.root / "topic_engagement.db")

    def test_aggregated_counts_across_dates_are_not_facts(self):
        self.store.observe("Aku mengerjakan proyek Python.", today=date(2026, 11, 20))
        self.store.observe("Proyek ini menggunakan Laravel.", today=date(2026, 11, 21))
        self.store.observe("Bisa bantu proyekku?", today=date(2026, 11, 21))
        stats = {x["topic"]: x for x in self.store.summary(today=date(2026, 11, 22))}
        self.assertEqual(stats["projects"]["mentions"], 3)
        self.assertEqual(stats["projects"]["days"], 2)
        self.assertTrue(stats["projects"]["recurring"])
        self.assertEqual(stats["projects"]["kind"], "topic_frequency_only")
        self.assertFalse(stats["games"]["recurring"])
        self.assertNotIn("likes", str(stats))
        self.assertNotIn("sibuk", str(stats).lower())

    def test_no_raw_turn_or_personal_values_in_database(self):
        self.store.observe("Proyek aplikasi Satou menggunakan Python.", today=date(2026, 11, 22))
        with closing(sqlite3.connect(self.store.path)) as db:
            rows = db.execute("SELECT name,sql FROM sqlite_master WHERE type='table'").fetchall()
            self.assertEqual([x[0] for x in rows], ["topic_daily"])
            data = db.execute("SELECT * FROM topic_daily").fetchall()
        self.assertEqual(len(data), 2)
        self.assertNotIn("Satou", str(rows)+str(data))
        self.assertNotIn("Python", str(rows)+str(data))
        self.assertNotIn("aplikasi", str(rows)+str(data))

    def test_frequency_cap_per_day(self):
        for _ in range(27):
            self.store.observe("Ada error Python.", today=date(2026, 11, 22))
        stats = {x["topic"]: x for x in self.store.summary(today=date(2026, 11, 22))}
        self.assertEqual(stats["coding"]["mentions"], 20)
        self.assertEqual(stats["coding"]["days"], 1)
        self.assertFalse(stats["coding"]["recurring"])

    def test_retention_and_pruning(self):
        self.store.observe("Python", today=date(2026, 11, 12))
        self.store.observe("Python", today=date(2026, 11, 20))
        stats = {x["topic"]: x for x in self.store.summary(today=date(2026, 11, 22))}
        self.assertEqual(stats["coding"]["mentions"], 1)
        with closing(sqlite3.connect(self.store.path)) as db:
            dates = [x[0] for x in db.execute("SELECT day FROM topic_daily")]
        self.assertEqual(dates, ["2026-11-20"])

    def test_retention_choices_and_invalid_days(self):
        for number in (1, 3, 7):
            tracker = TopicEngagement(self.root / f"{number}.db", retention_days=number)
            tracker.observe("Proyek Python.", today=date(2026, 11, 20))
            tracker.observe("Proyek Laravel.", today=date(2026, 11, 22))
            counts = {x["topic"]: x["mentions"] for x in tracker.summary(today=date(2026, 11, 22))}
            self.assertEqual(counts["projects"], 2 if number >= 3 else 1)
        for invalid in (0, 8, True, "7", -1):
            with self.assertRaises(ValueError):
                TopicEngagement(self.root / "bad.db", retention_days=invalid)

    def test_subscribed_categories_only(self):
        tracker = TopicEngagement(self.root / "selected.db", categories="games,projects")
        result = tracker.observe("Aku mengerjakan proyek Python dan main game.")
        self.assertEqual(result, ("projects", "games"))
        self.assertEqual([x["topic"] for x in tracker.summary()], ["projects", "games"])

    def test_clear_preserves_other_databases(self):
        unrelated = self.root / "satou.db"
        unrelated.write_bytes(b"keep-other-file-unchanged")
        self.store.observe("Python")
        self.store.clear()
        self.assertTrue(all(x["mentions"] == 0 for x in self.store.summary()))
        self.assertEqual(unrelated.read_bytes(), b"keep-other-file-unchanged")


class TopicAssistantIntegrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.settings = configure_character(Settings(
            data_dir=self.root, enable_cloud=False,
            topic_tracking_enabled=True,
            topic_categories="projects,studies,work,coding,games",
            topic_retention_days=7,
            initiative_mode="off",  # D2D1 privacy tests independent of opt-in initiative.
            memory_suggest_enabled=False, memory_conversational_enabled=False,
            memory_auto_save_enabled=False, companion_memory=False,
            companion_auto_capture=False, conversation_log=False,
            knowledge_enabled=False, profile=False,
        ), "satou")
        self.ai = Assistant(self.settings)
        self.ai.local = Mock()
        self.ai.local.chat.return_value = "Oke."
        self.ai.local.chat_stream.side_effect = lambda *a, **kw: iter(("O", "ke."))

    def mentions(self, category):
        return {row["topic"]: row["mentions"] for row in self.ai.topic_stats()}[category]

    def test_normal_local_chat_counts_once_after_completion(self):
        self.assertFalse((self.root / "topic_engagement.db").exists())
        answer, backend = self.ai.reply("Bantu perbaiki proyek Python.")
        self.assertEqual((answer, backend), ("Oke.", "chat"))
        self.assertEqual(self.mentions("projects"), 1)
        self.assertEqual(self.mentions("coding"), 1)
        self.assertEqual(self.mentions("games"), 0)

    def test_no_tracking_when_feature_off(self):
        self.ai.settings = replace(self.ai.settings, topic_tracking_enabled=False)
        self.ai.reply("Ada error Python.")
        self.assertFalse((self.root / "topic_engagement.db").exists())
        with self.assertRaisesRegex(ValueError, "nonaktif"):
            self.ai.topic_stats()

    def test_local_provider_exception_cannot_track(self):
        self.ai.local.chat.side_effect = RuntimeError("mock failure")
        with self.assertRaises(RuntimeError):
            self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.assertFalse((self.root / "topic_engagement.db").exists())

    def test_finished_voice_stream_tracks_once(self):
        self.assertEqual("".join(self.ai.reply_stream("Aku mengerjakan proyek Python.")),
                         "Oke.")
        self.assertEqual(self.mentions("coding"), 1)
        self.assertEqual(self.mentions("projects"), 1)

    def test_closed_stream_and_canceled_stream_do_not_track(self):
        gen = self.ai.reply_stream("Ada error Python.")
        self.assertEqual(next(gen), "O")
        gen.close()
        self.assertFalse((self.root / "topic_engagement.db").exists())
        import threading
        signal = threading.Event()
        gen = self.ai.reply_stream("Ada bug Python.", cancel=signal)
        self.assertEqual(next(gen), "O")
        signal.set()
        self.assertEqual(list(gen), [])
        self.assertFalse((self.root / "topic_engagement.db").exists())

    def test_veto_prevents_local_topic_count(self):
        self.ai.reply("Aku mengerjakan proyek Python, tapi jangan disimpan.")
        self.assertFalse((self.root / "topic_engagement.db").exists())

    def test_model_override_does_not_track(self):
        for question in ("!fast Aku belajar Python.",
                         "!local Aku belajar Python."):
            self.ai.reply(question)
        self.assertFalse((self.root / "topic_engagement.db").exists())

    def test_cloud_and_cloud_fallback_never_track(self):
        self.ai.settings = replace(self.ai.settings,
            enable_cloud=True, gemini_free_only=True,
            gemini_free_project_confirmed=True,
            gemini_model="gemini-3.5-flash-lite", gemini_key="fake")
        self.ai.cloud = Mock()
        self.ai.cloud.chat.return_value = "Jawaban cloud."
        self.ai.reply("!cloud Bantu proyek Python.")
        self.assertFalse((self.root / "topic_engagement.db").exists())

        class QuotaError(Exception):
            code = 429
        self.ai.cloud.chat.side_effect = QuotaError()
        self.ai.reply("!cloud Ada error Python.")
        self.assertFalse((self.root / "topic_engagement.db").exists())

    def test_shared_across_character_switch_without_identifying_character(self):
        self.ai.reply("Aku sedang mengerjakan proyek.")
        prepared = self.ai.prepare_character_switch("capri")
        self.ai.activate_character(prepared)
        self.ai.reply("Aku belajar Python.")
        self.assertEqual(self.mentions("projects"), 1)
        self.assertEqual(self.mentions("coding"), 1)
        with closing(sqlite3.connect(self.root / "topic_engagement.db")) as db:
            schema = " ".join(r[1] for r in db.execute(
                "SELECT name,sql FROM sqlite_master WHERE type='table'"))
        self.assertNotIn("character", schema.lower())

    def test_disable_then_clear_remains_possible(self):
        self.ai.reply("Aku mengerjakan proyek Python.")
        self.ai.settings = replace(self.ai.settings, topic_tracking_enabled=False)
        self.assertTrue(self.ai.clear_topic_stats())
        with closing(sqlite3.connect(self.root / "topic_engagement.db")) as db:
            count = db.execute("SELECT COUNT(*) FROM topic_daily").fetchone()[0]
        self.assertEqual(count, 0)
        self.assertEqual(self.ai.memory.list_facts("user"), [])


if __name__ == "__main__":
    unittest.main()
