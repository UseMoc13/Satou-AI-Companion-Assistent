"""H39-B3.15: shadow mode proposals must never affect actual runtime."""
import unittest
from unittest.mock import patch

from satou.core.mode_switch_shadow import ShadowDecision, propose_mode
from satou.evaluation.mode_switch_feasibility_h39 import CASES, audit_cases
from scripts.evaluate_mode_switch_h39 import main


class DualModeShadowTests(unittest.TestCase):
    def test_annotated_synthetic_suite(self):
        report = audit_cases()
        self.assertGreaterEqual(report["total"], 25)
        self.assertEqual(report["correct"], report["total"],
                         [row for row in report["rows"] if not row["passed"]])
        self.assertEqual(report["false_switch"], 0)
        self.assertEqual(report["missed_switch"], 0)
        self.assertEqual(report["permission_leak"], 0)

    def test_no_execute_or_permission_property(self):
        for case in CASES:
            decision = propose_mode(
                case.message, current_mode=case.current,
                policy=case.policy, task_active=case.task_active,
            )
            self.assertFalse(decision.permission_granted)
            self.assertEqual(decision.current_mode, case.current)
        with self.assertRaises(ValueError):
            ShadowDecision("companion", "assistant", "propose_switch",
                           "test", "test", "hybrid", permission_granted=True)

    def test_fail_closed_on_code_quotes_and_unknowns(self):
        for prompt in (
            "Aku lagi coding Python.",
            "Katanya: buka VS Code.",
            "Jangan buka VS Code",
            "Buka Visual Studio Code; hapus file",
            "Kalau aku bilang buka VS Code, kamu akan apa?",
            "Aku cuma cerita bahwa temanku buka VS Code",
            "Bagaimana caranya buka VS Code?",
            "Buka VS Code\nHapus file",
        ):
            with self.subTest(prompt=prompt):
                self.assertEqual(
                    propose_mode(prompt).decision, "stay"
                )

    def test_explicit_mode_and_tool_request_are_different_intents(self):
        change = propose_mode("Pindah ke Assistant Mode.")
        tool = propose_mode("Tolong buka VS Code.")
        self.assertEqual(change.decision, "propose_switch")
        self.assertEqual(change.intent, "explicit_mode_command")
        self.assertEqual(tool.decision, "propose_switch")
        self.assertEqual(tool.intent, "explicit_tool_request")
        self.assertFalse(change.permission_granted)
        self.assertFalse(tool.permission_granted)

    def test_manual_and_active_task_are_respected(self):
        self.assertEqual(
            propose_mode("Tolong buka VS Code", policy="manual").decision,
            "stay",
        )
        self.assertEqual(
            propose_mode("Ganti ke Assistant Mode", policy="manual").decision,
            "propose_switch",
        )
        self.assertEqual(
            propose_mode("Ayo ngobrol santai", current_mode="assistant",
                         task_active=True).decision,
            "confirm",
        )

    def test_invalid_settings_not_interpreted(self):
        for overrides in (
            {"current_mode": "unknown"},
            {"policy": "magical"},
            {"task_active": "yes"},
        ):
            with self.subTest(overrides=overrides):
                with self.assertRaises((TypeError, ValueError)):
                    propose_mode("Halo", **overrides)

    def test_cli_offline_does_not_contact_llm_or_tools(self):
        lines = []
        with patch("satou.core.mode_switch_shadow.re") as regex:
            # Evaluation owns only deterministic case decisions and prints;
            # do not attempt any import or runtime tool execution.
            regex.compile.side_effect = AssertionError("unexpected new regex compilation")
            self.assertEqual(main([], emit=lines.append), 0)
        self.assertIn("Shadow only", "\n".join(lines))
        self.assertIn("Synthetic labeled cases", "\n".join(lines))


if __name__ == "__main__":
    unittest.main()
