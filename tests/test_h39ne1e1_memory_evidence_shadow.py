"""H39-NE1E.1 local memory evidence resolver SHADOW (synthetic-only).

Covers legacy/curated overlap, conservative conflict signals, source
isolation, bounded diagnostics, and no changes to production model input.
Temporary SQLite files only; never reads or changes the owner's data.
"""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import json
import unittest

from satou.core.assistant import Assistant
from satou.memory.evidence_shadow_h39ne1e import (
    inspect_local_memory,
    MemoryShadowReport,
)
from satou.memory.store import MemoryStore
from satou.memory.structured_memory import StructuredMemory


def curated(category, title, content, scope="pengguna"):
    return "managed." + scope + "." + category + ": " + json.dumps(
        {"judul": title, "isi": content}, ensure_ascii=False
    )


class PureShadowTests(unittest.TestCase):
    def test_same_project_opposite_status_is_only_flagged(self):
        items = [
            "user.project: Proyek Aurora masih dikerjakan.",
            curated("project", "Aurora", "Proyek Aurora sudah selesai."),
        ]
        report = inspect_local_memory("Apa kabar proyek Aurora?", items)
        self.assertEqual(report.candidates, 2)
        self.assertEqual((report.legacy_facts, report.curated), (1, 1))
        self.assertEqual(report.possible_conflicts, 1)
        self.assertEqual(report.exact_duplicates, 0)
        self.assertEqual(items[0], "user.project: Proyek Aurora masih dikerjakan.")

    def test_distinct_projects_not_conflated(self):
        report = inspect_local_memory("Proyek apa yang pernah dibahas?", [
            "user.project: Proyek Aurora masih dikerjakan.",
            curated("project", "Nebula", "Proyek Nebula sudah selesai."),
        ])
        self.assertEqual(report.possible_conflicts, 0)

    def test_two_liked_games_are_not_a_conflict(self):
        result = inspect_local_memory("Rekomendasi game yang aku suka", [
            "user.likes: Aku suka Arknights.",
            curated("preference", "Game Hollow Knight", "Aku suka Hollow Knight."),
        ])
        self.assertEqual(result.possible_conflicts, 0)
        self.assertEqual(result.exact_duplicates, 0)

    def test_liking_vs_playing_does_not_imply_preference_change(self):
        result = inspect_local_memory("Apakah aku masih suka game?", [
            "user.likes: Aku suka Hollow Knight.",
            curated("note", "Aktivitas Arknights", "Sekarang sedang mencoba Arknights."),
        ])
        self.assertEqual(result.possible_conflicts, 0)

    def test_opposite_preference_needs_same_explicit_subject(self):
        items = [
            "user.likes: Aku suka Arknights.",
            curated("preference", "Game Arknights", "Aku tidak suka Arknights."),
        ]
        self.assertEqual(
            inspect_local_memory("Apakah aku suka Arknights?", items).possible_conflicts,
            1,
        )

    def test_exact_duplicate_across_curated_and_legacy_counts_once(self):
        items = [
            "user.likes: Suka bermain Arknights.",
            curated("preference", "Game Arknights", "Suka bermain Arknights."),
        ]
        result = inspect_local_memory("Game apa yang aku suka?", items)
        self.assertEqual(result.exact_duplicates, 1)
        self.assertEqual(result.suggested_count, 1)

    def test_category_difference_not_auto_deduped(self):
        # A game 'being played' is an activity, not necessarily preference.
        result = inspect_local_memory("Arknights", [
            "user.likes: Suka Arknights.",
            curated("note", "Aktivitas Arknights", "Suka Arknights."),
        ])
        self.assertEqual(result.exact_duplicates, 0)
        self.assertEqual(result.possible_conflicts, 0)

    def test_budget_is_only_a_hypothetical_recommendation(self):
        items = [
            curated("project", "Aurora", "Catatan Aurora " * 20),
            "user.project: Aurora sedang dikerjakan.",
            "user.likes: Suka Arknights.",
        ]
        report = inspect_local_memory("Bagaimana proyek Aurora?", items, memory_budget=120)
        self.assertEqual(report.candidates, len(items))
        self.assertTrue(report.memory_budget_exceeded)
        self.assertLessEqual(report.suggested_chars, 120)
        # Input is NEVER shortened or reordered for the real model.
        self.assertTrue(len(items[0]) > 120)

    def test_off_topic_and_freeform_are_distinct(self):
        report = inspect_local_memory("Apa itu fotosintesis?", [
            "Aku dulu mengerjakan laporan kantor.",
            "user.likes: Aku suka Arknights.",
        ])
        self.assertEqual(report.legacy_freeform, 1)
        self.assertEqual(report.legacy_facts, 1)
        self.assertEqual(report.off_topic_candidates, 2)
        self.assertEqual(report.suggested_count, 0)

    def test_bounded_and_malformed_snippets_are_skipped(self):
        items = ["x" * 2001, "managed.pengguna.project: bukan-json",
                 curated("project", "Aurora", "Masih dikerjakan.")]
        report = inspect_local_memory("Aurora", items)
        self.assertEqual(report.candidates, 1)
        self.assertEqual(report.curated, 1)
        self.assertEqual(report.context_chars, sum(len(x) for x in items))

    def test_diagnostics_never_expose_raw_facts_or_identifiers(self):
        sensitive_synthetic = "Proyek Aurora masih dikerjakan."
        report = inspect_local_memory("Apa status Aurora?", [
            "user.project: " + sensitive_synthetic
        ])
        self.assertIsInstance(report, MemoryShadowReport)
        logged = report.safe_log()
        self.assertNotIn("Aurora", logged)
        self.assertNotIn(sensitive_synthetic, logged)
        self.assertNotIn("user.project:", logged)
        self.assertNotIn("managed.", logged)

    def test_caps_history_and_candidates(self):
        items = ["user.project: Proyek Aurora masih dikerjakan."] * 40
        history = [{"role": "user", "content": "abc"}] * 30
        report = inspect_local_memory("Apa status Aurora?", items, history)
        self.assertEqual(report.candidates, 32)
        self.assertEqual(report.history_chars, 12 * len("abc"))

    def test_input_types_and_budget_guard(self):
        for args in ((None, []), ("halo", None)):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    inspect_local_memory(*args)
        with self.assertRaises(ValueError):
            inspect_local_memory("halo", [], memory_budget=0)
        with self.assertRaises(ValueError):
            inspect_local_memory("halo", [], history="not a list")


class AssistantShadowIntegrationTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        file = Path(folder.name) / "satou.db"
        self.memory = MemoryStore(file, character_id="capri")
        self.structured = StructuredMemory(file)
        self.memory.remember_fact("user", "project", "Proyek Aurora masih dikerjakan.")
        self.structured.add("shared", "capri", "project",
                            "Aurora", "Proyek Aurora sudah selesai.")

        ai = Assistant.__new__(Assistant)
        ai.settings = SimpleNamespace(
            character_id="capri",
            companion_enabled=True,
            companion_memory=True,
            memory_retrieval_mode="contextual",
            memory_fact_limit=5,
            memory_fact_budget=700,
            memory_shadow_enabled=True,
            profile=False,
        )
        ai.memory = self.memory
        ai._structured_store = self.structured
        ai.history = []
        self.ai = ai

    def test_shadow_runs_after_existing_memory_selection(self):
        question = "Apa informasi tentang proyek Aurora?"
        original_context = self.ai._memory_context(question) + self.ai._structured_context(
            question, "chat")
        with patch.object(self.memory, "list_facts", wraps=self.memory.list_facts) as reads:
            context, history, guidance, scoped = self.ai._model_turn_context(question, "chat")
        self.assertEqual(context, original_context)
        self.assertEqual(history, [])
        self.assertIsInstance(guidance, str)
        self.assertFalse(scoped)
        self.assertEqual(reads.call_count, 1)
        self.assertEqual(self.ai._memory_shadow_last.possible_conflicts, 1)

    def test_disabling_flag_does_not_change_actual_model_context(self):
        question = "Apa informasi tentang proyek Aurora?"
        enabled = self.ai._model_turn_context(question, "chat")
        del self.ai._memory_shadow_last
        self.ai.settings.memory_shadow_enabled = False
        disabled = self.ai._model_turn_context(question, "chat")
        self.assertEqual(enabled, disabled)
        self.assertFalse(hasattr(self.ai, "_memory_shadow_last"))

    def test_cloud_never_invokes_memory_shadow_or_local_retrievers(self):
        with patch.object(self.ai, "_observe_memory_shadow",
                          side_effect=AssertionError("shadow called in cloud")), \
             patch.object(self.ai, "_memory_context",
                          side_effect=AssertionError("private facts read")):
            result = self.ai._model_turn_context("Apa proyek Aurora?", "cloud")
        self.assertEqual(result, ([], [], "", False))

    def test_unnamed_current_activity_does_not_read_old_facts(self):
        with patch.object(self.ai, "_observe_memory_shadow",
                          side_effect=AssertionError("shadow called while scoped")), \
             patch.object(self.ai, "_memory_context",
                          side_effect=AssertionError("old facts read")):
            result = self.ai._model_turn_context("Aku sedang mengerjakan proyek.", "chat")
        self.assertEqual(result[:2], ([], []))
        self.assertTrue(result[-1])

    def test_profile_logs_are_aggregate_only(self):
        self.ai.settings.profile = True
        output = StringIO()
        with redirect_stdout(output):
            self.ai._model_turn_context("Apa informasi tentang proyek Aurora?", "chat")
        line = output.getvalue()
        self.assertIn("memory shadow (no response change)", line)
        self.assertNotIn("Aurora", line)
        self.assertNotIn("Proyek Aurora", line)

    def test_shadow_error_is_nonfatal(self):
        with patch(
            "satou.memory.evidence_shadow_h39ne1e.inspect_local_memory",
            side_effect=ValueError("synthetic invalid"),
        ):
            result = self.ai._model_turn_context("Apa informasi tentang proyek Aurora?", "chat")
        self.assertTrue(result[0])
        self.assertFalse(result[-1])


if __name__ == "__main__":
    unittest.main()
