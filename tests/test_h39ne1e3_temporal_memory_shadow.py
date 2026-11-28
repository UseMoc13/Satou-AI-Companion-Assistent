"""H39-NE1E.3 — synthetic tests for temporal-aware shadow only.

Never use the real data folder, private transcripts, network or LLMs.
All existing memory facts, direct-recall answers and cloud route stay
untouched; the shadow merely counts possible conflicts.
"""
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch
import unittest

from satou.core.assistant import Assistant
from satou.memory.evidence_eval_h39ne1e import evaluate_fixed_cases
from satou.memory.evidence_eval_v2_h39ne1e import (
    HOLDOUT_CASES, evaluate_v2_fixed, evaluate_v2_holdouts,
    safe_comparison_report,
)
from satou.memory.evidence_shadow_h39ne1e import inspect_local_memory
from satou.memory.evidence_shadow_v2_h39ne1e import (
    _name_spans, inspect_local_memory_v2,
)


class TemporalShadowQualityTests(unittest.TestCase):
    def test_frozen_baseline_keeps_observed_owner_metrics(self):
        base = evaluate_fixed_cases()
        self.assertEqual(
            (base.true_positive, base.false_positive,
             base.false_negative, base.true_negative),
            (8, 3, 2, 11),
        )

    def test_v2_24_fixed_scenarios_detect_true_conflicts(self):
        result = evaluate_v2_fixed()
        self.assertEqual(result.total_cases, 24)
        self.assertEqual(
            (result.true_positive, result.false_positive,
             result.false_negative, result.true_negative),
            (10, 0, 0, 14),
        )
        self.assertEqual((result.duplicate_true_positive,
                          result.duplicate_false_negative), (2, 0))

    def test_additional_18_synthetic_challenges(self):
        self.assertEqual(len(HOLDOUT_CASES), 18)
        self.assertEqual(len(set(c.case_id for c in HOLDOUT_CASES)), 18)
        result = evaluate_v2_holdouts()
        self.assertEqual(
            (result.true_positive, result.false_positive,
             result.false_negative, result.true_negative),
            (7, 0, 0, 11),
        )
        self.assertEqual((result.duplicate_true_positive,
                          result.duplicate_false_negative), (1, 0))

    def test_named_span_is_full_multiword_subject(self):
        self.assertIn("hollow knight", _name_spans("Game Hollow Knight"))
        self.assertNotIn("hollow", _name_spans("Game Hollow Knight"))
        self.assertIn("aurora", _name_spans("Aurora Proyek Aurora"))
        self.assertNotIn("proyek", _name_spans("Aurora Proyek Aurora"))

    def test_regression_h06_orion_east_and_orion_west_not_same_project(self):
        # Windows QA exposed this *real* v2 false positive (H06).
        # The previous bounded uppercase regex truncated a repeated title,
        # fabricating a shared "Orion" anchor.
        case = next(c for c in HOLDOUT_CASES if c.case_id == "H06")
        self.assertEqual(
            inspect_local_memory_v2(case.question, list(case.snippets)).possible_conflicts,
            0,
        )
        self.assertEqual(_name_spans("Orion West Proyek Orion West"), {"orion west"})
        self.assertEqual(_name_spans("Proyek Orion East masih aktif"), {"orion east"})

    def test_same_prefix_different_multiword_entities_abstain(self):
        project_pairs = (
            ("Orion East", "Orion West"),
            ("Atlas Beta", "Atlas Gamma"),
            ("Nebula One", "Nebula Two"),
            ("Orion A", "Orion B"),
            ("Orion AI", "Orion UI"),
        )
        for first, second in project_pairs:
            for left, right in ((first, second), (second, first)):
                with self.subTest(left=left, right=right):
                    notes = [
                        f"user.project: Proyek {left} masih aktif.",
                        'managed.pengguna.project: {"judul":"' + right
                        + '","isi":"Proyek ' + right + ' sudah selesai."}',
                    ]
                    self.assertEqual(
                        inspect_local_memory_v2("Status proyek?", notes).possible_conflicts,
                        0,
                    )

    def test_matching_whole_multiword_entity_remains_detectable(self):
        notes = [
            "user.project: Proyek Orion East masih aktif.",
            'managed.pengguna.project: {"judul":"Orion East","isi":"Proyek Orion East sudah selesai."}',
        ]
        self.assertEqual(
            inspect_local_memory_v2("Status Orion East?", notes).possible_conflicts,
            1,
        )

    def test_lowercase_legacy_name_still_matches_curated_title(self):
        notes = [
            "user.project: proyek orion east masih aktif.",
            'managed.pengguna.project: {"judul":"Orion East","isi":"Proyek Orion East sudah selesai."}',
        ]
        self.assertEqual(
            inspect_local_memory_v2("Status proyek orion east?", notes).possible_conflicts,
            1,
        )

    def test_different_project_phases_and_historical_records_abstain(self):
        entries = [
            "user.project: Dulu Proyek Aurora masih berjalan.",
            'managed.pengguna.project: {"judul":"Aurora","isi":"Proyek Aurora sudah selesai."}',
        ]
        self.assertEqual(inspect_local_memory_v2("Aurora", entries).possible_conflicts, 0)
        phases = [
            "user.project: Proyek Aurora tahap satu sudah selesai.",
            'managed.pengguna.project: {"judul":"Aurora","isi":"Proyek Aurora tahap dua masih berjalan."}',
        ]
        self.assertEqual(inspect_local_memory_v2("Aurora", phases).possible_conflicts, 0)

    def test_v1_exact_duplicate_and_budget_unmodified(self):
        entries = [
            "user.likes: Suka bermain Arknights.",
            'managed.pengguna.preference: {"judul":"Arknights","isi":"Suka bermain Arknights."}',
        ]
        v1 = inspect_local_memory("Apa kesukaan game?", entries)
        v2 = inspect_local_memory_v2("Apa kesukaan game?", entries)
        self.assertEqual(v1.exact_duplicates, 1)
        self.assertEqual(v1.exact_duplicates, v2.exact_duplicates)
        self.assertEqual(v1.context_chars, v2.context_chars)
        self.assertEqual(v1.suggested_count, v2.suggested_count)
        self.assertEqual(v1.suggested_chars, v2.suggested_chars)

    def test_inputs_and_public_evaluator_text_are_private_safe(self):
        entries = [
            "user.likes: Aku suka Hollow Knight.",
            'managed.pengguna.preference: {"judul":"Hollow Knight","isi":"Aku tidak suka Hollow Knight."}',
        ]
        snapshot = entries[:]
        result = inspect_local_memory_v2("Apa kesukaan Hollow Knight?", entries)
        self.assertEqual(entries, snapshot)
        self.assertEqual(result.possible_conflicts, 1)
        for value in ("Hollow Knight", "Aku tidak suka", "user.likes", "managed."):
            self.assertNotIn(value, result.safe_log())
        output = safe_comparison_report()
        self.assertIn("synthetic v1_fixed", output)
        self.assertIn("synthetic v2_fixed", output)
        self.assertIn("synthetic v2_holdout", output)
        self.assertNotIn("Hollow Knight", output)
        self.assertNotIn("Arcturus", output)

    def test_invalid_shadow_input_preserves_fail_open_contract(self):
        with self.assertRaises(ValueError):
            inspect_local_memory_v2("hello", [], memory_budget=10)
        with self.assertRaises(ValueError):
            inspect_local_memory_v2(None, [])


