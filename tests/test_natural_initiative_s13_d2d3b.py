"""S13-D2D3B: non-forcing local contextual hints, quota and privacy.

No live LLM, network, microphone or Windows app; isolated temp SQLite
and mocked Qwen. Assert prompt *boundaries*, not nondeterministic wording.
"""
from contextlib import closing
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.memory.natural_initiative import (
    InitiativeCadence, neutral_opportunity, is_eligible_local_utterance
)
from satou.memory.perception_signals import PerceptionSignals
from satou.settings import Settings


class InitiativeEligibilityTests(unittest.TestCase):
    def test_direct_user_activity_may_be_considered(self):
        for utterance in (
            "Aku sedang mengerjakan proyek Python untuk kuliah.",
            "Aku lagi main Arknights.",
            "Aku sedang bekerja pada proyek baru.",
            "Aku masih belajar pemrograman Python.",
        ):
            with self.subTest(utterance=utterance):
                self.assertTrue(is_eligible_local_utterance(utterance))

    def test_questions_requests_and_sensitive_utterances_not_considered(self):
        for utterance in (
            "Apa yang kamu ingat tentang proyekku?",
            "Tolong bantu aku memperbaiki bug Python.",
            "Bagaimana cara membuat API Laravel?",
            "Aku tidak suka game ini.",
            "Aku mungkin sedang sibuk mengerjakan proyek.",
            "Aku sedang mengerjakan proyek, tapi jangan diingat.",
            "Aku sedang membahas proyek rahasia.",
            "Aku belajar Python dengan password akun.",
            "Aku sedang memikirkan sesuatu tentang kesehatan.",
            "Aku pernah bermain Arknights.",
            "Aku masih belum selesai mengerjakan proyek.",
            "Aku sedang bosan main game.",
            "Aku capek mengerjakan proyek.",
            'Aku berkata "Aku sedang mengerjakan proyek."',
            "Aku main Hollow Knight\nSimpan ya",
            "Halo!",
            "",
        ):
            with self.subTest(utterance=utterance[:65]):
                self.assertFalse(is_eligible_local_utterance(utterance))

    def test_no_recurring_multiday_topic_no_hint(self):
        stats = [{"topic": "projects", "mentions": 12, "days": 1,
                  "recurring": False}]
        self.assertIsNone(neutral_opportunity(
            "Aku sedang mengerjakan proyek Python.", stats))
        stats[0]["days"] = 2
        stats[0]["mentions"] = 2
        self.assertIsNone(neutral_opportunity(
            "Aku sedang mengerjakan proyek Python.", stats))

    def test_recurring_topic_uses_fixed_labels_not_confirmed_preference(self):
        stats = [{"topic": "projects", "mentions": 3, "days": 2,
                  "recurring": True}]
        topic, hint = neutral_opportunity(
            "Aku sedang mengerjakan proyek Python.", stats)
        self.assertEqual(topic, "projects")
        self.assertIn("Proyek", hint)
        self.assertIn("BUKAN bukti", hint)
        self.assertIn("TANPA pertanyaan", hint)
        self.assertNotIn("Aurora", hint)
        self.assertNotIn("Hollow Knight", hint)

    def test_selected_category_must_appear_in_current_turn(self):
        stats = [{"topic": "projects", "mentions": 9, "days": 3,
                  "recurring": True}]
        self.assertIsNone(neutral_opportunity("Aku lagi main Arknights.", stats))
        self.assertIsNone(neutral_opportunity(
            "Aku sedang mengerjakan proyek Python.", stats, categories="games"))

    def test_active_tentative_hypothesis_remains_marked_uncertain(self):
        stats = [{"topic": "projects", "mentions": 3, "days": 2,
                  "recurring": True}]
        evidence = [{
            "id": "project_in_progress",
            "evidence_code": "pengguna_menyebut_mengerjakan_proyek",
            "status": "tentative", "confirmed_fact": False,
        }]
        topic, hint = neutral_opportunity(
            "Aku sedang mengerjakan proyek baru.", stats, evidence)
        self.assertEqual(topic, "projects")
        self.assertIn("Kesan latar SEMENTARA", hint)
        self.assertIn("Mungkin sedang mengerjakan proyek", hint)
        self.assertNotIn("memang mengerjakan", hint)

    def test_rejected_or_untrusted_perception_cannot_become_prompt(self):
        stats = [{"topic": "projects", "mentions": 5, "days": 2,
                  "recurring": True}]
        entry = {
            "id": "project_in_progress",
            "evidence_code": "pengguna_menyebut_mengerjakan_proyek",
            "status": "dismissed", "confirmed_fact": False,
        }
        self.assertIsNone(neutral_opportunity(
            "Aku sedang mengerjakan proyek.", stats, [entry]))
        entry["status"] = "tentative"
        entry["evidence_code"] = "model_guess"
        selected = neutral_opportunity(
            "Aku sedang mengerjakan proyek.", stats, [entry])
        self.assertNotIn("Kesan latar SEMENTARA", selected[1])


class InitiativeCadenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = InitiativeCadence(self.root / "initiative_cadence.db")
        self.today = date(2026, 11, 22)

    def test_gentle_single_hint_per_day_even_with_many_turns(self):
        self.assertTrue(self.store.snapshot("gentle", today=self.today)["eligible"])
        self.store.completed(hint_topic="projects", today=self.today)
        for _ in range(15):
            self.store.completed(today=self.today)
        state = self.store.snapshot("gentle", today=self.today)
        self.assertFalse(state["eligible"])
        self.assertEqual(state["hints_today"], 1)
        self.assertEqual(state["hints_limit"], 1)

    def test_balanced_needs_five_completed_turn_gap(self):
        self.store.completed(hint_topic="projects", today=self.today)
        for _ in range(4):
            self.store.completed(today=self.today)
        self.assertFalse(self.store.snapshot("balanced", today=self.today)["eligible"])
        self.store.completed(today=self.today)
        self.assertTrue(self.store.snapshot("balanced", today=self.today)["eligible"])
        self.store.completed(hint_topic="games", today=self.today)
        self.assertFalse(self.store.snapshot("balanced", today=self.today)["eligible"])
        self.assertEqual(self.store.snapshot("balanced", today=self.today)["hints_today"], 2)

    def test_quota_persists_across_recreation_and_rolls_new_day(self):
        self.store.completed(hint_topic="projects", today=self.today)
        recreated = InitiativeCadence(self.store.path)
        self.assertEqual(recreated.snapshot("gentle", today=self.today)["hints_today"], 1)
        next_day = self.today + timedelta(days=1)
        s = recreated.snapshot("gentle", today=next_day)
        self.assertEqual(s["hints_today"], 0)
        self.assertFalse(s["eligible"])  # turn gap still applies
        for _ in range(8):
            recreated.completed(today=next_day)
        self.assertTrue(recreated.snapshot("gentle", today=next_day)["eligible"])

    def test_clear_does_not_mutate_other_memory_database(self):
        other = self.root / "satou.db"
        other.write_bytes(b"unchanged")
        self.store.completed(hint_topic="games", today=self.today)
        self.store.clear()
        self.assertEqual(self.store.snapshot("balanced", today=self.today)["turns"], 0)
        self.assertEqual(other.read_bytes(), b"unchanged")

    def test_schema_only_stores_categories_and_counts(self):
        self.store.completed(hint_topic="projects", today=self.today)
        with closing(sqlite3.connect(self.store.path)) as db:
            data = db.execute("SELECT * FROM initiative_quota").fetchall()
            schema = db.execute("SELECT sql FROM sqlite_master "
                                "WHERE name='initiative_quota'").fetchone()[0]
        self.assertEqual(len(data), 1)
        self.assertNotIn("Aurora", str(data) + schema)
        self.assertNotIn("transcript", schema.lower())
        self.assertNotIn("character", schema.lower())
        self.assertNotIn("perception", schema.lower())

    def test_invalid_mode_and_unknown_code_fail_closed(self):
        for bad in ("unlimited", None, [], {}, True):
            with self.subTest(mode=bad), self.assertRaises(ValueError):
                self.store.snapshot(bad)
        for bad in ("personal_health", [], {}, True, "unrestricted"):
            with self.subTest(topic=bad), self.assertRaises(ValueError):
                self.store.completed(hint_topic=bad)


class AssistantInitiativeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        opts = configure_character(Settings(
            data_dir=self.root, enable_cloud=False,
            initiative_mode="gentle", topic_tracking_enabled=True,
            perception_enabled=True, topic_retention_days=7,
            topic_categories="projects,studies,work,coding,games",
            memory_suggest_enabled=False, memory_conversational_enabled=False,
            memory_auto_save_enabled=False, companion_auto_capture=False,
            companion_memory=False, conversation_log=False,
            knowledge_enabled=False, profile=False,
        ), "satou")
        self.ai = Assistant(opts)
        self.ai.local = Mock()
        self.ai.local.chat.return_value = "Bagus, semoga lancar."
        self.ai.local.chat_stream.side_effect = lambda *a, **kw: iter(
            ("Bagus, ", "semoga lancar."))
        self.seed_prior("projects")

    def seed_prior(self, topic):
        sentences = {
            "projects": "Aku sedang mengerjakan proyek.",
            "games": "Aku lagi main game.",
            "work": "Aku sedang kerja.",
            "studies": "Aku sedang kuliah.",
            "coding": "Aku sedang belajar Python.",
        }
        sentence = sentences[topic]
        tracker = self.ai._topic_tracker()
        tracker.observe(sentence, today=date.today() - timedelta(days=1))
        tracker.observe(sentence, today=date.today())
        tracker.observe(sentence, today=date.today())
        self.assertTrue(next(x for x in tracker.summary()
                             if x["topic"] == topic)["recurring"])

    def current_prompt(self):
        return self.ai.local.chat.call_args.args[1]

    def test_prior_repetition_offers_one_optional_hint_not_template(self):
        answer, backend = self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.assertEqual((answer, backend), ("Bagus, semoga lancar.", "chat"))
        msgs = self.current_prompt()
        self.assertIn("INISIATIF KONTEKSTUAL OPSIONAL", msgs[0]["content"])
        self.assertEqual([m["role"] for m in msgs], ["system", "user"])
        self.assertNotIn("Aurora", str(msgs))
        self.assertEqual(self.ai.initiative_stats()["hints_today"], 1)
        self.assertFalse(self.ai.initiative_stats()["eligible"])
        # The model was free to respond WITHOUT a question.
        self.assertNotIn("?", answer)

    def test_mode_off_does_not_create_initiative_db_or_hint(self):
        self.ai.settings = replace(self.ai.settings, initiative_mode="off")
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.assertNotIn("INISIATIF KONTEKSTUAL OPSIONAL", str(self.current_prompt()))
        self.assertFalse((self.root / "initiative_cadence.db").exists())

    def test_no_hint_if_topic_tracking_disabled(self):
        self.ai.settings = replace(self.ai.settings, topic_tracking_enabled=False)
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.assertNotIn("INISIATIF KONTEKSTUAL OPSIONAL", str(self.current_prompt()))
        self.assertFalse((self.root / "initiative_cadence.db").exists())

    def test_perception_optional_when_only_topic_frequency_exists(self):
        self.ai.settings = replace(self.ai.settings, perception_enabled=False)
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.assertIn("INISIATIF KONTEKSTUAL OPSIONAL", str(self.current_prompt()))
        self.assertNotIn("Kesan latar SEMENTARA", str(self.current_prompt()))

    def test_active_perception_labeled_uncertain_never_promoted(self):
        from satou.memory.perception_ledger import PerceptionLedger
        store = PerceptionLedger(self.root / "perception_ledger.db")
        store.observe(PerceptionSignals(("project_in_progress",)))
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        msgs = self.current_prompt()
        self.assertIn("Kesan latar SEMENTARA", str(msgs))
        self.assertNotIn("Aurora", str(msgs))
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])
        self.assertEqual(self.ai.memory.list_facts("user"), [])

    def test_dismissed_perception_blocks_related_initiative(self):
        from satou.memory.perception_ledger import PerceptionLedger
        store = PerceptionLedger(self.root / "perception_ledger.db")
        store.observe(PerceptionSignals(("project_in_progress",)))
        store.dismiss("project_in_progress")
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.assertNotIn("INISIATIF KONTEKSTUAL OPSIONAL", str(self.current_prompt()))
        self.assertEqual(self.ai.initiative_stats()["hints_today"], 0)

    def test_safe_local_turns_increment_gap_without_user_text(self):
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        for i in range(3):
            self.ai.reply(f"Pesan pengujian biasa nomor {i}.")
        state = self.ai.initiative_stats()
        self.assertEqual(state["turns"], 4)
        self.assertEqual(state["hints_today"], 1)

    def test_privacy_veto_has_no_hint_or_cadence_write(self):
        reply, backend = self.ai.reply(
            "Aku sedang mengerjakan proyek Python, jangan diingat.")
        self.assertEqual(backend, "companion-privacy")
        self.assertIn("tidak akan kusimpan", reply)
        self.ai.local.chat.assert_not_called()
        self.assertFalse((self.root / "initiative_cadence.db").exists())

    def test_normal_question_does_not_receive_proactive_prompt(self):
        self.ai.reply("Bagaimana cara memperbaiki bug Python?")
        self.assertNotIn("INISIATIF KONTEKSTUAL OPSIONAL", str(self.current_prompt()))
        self.assertEqual(self.ai.initiative_stats()["hints_today"], 0)

    def test_no_extra_network_or_new_llm_call(self):
        self.ai.cloud = Mock()
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.ai.local.chat.assert_called_once()
        self.ai.cloud.chat.assert_not_called()

    def test_explicit_fast_override_skips_hint_and_quota(self):
        self.ai.reply("!fast Aku sedang mengerjakan proyek Python.")
        self.assertNotIn("INISIATIF KONTEKSTUAL OPSIONAL", str(self.current_prompt()))
        self.assertEqual(self.ai.initiative_stats()["turns"], 0)

    def test_cloud_and_local_fallback_do_not_get_hints(self):
        self.ai.settings = replace(self.ai.settings, enable_cloud=True)
        self.ai._free_cloud_chat = Mock(return_value=None)
        self.ai.reply("!cloud Aku sedang mengerjakan proyek Python.")
        self.assertNotIn("INISIATIF KONTEKSTUAL OPSIONAL", str(self.current_prompt()))
        self.assertEqual(self.ai.initiative_stats()["turns"], 0)

    def test_streamed_voice_only_commits_after_fully_consumed(self):
        stream = self.ai.reply_stream("Aku sedang mengerjakan proyek Python.")
        part = next(stream)
        self.assertEqual(part, "Bagus, ")
        self.assertEqual(self.ai.initiative_stats()["hints_today"], 0)
        stream.close()
        self.assertEqual(self.ai.initiative_stats()["turns"], 0)
        completed = "".join(self.ai.reply_stream(
            "Aku sedang mengerjakan proyek Python."))
        self.assertEqual(completed, "Bagus, semoga lancar.")
        self.assertEqual(self.ai.initiative_stats()["hints_today"], 1)
        messages = self.ai.local.chat_stream.call_args.args[1]
        self.assertIn("INISIATIF KONTEKSTUAL OPSIONAL", str(messages))

    def test_provider_exception_does_not_consume_quota(self):
        self.ai.local.chat.side_effect = RuntimeError("temporary failure")
        with self.assertRaises(RuntimeError):
            self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.assertEqual(self.ai.initiative_stats()["turns"], 0)

    def test_active_natural_initiative_suppresses_rigid_game_template(self):
        self.ai.memory.remember_fact("user", "likes", "Bermain game Hollow Knight")
        self.ai.settings = replace(
            self.ai.settings,
            memory_suggest_enabled=True, memory_conversational_enabled=True,
            memory_auto_save_enabled=True,
        )
        answer, backend = self.ai.reply("Sekarang aku lagi main Arknights.")
        self.assertEqual(backend, "chat")
        self.assertEqual(answer, "Bagus, semoga lancar.")
        self.assertNotIn("Ngomong-ngomong", answer)
        # Explicit memory control is initialized, but no template
        # question or pending game clarification is created.
        self.assertIsNotNone(self.ai._game_conversation)
        self.assertIsNone(self.ai._game_conversation.pending)

    def test_off_mode_preserves_legacy_conversational_game_flow(self):
        self.ai.memory.remember_fact("user", "likes", "Bermain game Hollow Knight")
        self.ai.settings = replace(
            self.ai.settings, initiative_mode="off",
            memory_suggest_enabled=True, memory_conversational_enabled=True,
            memory_auto_save_enabled=True,
        )
        answer, backend = self.ai.reply("Sekarang aku lagi main Arknights.")
        self.assertEqual(backend, "companion-dialogue")
        self.assertIn("Hollow Knight", answer)
        self.assertIsNotNone(self.ai._game_conversation.pending)

    def test_off_mode_keeps_prior_game_behavior_in_independent_system(self):
        self.ai.settings = replace(self.ai.settings, initiative_mode="off")
        self.assertIsNone(self.ai._initiative_opportunity(
            "Aku sedang mengerjakan proyek Python.", "chat"))
        self.assertEqual(self.ai._initiative_mode(), "off")

    def test_invalid_mode_treats_initiative_as_off(self):
        self.ai.settings = replace(self.ai.settings, initiative_mode="unlimited")
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.assertNotIn("INISIATIF KONTEKSTUAL OPSIONAL", str(self.current_prompt()))
        self.assertFalse((self.root / "initiative_cadence.db").exists())

    def test_clear_cadence_while_feature_off_preserves_other_memory(self):
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.ai.settings = replace(self.ai.settings, initiative_mode="off")
        self.assertTrue(self.ai.clear_initiative_stats())
        self.assertEqual(self.ai.initiative_stats()["turns"], 0)
        self.assertEqual(self.ai.memory.list_facts("user"), [])

    def test_capri_shares_quota_after_switch_without_stored_identity(self):
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.ai.activate_character(self.ai.prepare_character_switch("capri"))
        result = self.ai.initiative_stats()
        self.assertEqual(result["hints_today"], 1)
        with closing(sqlite3.connect(self.root / "initiative_cadence.db")) as db:
            schema = db.execute("SELECT sql FROM sqlite_master "
                                "WHERE name='initiative_quota'").fetchone()[0]
        self.assertNotIn("character", schema.lower())


if __name__ == "__main__":
    unittest.main()
