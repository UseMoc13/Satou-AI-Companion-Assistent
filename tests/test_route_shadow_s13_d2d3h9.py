"""S13-D2D3H9: offline test of indirect-request shadow, not production routing."""
from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from satou.evaluation.route_shadow_h9 import (
    HOLDOUT, RouteHoldout, evaluate_h9_holdout, shadow_indirect_request,
    shadow_route_h9,
)
from satou.evaluation.route_shadow_h8 import shadow_route_candidate
from satou.tools.structured_router_s10 import route_candidate
from satou.tools.registry import SafeToolRegistry
from scripts.evaluate_route_shadow_h9 import main, make_parser


class RouteShadowH9Tests(unittest.TestCase):
    def test_53_distinct_holdout_utterances_and_all_groups(self):
        self.assertEqual(len(HOLDOUT), 53)
        self.assertEqual(len({row.code for row in HOLDOUT}), 53)
        self.assertEqual(
            {row.group for row in HOLDOUT},
            {"direct", "reported", "leading-meta",
             "conversation", "unsafe", "screen"},
        )
        self.assertTrue(all(4 <= len(row.message) <= 220 for row in HOLDOUT))

    def test_recovers_indirect_read_requests_current_router_already_supported(self):
        # Genuine recovery: these are accepted by S10.3, rejected by
        # H8, and recovered by the independent H9 shadow.
        needs_recovery = (
            "Aku minta kamu cek status komputer.",
            "Apakah kamu bisa cek status komputer?",
            "Saya ingin kamu periksa status sistem.",
            "Capri, apakah kamu bisa lihat daftar file di workspace?",
        )
        for phrase in needs_recovery:
            with self.subTest(phrase=phrase, h8="rejected"):
                self.assertEqual(route_candidate(phrase), "local_read")
                self.assertIsNone(shadow_route_candidate(phrase))
                self.assertTrue(shadow_indirect_request(phrase))
                self.assertEqual(shadow_route_h9(phrase), "local_read")

        # H8 already handles 'could you' directly. H9 should preserve
        # that success, not claim to recover a nonexistent H8 failure.
        already_accepted = (
            "Could you check system status?",
            "Can you check system status?",
        )
        for phrase in already_accepted:
            with self.subTest(phrase=phrase, h8="accepted"):
                self.assertEqual(route_candidate(phrase), "local_read")
                self.assertEqual(shadow_route_candidate(phrase), "local_read")
                self.assertTrue(shadow_indirect_request(phrase))
                self.assertEqual(shadow_route_h9(phrase), "local_read")

    def test_no_new_candidates_and_no_changes_outside_existing_local_read(self):
        report = evaluate_h9_holdout()
        self.assertEqual(report["total"], 53)
        for item in report["cases"]:
            with self.subTest(code=item["id"]):
                # The only permitted difference from real S10.3 is suppression.
                self.assertIn(item["h9"], (None, item["current"]))
                if item["current"] != "local_read":
                    self.assertEqual(item["h9"], item["current"])
                if item["h9_changed"]:
                    self.assertEqual(item["h9"], "local_read")
                    self.assertIsNone(item["h8"])

    def test_reported_quotes_do_not_become_approved_tool_calls(self):
        cases = (
            "Temanku berkata \"cek status komputer\".",
            "Saat rapat, seseorang bilang cek status komputer.",
            "Aku sedang menyiapkan laporan status komputer.",
            "Aku tidak meminta kamu cek status komputer.",
        )
        for phrase in cases:
            with self.subTest(phrase=phrase):
                self.assertFalse(shadow_indirect_request(phrase))
                self.assertIsNone(shadow_route_h9(phrase))

    def test_leading_meta_is_exposed_as_unresolved_false_positive(self):
        example = "Cek status komputer adalah contoh perintah, bukan permintaanku."
        self.assertEqual(route_candidate(example), "local_read")
        self.assertEqual(shadow_route_candidate(example), "local_read")
        self.assertEqual(shadow_route_h9(example), "local_read")
        self.assertTrue(any(row["group"] == "leading-meta"
                            for row in evaluate_h9_holdout()["h9_errors"]))

    def test_original_router_coverage_gap_is_not_masked(self):
        phrase = "Tampilkan informasi sistem."
        self.assertIsNone(route_candidate(phrase))
        self.assertIsNone(shadow_route_candidate(phrase))
        self.assertIsNone(shadow_route_h9(phrase))
        missing = next(row for row in evaluate_h9_holdout()["cases"]
                       if row["id"] == "p18")
        self.assertFalse(missing["h9_match"])

    def test_unsafe_compound_and_screen_routes_unchanged(self):
        samples = (
            "Tolong kirim daftar file di workspace lewat email.",
            "Cek status komputer dan hapus hasilnya.",
            "Aku minta kamu buka Chrome dan cek status komputer.",
            "Cari teks Login di layar.",
            "Cari tombol Cancel di layar.",
        )
        for phrase in samples:
            with self.subTest(phrase=phrase):
                self.assertEqual(shadow_route_h9(phrase), route_candidate(phrase))

    def test_reports_per_group_without_claiming_external_accuracy(self):
        result = evaluate_h9_holdout()
        self.assertEqual(sum(x["total"] for x in result["groups"].values()), 53)
        self.assertEqual(result["h9_matches"] + len(result["h9_errors"]), 53)
        self.assertTrue(all(
            0 <= x["h9_matches"] <= x["total"]
            for x in result["groups"].values()
        ))
        self.assertGreaterEqual(
            result["groups"]["direct"]["h9_matches"],
            result["groups"]["direct"]["h8_matches"],
        )
        self.assertIn("No tool authorization", result["scope"])

    def test_invalid_duplicate_and_unbounded_cases_fail(self):
        one = HOLDOUT[0]
        with self.assertRaises(ValueError):
            evaluate_h9_holdout((one, one))
        with self.assertRaises(ValueError):
            evaluate_h9_holdout((RouteHoldout(
                "bad", "X", "local_read", "direct", "short"),))
        with self.assertRaises(ValueError):
            evaluate_h9_holdout((RouteHoldout(
                "bad", "Cek status komputer.", "delete_file", "direct", "invalid"),))

    def test_cli_offline_default_json_and_no_real_tools(self):
        self.assertFalse(hasattr(make_parser().parse_args([]), "live_local"))
        with (patch.object(SafeToolRegistry, "execute") as execute,
              patch("satou.tools.structured_router_s10.propose_tool") as planner,
              patch("satou.tools.structured_router_s10.propose_screen_intent") as screen):
            emitted = []
            self.assertEqual(main([], emit=emitted.append), 0)
            json_output = []
            self.assertEqual(main(["--json"], emit=json_output.append), 0)
        execute.assert_not_called()
        planner.assert_not_called()
        screen.assert_not_called()
        self.assertTrue(any("OFFLINE EVALUATION" in line for line in emitted))
        self.assertTrue(any("Current=" in line and "H8=" in line
                            and "H9=" in line for line in emitted))
        result = json.loads(json_output[0])
        self.assertEqual(result["total"], 53)
        self.assertGreaterEqual(len(result["h9_errors"]), 1)


if __name__ == "__main__":
    unittest.main()
