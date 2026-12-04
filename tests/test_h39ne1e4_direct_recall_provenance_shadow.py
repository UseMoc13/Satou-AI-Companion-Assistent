"""H39-NE1E.4: non-destructive direct-memory provenance audit.

All facts and dates are fictional. Tests use TemporaryDirectory SQLite
instances, never the user's actual satou.db or Groq credentials.
"""
from dataclasses import asdict
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import unittest
from contextlib import redirect_stdout
from io import StringIO

from satou.core.assistant import Assistant
from satou.memory.direct_recall_shadow_h39ne1e4 import (
    DirectRecallAudit,
    audit_direct_recall_records,
    direct_recall_scope,
    observe_direct_recall_sources,
)
from satou.memory.store import MemoryStore
from satou.memory.structured_memory import StructuredMemory


class DirectRecallProvenanceTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "fictional.db"
        self.legacy = MemoryStore(self.path, character_id="capri")
        self.curated = StructuredMemory(self.path)
        self.ai = Assistant.__new__(Assistant)
        self.ai.settings = SimpleNamespace(
            character_id="capri", name="Capri", assistant_enabled=False,
            companion_enabled=True, companion_memory=True,
            memory_response_mode="direct", memory_shadow_enabled=True,
            profile=False,
        )
        self.ai.memory = self.legacy
        self.ai._structured_store = self.curated
        self.ai.history = []

    def _atlas(self):
        self.legacy.remember_fact("user", "project", "Proyek Atlas masih dikerjakan.")
        self.curated.add("shared", "capri", "project",
                         "Atlas", "Proyek Atlas sudah selesai.")
        # Fixed synthetic timestamps. Neither is a verification of truth.
        with self.legacy.connect() as db:
            db.execute(
                "UPDATE companion_facts SET updated_at='2025-01-01T00:00:00+00:00' "
                "WHERE owner='user' AND key='project'")
        with self.curated.connect() as db:
            db.execute(
                "UPDATE managed_memory SET updated_at='2026-01-01T00:00:00+00:00' "
                "WHERE scope='shared' AND category='project'")

    def _observe(self, question, *, backend="chat", source="companion-memory"):
        return self.ai._observe_direct_recall_shadow(question, backend, source)

    def test_frozen_legacy_answer_is_observed_but_not_modified(self):
        self._atlas()
        question = "Proyek apa yang sedang saya kerjakan?"
        before_legacy = self.legacy.list_facts("user")
        before_curated = self.curated.list_entries("shared", "capri")
        direct = self.ai._direct_reply(question)
        self.assertEqual(direct[1], "companion-memory")
        self.assertIn("masih dikerjakan", direct[0])
        self._observe(question)
        report = self.ai._direct_memory_shadow_last
        self.assertIsInstance(report, DirectRecallAudit)
        self.assertEqual(report.category, "project")
        self.assertEqual(report.pattern, "legacy_pattern")
        self.assertEqual((report.legacy_count, report.curated_count,
                          report.matched_pairs, report.possible_conflicts),
                         (1, 1, 1, 1))
        self.assertEqual((report.curated_edited_later,
                          report.legacy_edited_later,
                          report.same_or_unknown_time), (1, 0, 0))
        self.assertEqual(direct, self.ai._direct_reply(question))
        self.assertEqual(before_legacy, self.legacy.list_facts("user"))
        self.assertEqual(before_curated, self.curated.list_entries("shared", "capri"))

    def test_broad_curated_answer_preserved_and_audited(self):
        self._atlas()
        question = "Apa yang kamu ingat tentang proyek?"
        direct = self.ai._direct_reply(question)
        self.assertIn("sudah selesai", direct[0])
        self.assertNotIn("masih dikerjakan", direct[0])
        self._observe(question)
        self.assertEqual(self.ai._direct_memory_shadow_last.pattern, "curated_pattern")
        self.assertEqual(self.ai._direct_memory_shadow_last.possible_conflicts, 1)
        self.assertEqual(direct, self.ai._direct_reply(question))

    def test_named_different_project_not_merged(self):
        self.legacy.remember_fact("user", "project", "Proyek Orion East masih aktif.")
        self.curated.add("shared", "capri", "project",
                         "Orion West", "Proyek Orion West sudah selesai.")
        self._observe("Proyek apa yang sedang saya kerjakan?")
        report = self.ai._direct_memory_shadow_last
        self.assertEqual(report.matched_pairs, 0)
        self.assertEqual(report.possible_conflicts, 0)

    def test_different_project_phases_are_not_conflicts(self):
        self.legacy.remember_fact("user", "project",
                                  "Proyek Atlas tahap satu sudah selesai.")
        self.curated.add("shared", "capri", "project",
                         "Atlas", "Proyek Atlas tahap dua masih berjalan.")
        self._observe("Apa yang kamu ingat tentang proyek?")
        self.assertEqual(self.ai._direct_memory_shadow_last.possible_conflicts, 0)

    def test_historical_change_abstains(self):
        self.legacy.remember_fact("user", "project",
                                  "Dulu Proyek Atlas masih berjalan.")
        self.curated.add("shared", "capri", "project",
                         "Atlas", "Sekarang Proyek Atlas sudah selesai.")
        self._observe("Apa proyek saya?")
        self.assertEqual(self.ai._direct_memory_shadow_last.possible_conflicts, 0)

    def test_duplicate_is_not_a_conflict(self):
        self.legacy.remember_fact("user", "likes", "Aku suka Arknights.")
        self.curated.add("shared", "capri", "preference",
                         "Arknights", "Aku suka Arknights.")
        self._observe("Apa kesukaan saya?")
        report = self.ai._direct_memory_shadow_last
        self.assertEqual((report.matched_pairs, report.duplicate_pairs,
                          report.possible_conflicts), (1, 1, 0))

    def test_preference_conflict_without_model_guess(self):
        self.legacy.remember_fact("user", "likes", "Aku suka Arknights.")
        self.curated.add("shared", "capri", "preference",
                         "Arknights", "Aku tidak suka Arknights.")
        self._observe("Aku suka apa?")
        self.assertEqual(self.ai._direct_memory_shadow_last.possible_conflicts, 1)

    def test_unrelated_shared_notes_do_not_abort(self):
        self._atlas()
        self.curated.add("shared", "capri", "note",
                         "Catatan fiksi", "Sebuah catatan contoh.")
        self._observe("Apa yang kamu ingat tentang proyek?")
        report = self.ai._direct_memory_shadow_last
        self.assertEqual((report.curated_count, report.possible_conflicts), (1, 1))

    def test_shared_only_not_other_character_experiences(self):
        self._atlas()
        self.curated.add("character", "satou", "experience",
                         "Atlas Satou", "Proyek Atlas masih aktif.")
        self.curated.add("character", "capri", "note",
                         "Atlas Capri", "Proyek Atlas masih berjalan.")
        self.legacy.remember_fact("assistant", "project",
                                  "Proyek Atlas masih aktif.")
        self._observe("Apa proyek saya?")
        report = self.ai._direct_memory_shadow_last
        self.assertEqual((report.legacy_count, report.curated_count), (1, 1))
        self.assertEqual(report.possible_conflicts, 1)

    def test_missing_time_does_not_forge_priority(self):
        self._atlas()
        with self.legacy.connect() as db:
            db.execute(
                "UPDATE companion_facts SET updated_at='not-a-date' "
                "WHERE owner='user' AND key='project'")
        self._observe("Apa proyek saya?")
        report = self.ai._direct_memory_shadow_last
        self.assertEqual(report.possible_conflicts, 1)
        self.assertEqual((report.curated_edited_later,
                          report.legacy_edited_later,
                          report.same_or_unknown_time), (0, 0, 1))

    def test_reverse_time_only_counts_never_chooses_truth(self):
        self._atlas()
        with self.legacy.connect() as db:
            db.execute(
                "UPDATE companion_facts SET updated_at='2027-01-01T00:00:00+00:00' "
                "WHERE owner='user' AND key='project'")
        self._observe("Apa proyek saya?")
        report = self.ai._direct_memory_shadow_last
        self.assertEqual((report.curated_edited_later,
                          report.legacy_edited_later), (0, 1))
        self.assertEqual(report.possible_conflicts, 1)

    def test_paged_legacy_inventory_is_bounded(self):
        # More than 60 unrelated fictional facts: audit does not scan forever.
        for number in range(65):
            self.legacy.remember_fact(
                "user", "project", f"Proyek Fiksi{number:02d} sedang dikerjakan.")
        self._observe("Apa proyek saya?")
        report = self.ai._direct_memory_shadow_last
        self.assertEqual(report.legacy_count, 60)
        self.assertTrue(report.legacy_truncated)

    def test_disabled_and_cloud_and_unrelated_turn_do_not_read_storage(self):
        self.ai.memory = SimpleNamespace(
            list_fact_details=lambda *a, **kw: self.fail("unexpected DB read"))
        self.ai._structured_store = SimpleNamespace(
            list_entries=lambda *a, **kw: self.fail("unexpected DB read"))
        self.ai.settings.memory_shadow_enabled = False
        self._observe("Apa proyek saya?")
        self.ai.settings.memory_shadow_enabled = True
        self._observe("Apa proyek saya?", backend="cloud")
        self._observe("Apa proyek saya?", source="arithmetic")
        self._observe("Bagaimana cuaca?", backend="chat")
        self.assertFalse(hasattr(self.ai, "_direct_memory_shadow_last"))

    def test_character_switch_clears_last_shadow_snapshot(self):
        self._atlas()
        self._observe("Apa proyek saya?")
        self.assertIsNotNone(self.ai._direct_memory_shadow_last)
        self.ai._character_histories = {}
        next_settings = SimpleNamespace(**vars(self.ai.settings))
        next_settings.character_id = "satou"
        next_memory = MemoryStore(self.path, character_id="satou")
        self.ai.activate_character((next_settings, next_memory, []))
        self.assertEqual(self.ai.settings.character_id, "satou")
        self.assertFalse(hasattr(self.ai, "_direct_memory_shadow_last"))

    def test_storage_failure_never_blocks_original_response(self):
        self._atlas()
        answer_before = self.ai._direct_reply("Apa proyek saya?")
        with patch.object(
            self.legacy, "list_fact_details",
            side_effect=sqlite3.OperationalError("synthetic database busy"),
        ):
            self._observe("Apa proyek saya?")
        self.assertFalse(hasattr(self.ai, "_direct_memory_shadow_last"))
        self.assertEqual(answer_before, self.ai._direct_reply("Apa proyek saya?"))

    def test_profile_log_exposes_aggregates_only(self):
        self._atlas()
        self.ai.settings.profile = True
        output = StringIO()
        with redirect_stdout(output):
            self._observe("Apa proyek saya?")
        log = output.getvalue()
        self.assertIn("[H39-NE1E.4]", log)
        self.assertIn("conflicts=1", log)
        for sensitive in ("Atlas", "masih dikerjakan", "sudah selesai",
                          "2025-", "2026-", "user.project", "managed."):
            self.assertNotIn(sensitive, log)
            self.assertNotIn(sensitive, repr(self.ai._direct_memory_shadow_last))
        self.assertEqual(
            set(asdict(self.ai._direct_memory_shadow_last)),
            {"category", "pattern", "legacy_count", "curated_count",
             "matched_pairs", "possible_conflicts", "duplicate_pairs",
             "curated_edited_later", "legacy_edited_later",
             "same_or_unknown_time", "legacy_truncated"},
        )


