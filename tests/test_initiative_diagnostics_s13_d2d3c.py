"""S13-D2D3C: truthful initiative status and private, no-write dry run.

All data in temp dirs, no Qwen/STT/desktop/network use; no fake memory
records in the user's real database. The user remains in control of
topic/perception retention and opt-in.
"""
from contextlib import closing, redirect_stdout
import io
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
    diagnose_opportunity, recurring_ready_topics,
)
from satou.memory.perception_ledger import PerceptionLedger
from satou.memory.perception_signals import PerceptionSignals, EVIDENCE
from satou.settings import Settings


class PureReadinessTests(unittest.TestCase):
    def setUp(self):
        self.history = [
            {"topic": "projects", "mentions": 3, "days": 2, "recurring": True}
        ]
        self.statement = "Aku sedang mengerjakan proyek Python."

    def test_no_history_is_not_ready_despite_available_quota(self):
        self.assertEqual(diagnose_opportunity(self.statement, [])["reason"],
                         "insufficient_history")

    def test_same_topic_with_recurring_history_is_ready(self):
        result = diagnose_opportunity(self.statement, self.history)
        self.assertEqual(result, {"reason": "ready", "topic": "projects"})
        self.assertEqual(recurring_ready_topics(self.history), ("projects",))

    def test_other_topic_not_ready_even_if_another_is_recurring(self):
        result = diagnose_opportunity("Aku lagi main Arknights.", self.history)
        self.assertEqual(result["reason"], "topic_not_ready")

    def test_question_task_negation_privacy_and_corrections_not_ready(self):
        for utterance in (
            "Apa yang kamu ingat tentang proyekku?",
            "Tolong bantu aku memperbaiki bug Python.",
            "Aku tidak sibuk lagi.",
            "Aku capek mengerjakan proyek.",
            "Aku sedang mengerjakan proyek, jangan diingat.",
            "Aku sedang mengerjakan proyek untuk password akun.",
            "Aku sedang mengerjakan proyek rahasia.",
            "Aku sedang mengerjakan proyek,\nlanjutkan nanti.",
        ):
            with self.subTest(utterance=utterance):
                self.assertEqual(diagnose_opportunity(
                    utterance, self.history)["reason"], "excluded_input")

    def test_off_mode_precedes_every_other_gate(self):
        self.assertEqual(diagnose_opportunity(
            self.statement, self.history, mode="off")["reason"], "off")

    def test_quota_blocks_even_a_matching_recurring_topic(self):
        self.assertEqual(diagnose_opportunity(
            self.statement, self.history, quota_eligible=False)["reason"],
            "quota")

    def test_selected_categories_also_gate_preview(self):
        self.assertEqual(diagnose_opportunity(
            self.statement, self.history, categories="games")["reason"],
            "no_allowed_category")

    def test_rejected_project_has_a_specific_correction_reason(self):
        rejected = [{
            "id": "project_in_progress", "evidence_code": EVIDENCE["project_in_progress"],
            "status": "dismissed", "confirmed_fact": False,
        }]
        result = diagnose_opportunity(
            self.statement, self.history, rejected)
        self.assertEqual(result["reason"], "dismissed")
        self.assertEqual(recurring_ready_topics(
            self.history, rejected), ())

    def test_unrelated_rejection_does_not_mislabel_the_different_topic(self):
        rejected = [{
            "id": "project_in_progress", "evidence_code": EVIDENCE["project_in_progress"],
            "status": "dismissed", "confirmed_fact": False,
        }]
        self.assertEqual(diagnose_opportunity(
            "Aku lagi main Arknights.", self.history, rejected)["reason"],
            "topic_not_ready")

    def test_forged_perception_or_impossible_frequency_is_not_evidence(self):
        forged = [{
            "id": "project_in_progress", "evidence_code": "AI_GUESS",
            "status": "dismissed", "confirmed_fact": False,
        }]
        self.assertEqual(diagnose_opportunity(
            self.statement, self.history, forged)["reason"], "ready")
        fake_counts = [{"topic": "projects", "mentions": 2,
                        "days": 1, "recurring": True}]
        self.assertEqual(diagnose_opportunity(
            self.statement, fake_counts)["reason"], "insufficient_history")

    def test_unknown_mode_does_not_simulate_optin(self):
        self.assertEqual(diagnose_opportunity(
            self.statement, self.history, mode="unlimited")["reason"], "off")


class AssistantDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        cfg = configure_character(Settings(
            data_dir=self.root, enable_cloud=False,
            initiative_mode="gentle", topic_tracking_enabled=True,
            topic_categories="projects,studies,work,coding,games",
            topic_retention_days=7,
            perception_enabled=True, perception_retention_days=3,
            memory_suggest_enabled=False, memory_conversational_enabled=False,
            memory_auto_save_enabled=False, companion_auto_capture=False,
            companion_memory=False, conversation_log=False,
            knowledge_enabled=False, profile=False,
        ), "satou")
        self.ai = Assistant(cfg)
        self.ai.local = Mock()
        self.ai.local.chat.return_value = "Oke, semoga lancar."
        self.ai.local.chat_stream.side_effect = lambda *a, **kw: iter(
            ("Oke, ", "semoga lancar."))

    def seed_projects(self):
        today = date.today()
        tracker = self.ai._topic_tracker()
        tracker.observe("Aku sedang mengerjakan proyek.", today=today-timedelta(days=1))
        tracker.observe("Aku sedang mengerjakan proyek.", today=today)
        tracker.observe("Aku sedang mengerjakan proyek.", today=today)

    def test_empty_status_accurately_separates_quota_from_topic(self):
        status = self.ai.initiative_diagnostics()
        self.assertTrue(status["quota_ready"])
        self.assertFalse(status["ready"])
        self.assertEqual(status["topics"][0]["mentions"], 0)
        self.assertTrue(all(not x["ready"] for x in status["topics"]))
        self.assertFalse((self.root/"initiative_cadence.db").exists())
        self.assertFalse((self.root/"topic_engagement.db").exists())

    def test_preview_with_no_history_creates_no_databases_or_memory(self):
        text = "Aku sedang mengerjakan proyek Python."
        state = self.ai.initiative_diagnostics(text)
        self.assertEqual(state["preview"]["reason"], "insufficient_history")
        self.assertNotIn(text, str(state))
        self.assertFalse((self.root/"topic_engagement.db").exists())
        self.assertFalse((self.root/"initiative_cadence.db").exists())
        self.ai.local.chat.assert_not_called()
        self.assertEqual(self.ai.history, [])

    def test_gentle_cannot_initialize_topic_db_when_provider_fails(self):
        self.ai.local.chat.side_effect = RuntimeError("simulated provider outage")
        with self.assertRaises(RuntimeError):
            self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.assertFalse((self.root/"topic_engagement.db").exists())
        self.assertFalse((self.root/"initiative_cadence.db").exists())
        self.assertFalse((self.root/"perception_ledger.db").exists())

    def test_gentle_cannot_initialize_topic_db_on_canceled_stream(self):
        stream = self.ai.reply_stream("Aku sedang mengerjakan proyek Python.")
        self.assertEqual(next(stream), "Oke, ")
        stream.close()
        self.assertFalse((self.root/"topic_engagement.db").exists())
        self.assertFalse((self.root/"initiative_cadence.db").exists())
        self.assertFalse((self.root/"perception_ledger.db").exists())
        self.assertEqual(self.ai.history, [])

    def test_ready_status_requires_actual_prior_two_day_counts(self):
        self.seed_projects()
        state = self.ai.initiative_diagnostics()
        projects = next(x for x in state["topics"] if x["topic"] == "projects")
        self.assertTrue(projects["ready"])
        self.assertTrue(projects["recurring"])
        self.assertTrue(state["quota_ready"])
        self.assertTrue(state["ready"])
        self.assertEqual(state["hints_today"], 0)

    def test_preview_is_nonmutating_even_when_topic_recurs(self):
        self.seed_projects()
        text = "Aku sedang mengerjakan proyek Python."
        first = self.ai.initiative_diagnostics(text)
        second = self.ai.initiative_diagnostics(text)
        self.assertEqual(first["preview"], second["preview"])
        self.assertEqual(first["preview"], {"reason":"ready","topic":"projects"})
        self.assertEqual(first["hints_today"], 0)
        self.assertNotIn(text, str(first))
        self.assertFalse((self.root/"initiative_cadence.db").exists())
        self.ai.local.chat.assert_not_called()

    def test_preview_and_actual_prompt_policy_agree(self):
        self.seed_projects()
        text = "Aku sedang mengerjakan proyek Python."
        self.assertEqual(self.ai.initiative_diagnostics(text)["preview"]["reason"], "ready")
        answer, backend = self.ai.reply(text)
        self.assertEqual((answer, backend), ("Oke, semoga lancar.", "chat"))
        sent = self.ai.local.chat.call_args.args[1]
        self.assertIn("INISIATIF KONTEKSTUAL OPSIONAL", sent[0]["content"])
        after = self.ai.initiative_diagnostics(text)
        self.assertEqual(after["preview"]["reason"], "quota")
        self.assertFalse(after["quota_ready"])
        self.assertFalse(after["ready"])
        self.assertEqual(after["hints_today"], 1)

    def test_preview_user_optout_never_touches_quota_or_llm(self):
        self.seed_projects()
        before = self.ai.initiative_diagnostics()
        result = self.ai.initiative_diagnostics(
            "Aku sedang mengerjakan proyek Python, jangan diingat.")
        self.assertEqual(result["preview"]["reason"], "excluded_input")
        self.assertEqual(result["hints_today"], before["hints_today"])
        self.assertFalse((self.root/"initiative_cadence.db").exists())
        self.ai.local.chat.assert_not_called()

    def test_actual_rejected_hypothesis_blocks_status_and_preview(self):
        self.seed_projects()
        PerceptionLedger(self.root/"perception_ledger.db").observe(
            PerceptionSignals(("project_in_progress",)))
        self.assertTrue(PerceptionLedger(
            self.root/"perception_ledger.db").dismiss("project_in_progress"))
        status = self.ai.initiative_diagnostics(
            "Aku sedang mengerjakan proyek Python.")
        self.assertTrue(next(x for x in status["topics"]
                             if x["topic"] == "projects")["recurring"])
        self.assertFalse(status["ready"])
        self.assertEqual(status["preview"]["reason"], "dismissed")

    def test_disabled_perception_does_not_inject_stale_rejection(self):
        self.seed_projects()
        PerceptionLedger(self.root/"perception_ledger.db").observe(
            PerceptionSignals(("project_in_progress",)))
        PerceptionLedger(self.root/"perception_ledger.db").dismiss("project_in_progress")
        self.ai.settings = replace(self.ai.settings, perception_enabled=False)
        self.assertEqual(self.ai.initiative_diagnostics(
            "Aku sedang mengerjakan proyek Python.")["preview"]["reason"], "ready")

    def test_mode_off_still_reads_old_stats_but_does_not_offer_hint(self):
        self.seed_projects()
        self.ai.settings = replace(self.ai.settings, initiative_mode="off")
        state = self.ai.initiative_diagnostics(
            "Aku sedang mengerjakan proyek Python.")
        self.assertEqual(state["mode"], "off")
        self.assertFalse(state["ready"])
        self.assertEqual(state["preview"]["reason"], "off")

    def test_reset_only_clears_initiative_quota(self):
        self.seed_projects()
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.assertTrue(self.ai.clear_initiative_stats())
        state = self.ai.initiative_diagnostics()
        self.assertEqual(state["hints_today"], 0)
        self.assertEqual(state["turns"], 0)
        self.assertEqual(next(x for x in state["topics"]
                              if x["topic"] == "projects")["mentions"], 4)

    def test_cross_character_status_uses_shared_aggregate(self):
        self.seed_projects()
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.ai.activate_character(self.ai.prepare_character_switch("capri"))
        state = self.ai.initiative_diagnostics()
        self.assertEqual(state["hints_today"], 1)
        self.assertFalse(state["quota_ready"])

    def test_invalid_preview_input_fails_before_metadata_read(self):
        for value in (None, "", []):
            if value is None:
                continue  # None means a status request, not a preview.
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.ai.initiative_diagnostics(value)
        with self.assertRaises(ValueError):
            self.ai.initiative_diagnostics("a" * 701)

    def test_cli_status_correctly_reports_no_multiday_topic(self):
        from satou.cli import handle_command
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertTrue(handle_command("/initiative-status", self.ai))
        text = out.getvalue()
        self.assertIn("Kuota tersedia: ya", text)
        self.assertIn("Kategori berulang dan tidak ditolak: belum ada", text)
        self.assertIn("Siap untuk kalimat relevan berikutnya: tidak", text)
        self.assertNotIn("Siap ditawarkan: ya", text)

    def test_cli_preview_is_safe_and_does_not_echo_input(self):
        from satou.cli import handle_command
        out = io.StringIO()
        sentence = "Aku sedang mengerjakan proyek rahasia."
        with redirect_stdout(out):
            self.assertTrue(handle_command("/initiative-check " + sentence, self.ai))
        self.assertIn("Preview (baca-saja)", out.getvalue())
        self.assertNotIn(sentence, out.getvalue())
        self.assertFalse((self.root/"initiative_cadence.db").exists())
        self.assertFalse((self.root/"topic_engagement.db").exists())
        self.ai.local.chat.assert_not_called()

    def test_cli_preview_ready_still_does_not_call_ai_or_consume_quota(self):
        from satou.cli import handle_command
        self.seed_projects()
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertTrue(handle_command(
                "/initiative-check Aku sedang mengerjakan proyek Python.", self.ai))
        self.assertIn("Boleh menawarkan petunjuk opsional", out.getvalue())
        self.assertIn("Kategori: Proyek", out.getvalue())
        self.assertNotIn("Aku sedang mengerjakan proyek Python", out.getvalue())
        self.assertFalse((self.root/"initiative_cadence.db").exists())
        self.ai.local.chat.assert_not_called()

    def test_only_allowlisted_category_metadata_is_persisted(self):
        self.seed_projects()
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        with closing(sqlite3.connect(self.root/"initiative_cadence.db")) as db:
            data = str(db.execute("SELECT * FROM initiative_quota").fetchall())
        self.assertNotIn("Aku sedang", data)
        self.assertNotIn("Python", data)
        self.assertNotIn("Aurora", data)


if __name__ == "__main__":
    unittest.main()
