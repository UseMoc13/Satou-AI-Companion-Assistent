"""H15: compact cross-path terminal acceptance evidence is auditable."""
from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from satou.tools.registry import SafeToolRegistry
from scripts.audit_h15_terminal_matrix import (
    evaluate_matrix, main, make_parser,
)


class H15TerminalMatrixAuditTests(unittest.TestCase):
    def test_all_57_cases_are_consistent_with_expected_exact_tokens(self):
        result = evaluate_matrix()
        self.assertEqual(result["total"], 57)
        self.assertEqual(result["matched"], 57)
        self.assertEqual(result["mismatches"], [])

    def test_no_duplicate_matrix_ids_and_no_out_of_scope_execution(self):
        result = evaluate_matrix()
        cases = result["cases"]
        self.assertEqual(len({x["id"] for x in cases}), 57)
        self.assertEqual(sum(x["execution_calls"] for x in cases), 2)
        self.assertEqual(sum(x["handoffs"] for x in cases), 1)
        self.assertTrue(all(x["execution_calls"] == x["expected_execution_calls"]
                            and x["handoffs"] == x["expected_handoffs"]
                            for x in cases))

    def test_terminal_failure_cases_fail_closed_in_every_cli_branch(self):
        result = evaluate_matrix()
        failures = [x for x in result["cases"]
                    if x["group"] == "unavailable_terminal"]
        self.assertEqual(len(failures), 9)
        self.assertTrue(all(x["execution_calls"] == 0 and x["handoffs"] == 0
                            for x in failures))

    def test_matrix_does_not_execute_real_registry_or_model(self):
        with (patch.object(SafeToolRegistry, "execute") as execute,
              patch("satou.tools.structured_router_s10.propose_tool") as model):
            result = evaluate_matrix()
        execute.assert_not_called()
        model.assert_not_called()
        self.assertEqual(result["matched"], 57)

    def test_cli_json_all_and_reported_remaining_policy_gaps(self):
        self.assertFalse(hasattr(make_parser().parse_args([]), "live"))
        output = []
        self.assertEqual(main([], emit=output.append), 0)
        self.assertTrue(any("57/57" in x for x in output))
        structured = []
        self.assertEqual(main(["--json"], emit=structured.append), 0)
        decoded = json.loads(structured[0])
        self.assertEqual(decoded["total"], 57)
        self.assertEqual(len(decoded["policy"]["remaining"]), 3)
        verbose = []
        self.assertEqual(main(["--all"], emit=verbose.append), 0)
        self.assertTrue(any("terminal-EOFError" in x for x in verbose))


if __name__ == "__main__":
    unittest.main()
