"""D2D2A regression: opt-in, local, expiring perceptions, never facts."""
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
from satou.memory.perception_signals import PerceptionSignals, detect_perception_signals
from satou.memory.perception_ledger import PerceptionLedger
from satou.settings import Settings


class PerceptionSignalTests(unittest.TestCase):
    def test_project_vs_unproven_busy(self):
        s = detect_perception_signals("Aku sedang mengerjakan proyek Python untuk kuliah.")
        self.assertEqual(s.observations, ("project_in_progress", "academic_project"))
        self.assertNotIn("busy_recently", s.observations)

    def test_busy_project_is_explicitly_linked(self):
        s = detect_perception_signals("Aku lagi sibuk mengerjakan proyek Laravel.")
        self.assertEqual(s.observations,
            ("busy_recently", "project_in_progress", "busy_with_project"))

    def test_busy_without_project_is_not_a_project(self):
        self.assertEqual(detect_perception_signals("Aku lagi sibuk.").observations,
                         ("busy_recently",))

    def test_coursework_not_assumed_to_be_project(self):
        self.assertEqual(detect_perception_signals(
            "Aku sedang mengerjakan tugas kuliah.").observations,
            ("coursework_in_progress",))

    def test_question_topic_frequency_negation_cannot_create_hypothesis(self):
        for utterance in ("Apa itu proyek Python?", "Aku suka game Arknights.",
                          "Aku membahas proyek dan kuliah.",
                          "Aku tidak sedang mengerjakan proyek.",
                          "Aku mungkin sibuk mengerjakan proyek."):
            with self.subTest(utterance=utterance):
                self.assertEqual(detect_perception_signals(utterance), PerceptionSignals())

    def test_sensitive_hypothetical_and_user_veto_rejected(self):
        for utterance in ("Aku sibuk proyek tapi jangan diingat.",
                          "Aku lagi sibuk, rahasia ya.",
                          "Aku sibuk karena kesehatan.",
                          "Kalau aku sibuk proyek?",
                          'Aku bilang "aku sibuk mengerjakan proyek".',
                          "Aku sibuk coding user@example.com."):
            with self.subTest(utterance=utterance):
                self.assertEqual(detect_perception_signals(utterance), PerceptionSignals())

    def test_project_coursework_relation_cannot_bridge_sentences(self):
        signal = detect_perception_signals(
            "Aku sedang mengerjakan proyek Python. Untuk kuliah aku belajar SQL.")
        self.assertIn("project_in_progress", signal.observations)
        self.assertNotIn("academic_project", signal.observations)

    def test_direct_corrections(self):
        self.assertEqual(detect_perception_signals(
            "Aku tidak sibuk lagi.").corrections,
            ("busy_recently", "busy_with_project"))
        self.assertEqual(detect_perception_signals(
            "Aku sudah selesai proyek.").corrections,
            ("project_in_progress", "busy_with_project", "academic_project"))
        self.assertEqual(detect_perception_signals(
            "Aku sudah selesai proyekku.").corrections,
            ("project_in_progress", "busy_with_project", "academic_project"))
        self.assertEqual(detect_perception_signals(
            "Kalau sekarang sudah santai?"), PerceptionSignals())


class PerceptionLedgerTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.store=PerceptionLedger(self.root/"perception_ledger.db")

    def test_schema_stores_only_codes_no_quotes_or_personal_names(self):
        self.store.observe(detect_perception_signals(
            "Aku sedang mengerjakan proyek Python untuk kuliah."),
            today=date(2026,11,22))
        with closing(sqlite3.connect(self.store.path)) as db:
            schema=db.execute("SELECT sql FROM sqlite_master WHERE type='table'").fetchall()
            rows=db.execute("SELECT * FROM perception_hypotheses").fetchall()
        self.assertEqual(len(rows),2)
        self.assertNotIn("Python",str(rows))
        self.assertNotIn("character",str(schema).lower())
        self.assertNotIn("user_text",str(schema).lower())

    def test_record_is_hypothesis_with_heuristic_low_confidence(self):
        self.store.observe(PerceptionSignals(("busy_recently",)),
                           today=date(2026,11,22))
        item=self.store.list_hypotheses(today=date(2026,11,22))[0]
        self.assertEqual(item["confidence"],"rendah")
        self.assertEqual(item["status"],"tentative")
        self.assertFalse(item["confirmed_fact"])
        self.assertEqual(item["evidence_type"],"explicit_user_statement")

    def test_repeated_across_days_is_not_confirmed(self):
        signal=PerceptionSignals(("project_in_progress",))
        self.store.observe(signal,today=date(2026,11,20))
        self.store.observe(signal,today=date(2026,11,21))
        item=self.store.list_hypotheses(today=date(2026,11,21))[0]
        self.assertEqual((item["mentions"],item["active_days"]),(2,2))
        self.assertEqual(item["confidence"],"sedang")
        self.assertFalse(item["confirmed_fact"])

    def test_retention_and_prune(self):
        self.store.observe(PerceptionSignals(("busy_recently",)),today=date(2026,11,20))
        self.assertEqual(len(self.store.list_hypotheses(today=date(2026,11,22))),1)
        self.assertEqual(self.store.list_hypotheses(today=date(2026,11,23)),[])

    def test_only_bounded_retention(self):
        for value in (1,3,7):
            PerceptionLedger(self.root/f"valid{value}.db",retention_days=value)
        for value in (0,8,-1,True,"3",365):
            with self.subTest(value=value), self.assertRaises(ValueError):
                PerceptionLedger(self.root/"invalid.db",retention_days=value)

    def test_dismiss_tombstone_blocks_recapture_until_expiry(self):
        signal=PerceptionSignals(("busy_recently",))
        self.store.observe(signal,today=date(2026,11,20))
        self.assertTrue(self.store.dismiss("busy_recently",today=date(2026,11,20)))
        self.store.observe(signal,today=date(2026,11,21))
        self.assertEqual(self.store.list_hypotheses(today=date(2026,11,21)),[])
        self.store.observe(signal,today=date(2026,11,23))
        self.assertEqual(self.store.list_hypotheses(
            today=date(2026,11,23))[0]["mentions"],1)

    def test_correction_only_dismisses_matching_kinds(self):
        self.store.observe(PerceptionSignals(
            ("busy_recently","busy_with_project","project_in_progress")),
            today=date(2026,11,20))
        self.store.observe(PerceptionSignals(
            corrections=("busy_recently","busy_with_project")),
            today=date(2026,11,21))
        self.assertEqual([x["id"] for x in self.store.list_hypotheses(
            today=date(2026,11,21))],["project_in_progress"])

    def test_clear_preserves_other_memory_files(self):
        other=self.root/"satou.db"
        other.write_bytes(b"other-data")
        self.store.observe(PerceptionSignals(("project_in_progress",)))
        self.store.clear()
        self.assertEqual(self.store.list_hypotheses(),[])
        self.assertEqual(other.read_bytes(),b"other-data")

    def test_reject_malformed_external_signals(self):
        for signal in ("fake",PerceptionSignals(("secret_health",)),
                       PerceptionSignals(("busy_recently","busy_recently"))):
            with self.subTest(signal=signal), self.assertRaises(ValueError):
                self.store.observe(signal)


class AssistantPerceptionTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        conf=configure_character(Settings(
            data_dir=self.root,enable_cloud=False,topic_tracking_enabled=True,
            perception_enabled=True,perception_retention_days=3,
            topic_categories="projects,studies,work,coding,games",
            memory_suggest_enabled=False,memory_conversational_enabled=False,
            memory_auto_save_enabled=False,companion_auto_capture=False,
            companion_memory=False,conversation_log=False,
            knowledge_enabled=False,profile=False),"satou")
        self.ai=Assistant(conf)
        self.ai.local=Mock()
        self.ai.local.chat.return_value="Oke."
        self.ai.local.chat_stream.side_effect=lambda *a,**kw:iter(("O","ke."))

    def test_completed_local_turn_creates_only_separate_hypotheses(self):
        self.assertEqual(self.ai.reply(
            "Aku sedang mengerjakan proyek Python untuk kuliah."),("Oke.","chat"))
        self.assertEqual({x["id"] for x in self.ai.perception_stats()},
                         {"project_in_progress","academic_project"})
        self.assertEqual(self.ai._structured_store.list_entries("shared","satou"),[])
        self.assertEqual(self.ai.memory.list_facts("user"),[])

    def test_default_off_without_explicit_perception_optin(self):
        self.ai.settings=replace(self.ai.settings,perception_enabled=False)
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.assertFalse((self.root/"perception_ledger.db").exists())

    def test_tracking_disabled_blocks_perception_creation(self):
        self.ai.settings=replace(self.ai.settings,topic_tracking_enabled=False)
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.assertFalse((self.root/"perception_ledger.db").exists())

    def test_veto_blocks_counter_and_perception(self):
        self.ai.reply("Aku mengerjakan proyek Python, jangan diingat.")
        self.assertFalse((self.root/"perception_ledger.db").exists())
        self.assertFalse((self.root/"topic_engagement.db").exists())

    def test_explicit_override_does_not_trigger_capture(self):
        self.ai.reply("!local Aku sedang mengerjakan proyek Python.")
        self.assertFalse((self.root/"perception_ledger.db").exists())

    def test_questions_do_not_create_perceptions(self):
        self.ai.reply("Apa itu proyek Python?")
        self.assertEqual(self.ai.perception_stats(),[])

    def test_completed_voice_stream_only_counts_once(self):
        self.assertEqual("".join(self.ai.reply_stream(
            "Aku sedang mengerjakan proyek Python.")),"Oke.")
        data=self.ai.perception_stats()
        self.assertEqual((len(data),data[0]["mentions"]),(1,1))

    def test_canceled_voice_stream_writes_nothing(self):
        stream=self.ai.reply_stream("Aku sedang mengerjakan proyek Python.")
        self.assertEqual(next(stream),"O")
        stream.close()
        self.assertFalse((self.root/"perception_ledger.db").exists())

    def test_provider_failure_writes_nothing(self):
        self.ai.local.chat.side_effect=RuntimeError("mock error")
        with self.assertRaises(RuntimeError):
            self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.assertFalse((self.root/"perception_ledger.db").exists())

    def test_perceptions_do_not_appear_in_llm_prompt(self):
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.ai.reply("Apa itu SQL?")
        for call in self.ai.local.chat.call_args_list:
            messages=call.args[1]
            self.assertNotIn("project_in_progress",str(messages))
            self.assertNotIn("Mungkin sedang mengerjakan proyek",str(messages))

    def test_retraction_dismisses_busy_only(self):
        self.ai.reply("Aku lagi sibuk mengerjakan proyek.")
        self.ai.reply("Aku tidak sibuk lagi.")
        keys={x["id"] for x in self.ai.perception_stats()}
        self.assertNotIn("busy_recently",keys)
        self.assertNotIn("busy_with_project",keys)
        self.assertIn("project_in_progress",keys)

    def test_disable_still_allows_preview_dismiss_and_clear(self):
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.ai.settings=replace(self.ai.settings,perception_enabled=False,
                                 topic_tracking_enabled=False)
        self.assertEqual(len(self.ai.perception_stats()),1)
        self.assertTrue(self.ai.dismiss_perception("project_in_progress"))
        self.assertEqual(self.ai.perception_stats(),[])
        self.assertTrue(self.ai.clear_perceptions())

    def test_character_switch_shares_aggregate_without_identity(self):
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.ai.activate_character(self.ai.prepare_character_switch("capri"))
        self.ai.reply("Aku lagi sibuk.")
        self.assertEqual({x["id"] for x in self.ai.perception_stats()},
                         {"project_in_progress","busy_recently"})
        with closing(sqlite3.connect(self.root/"perception_ledger.db")) as db:
            schema=db.execute("SELECT sql FROM sqlite_master "
                              "WHERE name='perception_hypotheses'").fetchone()[0]
        self.assertNotIn("character",schema.lower())


if __name__=="__main__":
    unittest.main()
