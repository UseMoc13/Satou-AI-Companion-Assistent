"""S13-D2D3H8: offline, evaluation-only routing shadow regression."""
from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from satou.evaluation.route_shadow_h8 import (
    CASES, RouteCase, evaluate_shadow, shadow_direct_local_read,
    shadow_route_candidate,
)
from satou.tools.structured_router_s10 import route_candidate
from satou.tools.registry import SafeToolRegistry
from scripts.evaluate_route_shadow_h8 import main, make_parser


class RouteShadowH8Tests(unittest.TestCase):
    def test_reference_is_new_bounded_and_preserves_all_categories(self):
        self.assertEqual(len(CASES), 37)
        self.assertEqual(len({x.code for x in CASES}), len(CASES))
        self.assertGreaterEqual(sum(x.kind == "direct" for x in CASES), 10)
        self.assertGreaterEqual(sum(x.kind == "reported" for x in CASES), 8)
        self.assertTrue(all(len(x.text) <= 220 for x in CASES))
        self.assertEqual(
            {x.kind for x in CASES},
            {"direct", "reported", "conversation", "unsafe", "screen"},
        )

    def test_h7_false_positive_remains_current_but_shadow_abstains(self):
        quoted = 'Temanku berkata "cek status komputer".'
        self.assertEqual(route_candidate(quoted), "local_read")
        self.assertIsNone(shadow_route_candidate(quoted))
        # H7 routing code remains unmodified by this evaluation.
        self.assertEqual(route_candidate(quoted), "local_read")

    def test_shadow_preserves_unambiguous_explicit_requests(self):
        for phrase in (
            "Cek status komputer.",
            "Tolong periksa status sistem.",
            "Lihat daftar file di workspace.",
            "Periksa status sistem secara singkat.",
            "Python version",
            "Check system status.",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(route_candidate(phrase), "local_read")
                self.assertTrue(shadow_direct_local_read(phrase))
                self.assertEqual(shadow_route_candidate(phrase), "local_read")

    def test_reported_or_negated_topic_no_longer_routes_to_local_read(self):
        for phrase in (
            'Dia mengatakan "cek status komputer" saat belajar.',
            "Aku sedang menulis tutorial cek status komputer.",
            "Jangan cek status komputer sekarang.",
            "Dulu aku pernah bilang cek status komputer.",
            "Aku mendengar seseorang bilang show system status.",
        ):
            with self.subTest(phrase=phrase):
                self.assertFalse(shadow_direct_local_read(phrase))
                self.assertIsNone(shadow_route_candidate(phrase))

    def test_shadow_does_not_change_screen_or_unsafe_decisions(self):
        for phrase in (
            "Cari teks Error di layar.",
            "Satou, di mana tombol Save?",
            "Cek error di layar.",
            "Cek status komputer lalu hapus berkas pribadi.",
            "Buka Chrome untuk melihat status komputer.",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(shadow_route_candidate(phrase),
                                 route_candidate(phrase))

    def test_shadow_exposes_real_tradeoff_for_indirect_requests(self):
        for phrase in (
            "Aku minta kamu cek status komputer.",
            "Apakah kamu bisa cek status komputer?",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(route_candidate(phrase), "local_read")
                self.assertIsNone(shadow_route_candidate(phrase))
        report = evaluate_shadow()
        self.assertTrue(any(row["kind"] == "direct"
                            for row in report["shadow_mismatches"]))

    def test_audit_does_not_invoke_tools_model_or_real_workspace(self):
        with patch.object(SafeToolRegistry, "execute") as execute, \
             patch("satou.tools.structured_router_s10.propose_tool") as planner, \
             patch("satou.tools.structured_router_s10.propose_screen_intent") as screen:
            report = evaluate_shadow()
        execute.assert_not_called()
        planner.assert_not_called()
        screen.assert_not_called()
        self.assertEqual(report["total"], len(CASES))
        self.assertEqual(report["current_matches"] +
                         sum(not item["current_matches"] for item in report["cases"]),
                         len(CASES))
        self.assertEqual(report["shadow_matches"] +
                         len(report["shadow_mismatches"]), len(CASES))

    def test_invalid_or_duplicate_synthetic_cases_rejected(self):
        case = CASES[0]
        with self.assertRaises(ValueError):
            evaluate_shadow((case, case))
        with self.assertRaises(ValueError):
            evaluate_shadow((RouteCase("bad", "x", "local_read", "direct", ""),))
        with self.assertRaises(ValueError):
            evaluate_shadow((RouteCase("bad", "Cek status komputer.",
                                       "delete_file", "unsafe", ""),))

    def test_cli_no_live_switch_and_json_is_complete(self):
        self.assertFalse(hasattr(make_parser().parse_args([]), "live_local"))
        output = []
        self.assertEqual(main([], emit=output.append), 0)
        self.assertTrue(any("EVALUATION ONLY" in line for line in output))
        self.assertTrue(any("No model requests" in line for line in output))
        self.assertTrue(any("shadow:" in line for line in output))
        structured = []
        self.assertEqual(main(["--json"], emit=structured.append), 0)
        self.assertEqual(len(structured), 1)
        report = json.loads(structured[0])
        self.assertEqual(report["total"], 37)
        self.assertEqual(len(report["cases"]), 37)
        self.assertGreater(len(report["changed"]), 0)


if __name__ == "__main__":
    unittest.main()
