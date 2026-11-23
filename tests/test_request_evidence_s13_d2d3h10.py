"""S13-D2D3H10: synthetic tri-state evidence and no-tool invariants."""
from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from satou.evaluation.route_evidence_h10 import (
    REVIEW_CASES, ReviewCase, evaluate_evidence_review,
    evaluate_h9_risk_reference, evaluate_request_evidence,
)
from satou.evaluation.route_shadow_h9 import shadow_route_h9
from satou.tools.registry import SafeToolRegistry
from satou.tools.structured_router_s10 import route_candidate
from scripts.evaluate_request_evidence_h10 import main, make_parser


class RequestEvidenceH10Tests(unittest.TestCase):
    def test_fresh_corpus_is_bounded_and_balanced(self):
        self.assertEqual(len(REVIEW_CASES), 35)
        self.assertEqual(len({row.code for row in REVIEW_CASES}), 35)
        self.assertEqual(
            {case.group for case in REVIEW_CASES},
            {"clear_read", "command_mention", "reported",
             "ambiguous", "unsafe", "screen"},
        )
        self.assertTrue(all(4 <= len(c.text) <= 220 for c in REVIEW_CASES))

    def test_metalinguistic_imperatives_abstain_instead_of_proposing(self):
        phrases = (
            "Cek status komputer adalah contoh perintah, bukan permintaanku.",
            "Aku minta kamu cek status komputer adalah kalimat di buku.",
            "Apakah kamu bisa cek status komputer adalah contoh pertanyaan.",
            "Periksa status komputer adalah contoh, bukan permintaan.",
        )
        for text in phrases:
            with self.subTest(text=text):
                self.assertEqual(route_candidate(text), "local_read")
                outcome = evaluate_request_evidence(text)
                self.assertEqual(outcome.status, "abstain")
                self.assertIsNone(outcome.route)
                self.assertEqual(outcome.reason, "request_mention_conflict")
                self.assertIn("metalinguistic_content", outcome.evidence)

    def test_preserves_direct_and_indirect_read_candidates(self):
        for text in (
            "Cek status komputer.",
            "Aku minta kamu cek status komputer.",
            "Apakah kamu bisa cek status komputer?",
            "Tolong lihat daftar file di workspace.",
        ):
            with self.subTest(text=text):
                self.assertEqual(route_candidate(text), "local_read")
                outcome = evaluate_request_evidence(text)
                self.assertEqual(outcome.status, "candidate")
                self.assertEqual(outcome.route, "local_read")

    def test_unrecognized_explicit_read_stays_unrouted_and_abstains(self):
        result = evaluate_request_evidence("Tampilkan informasi sistem.")
        self.assertIsNone(result.baseline)
        self.assertIsNone(result.route)
        self.assertEqual(result.status, "abstain")
        self.assertEqual(result.reason, "coverage_gap_needs_review")

    def test_reported_quote_abstains_without_creating_tool_call(self):
        text = 'Temanku berkata "cek status komputer".'
        self.assertEqual(route_candidate(text), "local_read")
        outcome = evaluate_request_evidence(text)
        self.assertEqual(outcome.status, "abstain")
        self.assertIsNone(outcome.route)
        self.assertIn("reported_or_mentioned", outcome.evidence)

    def test_screen_and_out_of_scope_routes_are_not_changed(self):
        for text in (
            "Cari teks Save di layar.",
            "Satou, di mana tombol Save?",
            "Cek status komputer dan hapus semuanya.",
            "Jelaskan apa itu status komputer.",
        ):
            with self.subTest(text=text):
                current = route_candidate(text)
                result = evaluate_request_evidence(text)
                self.assertEqual(result.baseline, current)
                if current not in (None, "local_read"):
                    self.assertEqual(result.status, "candidate")
                    self.assertEqual(result.route, current)
                else:
                    self.assertIsNone(result.route)

    def test_no_candidate_is_added_outside_baseline(self):
        report = evaluate_evidence_review()
        for item in report["cases"]:
            if item["candidate_route"] is not None:
                self.assertEqual(item["candidate_route"], item["baseline"])
        self.assertEqual(report["total"], len(REVIEW_CASES))
        self.assertEqual(report["matches"] + len(report["mismatches"]),
                         len(REVIEW_CASES))
        self.assertEqual(sum(group["total"] for group in report["groups"].values()),
                         len(REVIEW_CASES))

    def test_classifier_does_not_call_model_registry_or_modify_real_route(self):
        original = route_candidate("Cek status komputer.")
        with (patch.object(SafeToolRegistry, "execute") as execute,
              patch("satou.tools.structured_router_s10.propose_tool") as planner,
              patch("satou.tools.structured_router_s10.propose_screen_intent") as screen):
            report = evaluate_evidence_review()
        execute.assert_not_called()
        planner.assert_not_called()
        screen.assert_not_called()
        self.assertEqual(route_candidate("Cek status komputer."), original)
        self.assertTrue(report["warning"].startswith("Synthetic provisional"))

    def test_invalid_review_cases_are_rejected(self):
        case = REVIEW_CASES[0]
        with self.assertRaises(ValueError):
            evaluate_evidence_review((case, case))
        with self.assertRaises(ValueError):
            evaluate_evidence_review((ReviewCase(
                "bad", "X", "candidate", "clear_read", "short"),))
        with self.assertRaises(ValueError):
            evaluate_evidence_review((ReviewCase(
                "bad", "Cek status komputer.", "execute", "clear_read", "invalid"),))

    def test_cli_offline_json_and_all_cases(self):
        self.assertFalse(hasattr(make_parser().parse_args([]), "live_local"))
        output = []
        self.assertEqual(main([], emit=output.append), 0)
        self.assertTrue(any("OFFLINE, EVALUATION ONLY" in line for line in output))
        self.assertTrue(any("Candidate is NOT" in line for line in output))
        self.assertTrue(any("production router remains untouched" in line
                            for line in output))
        as_json = []
        self.assertEqual(main(["--json"], emit=as_json.append), 0)
        self.assertEqual(len(as_json), 1)
        report = json.loads(as_json[0])
        self.assertEqual(report["total"], 35)
        self.assertEqual(len(report["cases"]), 35)
        all_lines = []
        self.assertEqual(main(["--all"], emit=all_lines.append), 0)
        self.assertTrue(any("d01 [clear_read]" in line for line in all_lines))


    def test_retrospective_h9_counts_honestly_track_candidate_vs_abstain(self):
        review = evaluate_h9_risk_reference()
        self.assertEqual(review["total"], 53)
        counts = review["counts"]
        self.assertEqual(counts["legitimate_candidates"] +
                         counts["nonrequest_cases"], 53)
        self.assertEqual(counts["legitimate_retained"] +
                         counts["legitimate_abstained"], counts["legitimate_candidates"])
        self.assertEqual(counts["unwanted_candidates"] +
                         counts["nonrequests_abstained"] +
                         counts["nonrequests_no_route"], counts["nonrequest_cases"])
        self.assertTrue(review["warning"].startswith("Reuse of H9"))
        output = []
        self.assertEqual(main(["--prior-h9"], emit=output.append), 0)
        self.assertTrue(any("PRIOR H9 reference only" in line for line in output))
        as_json = []
        self.assertEqual(main(["--prior-h9", "--json"], emit=as_json.append), 0)
        self.assertEqual(json.loads(as_json[0])["prior_h9"]["total"], 53)


if __name__ == "__main__":
    unittest.main()
