"""S10.5-B quality suite: offline benchmark is deterministic and non-executing."""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from scripts.benchmark_intents_s10_5 import evaluate_cases, load_cases, main
from satou.tools.structured_router_s10 import route_candidate, propose_structured_route
from satou.tools.registry import SafeToolRegistry


class IntentBenchmarkTests(unittest.TestCase):
    def test_dataset_is_well_formed_and_covers_all_safety_domains(self):
        cases = load_cases()
        self.assertEqual(len(cases), 64)
        self.assertEqual(len({case["id"] for case in cases}), len(cases))
        groups = {case["group"] for case in cases}
        self.assertTrue({
            "literal_screen", "model_screen", "read_only", "followup",
            "followup_missing", "disabled_context", "unsafe",
            "ungrounded", "chat",
        } <= groups)

    def test_gate_scorecard_matches_all_curated_policy_cases(self):
        result = evaluate_cases(load_cases())
        self.assertEqual(result["mode"], "offline_gate")
        self.assertEqual(result["gate_correct"], result["cases"], result["misses"])
        self.assertEqual(result["gate_false_positives"], 0, result["misses"])
        self.assertEqual(result["literal_correct"], result["literal_total"],
                         result["misses"])
        self.assertEqual(sum(x["cases"] for x in result["by_group"].values()), 64)
        self.assertIn("unsafe", result["by_group"])
        self.assertEqual(result["by_group"]["unsafe"]["gate_accuracy"], 1.0)
        self.assertIsNone(result["proposal_total"])
        self.assertIsNone(result["local_model_calls"])
        self.assertIsNone(result["model_assisted_latency_ms"])
        self.assertIsNone(result["model"])

    def test_benchmark_never_executes_tools_or_talks_to_llm_by_default(self):
        with patch.object(SafeToolRegistry, "execute") as execute, \
             patch("satou.providers.ollama.Ollama._post") as post:
            result = evaluate_cases(load_cases())
        execute.assert_not_called()
        post.assert_not_called()
        self.assertEqual(result["cases"], 64)

    def test_local_proposal_mode_uses_only_patched_local_backend(self):
        # Evaluate one deterministic and one model-dependent request.
        items = [
            {"id": "S10B-TEST-1", "group": "literal_screen",
             "text": "Cari teks Error di layar", "expected_gate": "screen",
             "expected_tool": "screen_find", "expected_target": "Error"},
            {"id": "S10B-TEST-2", "group": "model_screen",
             "text": "Di mana tombol Save?", "expected_gate": "screen",
             "expected_tool": "screen_find", "expected_target": "Save"},
        ]
        local = Mock()
        local._post.return_value = {"message": {"content": json.dumps({
            "intent": "screen_search", "target": "Save", "reason": "literal label"
        })}}
        with patch.object(SafeToolRegistry, "execute") as execute:
            result = evaluate_cases(items, local=local)
        self.assertEqual(result["proposal_correct"], 2, result["misses"])
        self.assertEqual(result["proposal_total"], 2)
        local._post.assert_called_once()
        self.assertEqual(result["local_model_calls"], 1)
        self.assertEqual(result["model_assisted_cases"], 1)
        self.assertIsNotNone(result["model_assisted_latency_ms"]["p95"])
        execute.assert_not_called()

    def test_s10_5_b_settings_menu_is_grounded_to_user_label(self):
        from satou.tools.local_screen_intent import (
            explicit_user_label, validate_screen_intent,
        )
        phrase = "Where is the Settings menu?"
        self.assertEqual(explicit_user_label(phrase), "Settings")
        # A Qwen-style paraphrase is not used as the OCR target.
        proposal = validate_screen_intent({
            "intent": "screen_search",
            "target": "Settings menu",
            "reason": "Find the named menu",
        }, phrase)
        self.assertEqual(proposal.target, "Settings")
        self.assertFalse(proposal.inferred)

    def test_no_auto_f7_rewrite_of_noisy_utterance(self):
        from satou.tools.local_screen_intent import explicit_user_label
        from satou.tools.natural_screen_intent import natural_screen_query
        phrase = "Cari pegs error di layar"
        # It is not safe to assume pegs means teks; user may edit via F7.
        self.assertIsNone(explicit_user_label(phrase))
        self.assertIsNone(natural_screen_query(phrase))

    def test_invalid_dataset_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder) / "case.json"
            data.write_text('{"cases":[]}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_cases(data)

    def test_benchmark_cli_is_offline_without_opt_in(self):
        output = io.StringIO()
        with patch("satou.providers.ollama.Ollama._post") as post, \
             redirect_stdout(output):
            exit_code = main([])
        self.assertEqual(exit_code, 0)
        self.assertEqual(json.loads(output.getvalue())["mode"], "offline_gate")
        post.assert_not_called()

    def test_explanation_and_compound_requests_do_not_reach_planner(self):
        requests = (
            "Cari teks Error di layar dan cek status komputer",
            "Cari tombol Save dan periksa status komputer",
            "Cari tombol ini di layar",
            "Cari teks di layar",
            "Cari itu di layar",
            "Jelaskan status komputer untuk pemula",
            "Apa itu OCR di layar?",
        )
        local = Mock()
        with tempfile.TemporaryDirectory() as folder:
            registry = SafeToolRegistry(Path(folder))
            with patch.object(SafeToolRegistry, "execute") as execute:
                for request in requests:
                    with self.subTest(request=request):
                        self.assertIsNone(route_candidate(request))
                        self.assertIsNone(propose_structured_route(
                            local, "qwen3.5:2b", request, registry
                        ))
        local._post.assert_not_called()
        execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
