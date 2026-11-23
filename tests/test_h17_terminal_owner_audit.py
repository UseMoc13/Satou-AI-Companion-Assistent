"""H17: verify 24-case owner-thread review report is fully mocked."""
from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from satou.tools.registry import SafeToolRegistry
from scripts.audit_terminal_owner_h17 import (
    evaluate_matrix, main, make_parser,
)


class H17TerminalAuditTests(unittest.TestCase):
    def test_matrix_has_all_24_outcomes_and_no_unexpected_execution(self):
        report = evaluate_matrix()
        self.assertEqual(report["total"], 24)
        self.assertEqual(report["matched"], 24)
        self.assertEqual(report["fictional_single_use"], 1)
        self.assertTrue(report["all_unapproved_unexecuted"])
        self.assertEqual(report["mismatches"], [])

    def test_ids_and_one_use_success_are_unique(self):
        rows = evaluate_matrix()["cases"]
        self.assertEqual(len({x["id"] for x in rows}), 24)
        accepted = [x for x in rows if x["observed_once"]]
        self.assertEqual([x["id"] for x in accepted], ["response:'YA'"])

    def test_wrong_thread_expiry_cancel_and_replay_are_rejected(self):
        data = {r["id"]: r for r in evaluate_matrix()["cases"]}
        for case in ("wrong-thread", "expired", "cancel", "replay",
                     "changed-request", "wrong-session", "close-session",
                     "quoted-request"):
            with self.subTest(case=case):
                self.assertFalse(data[case]["observed_once"])

    def test_full_matrix_does_not_execute_registry_or_contact_model(self):
        with (patch.object(SafeToolRegistry, "execute") as execute,
              patch("satou.tools.structured_router_s10.propose_tool") as planner):
            report = evaluate_matrix()
        execute.assert_not_called()
        planner.assert_not_called()
        self.assertTrue(report["all_unapproved_unexecuted"])

    def test_json_output_and_all_flag_explain_untrusted_source(self):
        self.assertFalse(hasattr(make_parser().parse_args([]), "live"))
        result = []
        self.assertEqual(main(["--json"], emit=result.append), 0)
        data = json.loads(result[0])
        self.assertIn("NOT trusted identity", data["scope"])
        self.assertEqual(data["total"], 24)
        details = []
        self.assertEqual(main(["--all"], emit=details.append), 0)
        self.assertTrue(any("terminal:EOFError" in x for x in details))
        self.assertTrue(any("NO real terminal" in x for x in details))


if __name__ == "__main__":
    unittest.main()