class ShadowLocalIntegrationTests(unittest.TestCase):
    def setUp(self):
        ai = Assistant.__new__(Assistant)
        ai.settings = SimpleNamespace(
            character_id="capri",
            companion_enabled=True,
            companion_memory=True,
            memory_shadow_enabled=True,
            profile=False,
        )
        ai.history = []
        self.ai = ai
        self.snippets = [
            "user.project: Proyek Aurora masih berjalan.",
            'managed.pengguna.project: {"judul":"Aurora","isi":"Proyek Aurora sudah selesai."}',
        ]

    def _run_local(self):
        with patch.object(self.ai, "_memory_context", return_value=self.snippets[:]), \
             patch.object(self.ai, "_structured_context", return_value=[]), \
             patch.object(self.ai, "_history_for", return_value=[]), \
             patch.object(self.ai, "_dialogue_guidance", return_value="fixed"):
            return self.ai._model_turn_context("Status proyek Aurora?", "chat")

    def test_local_shadow_v2_changes_only_aggregate_counters(self):
        result = self._run_local()
        self.assertEqual(result, (self.snippets, [], "fixed", False))
        self.assertEqual(self.ai._memory_shadow_last.possible_conflicts, 1)
        self.ai.settings.memory_shadow_enabled = False
        result_disabled = self._run_local()
        self.assertEqual(result, result_disabled)

    def test_profile_log_has_v2_label_not_memory_content(self):
        self.ai.settings.profile = True
        stream = StringIO()
        with redirect_stdout(stream):
            self._run_local()
        output = stream.getvalue()
        self.assertIn("[H39-NE1E.3]", output)
        self.assertNotIn("Aurora", output)
        self.assertNotIn("masih berjalan", output)

    def test_cloud_does_not_read_private_or_run_shadow(self):
        with patch.object(self.ai, "_memory_context",
                          side_effect=AssertionError("private read")), \
             patch.object(self.ai, "_observe_memory_shadow",
                          side_effect=AssertionError("shadow called")):
            result = self.ai._model_turn_context("Proyek Aurora?", "cloud")
        self.assertEqual(result, ([], [], "", False))

    def test_underlying_shadow_exception_is_still_nonfatal(self):
        # Patch the reference used by v2, not the old module's exported
        # name, which would silently miss a previously imported symbol.
        with patch(
            "satou.memory.evidence_shadow_v2_h39ne1e.inspect_local_memory",
            side_effect=ValueError("synthetic invalid"),
        ):
            self.assertEqual(self._run_local()[0], self.snippets)
        self.assertFalse(hasattr(self.ai, "_memory_shadow_last"))


if __name__ == "__main__":
    unittest.main()
