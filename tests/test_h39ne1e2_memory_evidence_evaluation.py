"""H39-NE1E.2: truthful offline detector quality + direct-recall priority audit.

All examples are synthetic. These tests deliberately assert known missed
and spurious conflict cases: a passing test is NOT a pass in memory quality.
No real DB, LLM, cloud, or user-history access.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import unittest

from satou.core.assistant import Assistant
from satou.memory.evidence_eval_h39ne1e import CASES, evaluate_fixed_cases
from satou.memory.store import MemoryStore
from satou.memory.structured_memory import StructuredMemory


class ShadowEvaluationTests(unittest.TestCase):
    def test_case_set_is_fixed_and_all_labels_are_explicit(self):
        self.assertGreaterEqual(len(CASES), 24)
        self.assertEqual(len(set(item.case_id for item in CASES)), len(CASES))
        for case in CASES:
            self.assertTrue(case.case_id)
            self.assertIs(type(case.expected_conflict), bool)
            self.assertIs(type(case.expected_duplicate), bool)
            self.assertEqual(len(case.snippets), 2)
            self.assertNotIn("password", " ".join(case.snippets).lower())

    def test_current_baseline_exposes_false_positives_and_negatives(self):
        result = evaluate_fixed_cases()
        self.assertEqual(result.total_cases, 24)
        self.assertEqual(
            (result.true_positive, result.false_positive,
             result.false_negative, result.true_negative),
            (8, 3, 2, 11),
        )
        self.assertEqual(
            set(result.conflict_false_positive_ids),
            {"P04", "P06", "G06"},
        )
        self.assertEqual(
            set(result.conflict_false_negative_ids),
            {"P05", "G07"},
        )
        self.assertLess(result.precision, 1.0)
        self.assertLess(result.recall, 1.0)

    def test_exact_duplicate_controls_do_not_get_lost(self):
        result = evaluate_fixed_cases()
        self.assertEqual(
            (result.duplicate_true_positive, result.duplicate_false_positive,
             result.duplicate_false_negative, result.duplicate_true_negative),
            (2, 0, 0, 22),
        )

    def test_report_is_only_counters_and_synthetic_ids(self):
        result = evaluate_fixed_cases()
        report = result.safe_text()
        self.assertIn("synthetic-only", report)
        self.assertIn("TP=8", report)
        self.assertIn("false_positive_ids=", report)
        self.assertNotIn("Aurora", report)
        self.assertNotIn("Hollow Knight", report)
        self.assertNotIn("Aku suka", report)
        self.assertNotIn("user.project:", report)

    def test_evaluator_does_not_call_storage_cloud_or_tools(self):
        with patch("satou.memory.evidence_eval_h39ne1e.inspect_local_memory",
                   wraps=__import__(
                       "satou.memory.evidence_shadow_h39ne1e", fromlist=[
                           "inspect_local_memory"]).inspect_local_memory) as check:
            first = evaluate_fixed_cases()
        self.assertEqual(check.call_count, len(CASES))
        self.assertEqual(first, evaluate_fixed_cases())


class DirectRecallSourceAuditTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "satou.db"
        legacy = MemoryStore(path, character_id="capri")
        curated = StructuredMemory(path)
        legacy.remember_fact("user", "project", "Proyek Atlas masih dikerjakan.")
        curated.add("shared", "capri", "project",
                    "Atlas", "Proyek Atlas sudah selesai.")
        self.legacy = legacy
        self.curated = curated

        ai = Assistant.__new__(Assistant)
        ai.settings = SimpleNamespace(
            character_id="capri",
            name="Capri",
            companion_enabled=True,
            assistant_enabled=False,
            companion_memory=True,
            memory_response_mode="direct",
            profile=False,
        )
        ai.memory = legacy
        ai._structured_store = curated
        ai.history = []
        self.ai = ai

    def test_curated_specific_broad_recall_wins_without_merging(self):
        question = "Apa yang kamu ingat tentang proyek?"
        with patch.object(self.ai, "_observe_memory_shadow",
                          side_effect=AssertionError("shadow must not be called")):
            answer, source = self.ai._direct_reply(question)
        self.assertEqual(source, "companion-memory")
        self.assertIn("sudah selesai", answer)
        self.assertNotIn("masih dikerjakan", answer)

    def test_current_project_question_uses_legacy_direct_route(self):
        # THIS IS A DOCUMENTED DIRECT-RECALL WEAKNESS, NOT A CORRECT ANSWER.
        # Both stores contain synthetic status claims, but the legacy-only
        # direct handler does not reconcile curated source or dates.
        with patch.object(self.ai, "_observe_memory_shadow",
                          side_effect=AssertionError("shadow must not be called")):
            answer, source = self.ai._direct_reply(
                "Proyek apa yang sedang saya kerjakan?"
            )
        self.assertEqual(source, "companion-memory")
        self.assertIn("masih dikerjakan", answer)
        self.assertNotIn("sudah selesai", answer)
        self.assertEqual(
            self.curated.list_entries("shared", "capri")[0]["content"],
            "Proyek Atlas sudah selesai.",
        )

    def test_no_storage_mutations_or_cross_character_access(self):
        legacy_before = self.legacy.list_facts("user")
        curated_before = self.curated.list_entries("shared", "capri")
        self.ai._direct_reply("Proyek apa yang sedang saya kerjakan?")
        self.ai._direct_reply("Apa yang kamu ingat tentang proyek?")
        self.assertEqual(self.legacy.list_facts("user"), legacy_before)
        self.assertEqual(self.curated.list_entries("shared", "capri"), curated_before)


if __name__ == "__main__":
    unittest.main()
