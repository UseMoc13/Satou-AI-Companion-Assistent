"""H14 batch E: re-run historical synthetic H7-H13 evaluations together.

The fixed fictional corpora may contain known mismatches. Those are
findings, not test failures. No human consent or tool execution.
"""
from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from satou.tools.registry import SafeToolRegistry
from scripts.audit_h14_historical_context import (
    evaluate_history, main, make_parser,
)


class H14HistoricalDeepAuditTests(unittest.TestCase):
    def test_all_seven_frozen_audits_are_reported_without_score_laundering(self):
        report = evaluate_history()
        self.assertEqual(len(report["reviews"]), 7)
        self.assertTrue(all(
            0 <= item["matched"] <= item["total"]
            for item in report["reviews"]
        ))
        self.assertIn("NOT out-of-sample accuracy", report["warning"])
        self.assertGreaterEqual(len(report["needs_review"]), 1)

    def test_inherited_expected_corpus_sizes_are_preserved(self):
        report = evaluate_history()
        by_name = {x["name"]: x["total"] for x in report["reviews"]}
        self.assertEqual(by_name["H8 conservative shadow"], 37)
        self.assertEqual(by_name["H9 indirect-request shadow"], 53)
        self.assertEqual(by_name["H10 tri-state evidence"], 35)
        self.assertEqual(by_name["H11 fictional trace protocol"], 18)
        self.assertEqual(by_name["H12 typed trace protocol"], 16)
        self.assertEqual(by_name["H13 session consent protocol"], 13)

    def test_h11_to_h13_proposal_and_consent_never_authorize(self):
        report = evaluate_history()
        self.assertTrue(report["h11_typed_review"]["all_unauthorized_unexecuted"])
        self.assertTrue(report["protocol_invariants"]["h12_all_unauthorized"])
        self.assertTrue(report["protocol_invariants"]["h13_all_unapproved_unexecuted"])

    def test_history_does_not_call_models_or_real_tools(self):
        with (patch.object(SafeToolRegistry, "execute") as execute,
              patch("satou.tools.structured_router_s10.propose_tool") as planner,
              patch("satou.tools.structured_router_s10.propose_screen_intent") as screen):
            data = evaluate_history()
        execute.assert_not_called()
        planner.assert_not_called()
        screen.assert_not_called()
        self.assertEqual(data["h11_typed_review"]["total"], 35)

    def test_json_and_human_output_are_compact_and_consistent(self):
        self.assertFalse(hasattr(make_parser().parse_args([]), "live_local"))
        data = []
        self.assertEqual(main(["--json"], emit=data.append), 0)
        parsed = json.loads(data[0])
        self.assertEqual(len(parsed["reviews"]), 7)
        summary = []
        self.assertEqual(main([], emit=summary.append), 0)
        self.assertTrue(any("Historical H7" in x for x in summary))
        self.assertTrue(any("do NOT add" in x for x in summary))


if __name__ == "__main__":
    unittest.main()