class PureDirectRecallContractTests(unittest.TestCase):
    def test_exact_question_scope_not_fuzzy_chat(self):
        self.assertEqual(direct_recall_scope("Apa proyek saya?"),
                         ("project", "legacy_pattern"))
        self.assertEqual(direct_recall_scope("Aku suka apa?"),
                         ("preference", "legacy_pattern"))
        self.assertEqual(direct_recall_scope("Apa yang kamu ingat tentang proyek?"),
                         ("project", "curated_pattern"))
        for question in ("Tolong ingat ini", "Sedang apa?", "Apa status proyek Atlas?",
                         "Apa yang kamu ingat tentang pengalaman?",
                         "Bukan pertanyaan proyek saya", None, "A"*201):
            self.assertIsNone(direct_recall_scope(question))

    def test_scopes_reject_forged_personal_or_character_records(self):
        question = "Apa proyek saya?"
        base = {"owner": "user", "key": "project",
                "value": "Proyek Atlas masih berjalan.",
                "updated_at": "2025-01-01T00:00:00+00:00"}
        with self.assertRaises(ValueError):
            audit_direct_recall_records(question, [{**base, "owner": "assistant"}], [])
        with self.assertRaises(ValueError):
            audit_direct_recall_records(question, [], [{
                "scope": "character", "character": "satou",
                "category": "project", "title": "Atlas",
                "content": "Proyek Atlas selesai."}])
        with self.assertRaises(ValueError):
            audit_direct_recall_records(question, [base]*61, [])
        with self.assertRaises(ValueError):
            audit_direct_recall_records(question, [], [], legacy_truncated=1)

    def test_no_report_or_sql_when_character_invalid(self):
        with self.assertRaises(ValueError):
            audit_direct_recall_records("Apa proyek saya?", [{"owner": "bad"}], [])
        self.assertIsNone(observe_direct_recall_sources(
            "Apa proyek saya?", "unmanaged",
            SimpleNamespace(list_fact_details=lambda **kw: self.fail("read")),
            SimpleNamespace(list_entries=lambda **kw: self.fail("read")),
        ))


if __name__ == "__main__":
    unittest.main()
