"""H16: independent synthetic file-name provenance batch report checks."""
from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from satou.tools.registry import SafeToolRegistry
from scripts.audit_h16_file_provenance import evaluate_matrix, main, make_parser


class H16FilePathMatrixTests(unittest.TestCase):
    def test_120_balanced_synthetic_examples_have_expected_outcomes(self):
        report = evaluate_matrix()
        self.assertEqual(report["total"], 120)
        self.assertEqual(report["matches"], 120)
        self.assertEqual(report["expected_allowed"], 60)
        self.assertEqual(report["actual_allowed"], 60)
        self.assertEqual(report["unexpected_allowed"], [])
        self.assertEqual(report["unexpected_blocked"], [])

    def test_all_example_ids_are_unique_and_have_specific_reasons(self):
        rows = evaluate_matrix()["cases"]
        self.assertEqual(len({r["id"] for r in rows}), 120)
        self.assertTrue(all(r["reason"] for r in rows))
        self.assertEqual(sum(r["type"] == "explicit_read" for r in rows), 60)
        self.assertEqual(sum(r["type"] == "not_actionable" for r in rows), 60)

    def test_audit_never_reads_real_workspace_or_calls_tools(self):
        with (patch.object(SafeToolRegistry, "execute") as execute,
              patch("satou.tools.structured_router_s10.propose_tool") as planner):
            report = evaluate_matrix()
        execute.assert_not_called()
        planner.assert_not_called()
        self.assertEqual(report["matches"], 120)

    def test_json_and_verbose_output_are_structured(self):
        output = []
        self.assertEqual(main(["--json"], emit=output.append), 0)
        report = json.loads(output[0])
        self.assertEqual(report["total"], 120)
        displayed = []
        self.assertEqual(main(["--all"], emit=displayed.append), 0)
        self.assertTrue(any("allowed-notes.txt-" in x for x in displayed))
        self.assertFalse(hasattr(make_parser().parse_args([]), "live"))

    def test_report_explicitly_excludes_production_consent_claims(self):
        report = evaluate_matrix()
        self.assertIn("Synthetic provisional", report["warning"])
        self.assertIn("No real file read", report["warning"])


if __name__ == "__main__":
    unittest.main()
