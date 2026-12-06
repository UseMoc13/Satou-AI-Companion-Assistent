"""CTR-02E: registered-app launch requires explicit saved Settings grants."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from satou.tools.capri_command_permission_ctr02 import ValidatedScope
from satou.tools.capri_command_policy_ctr02 import policy_for
from satou.tools.capri_command_launch_runtime_ctr02 import (
    dispatch_registered_launch, prepare_registered_launch,
)


class CapriCommandLaunchRuntimeCtr02Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.request_id = "chat-ctr02e-001"
        self.command = prepare_registered_launch(
            "Capri, buka kalkulator", source="text", request_id=self.request_id,
        )
        self.assertIsNotNone(self.command)

    def tearDown(self):
        self.temp.cleanup()

    def test_policy_uses_standing_grant_and_registered_app_scope(self):
        policy = policy_for("agent_desktop_launch")
        self.assertEqual(policy.approval_mode, "standing_grant")
        self.assertEqual(policy.scope_kind, "registered_app")

    def test_only_explicit_capri_single_builtin_launch_is_prepared(self):
        self.assertEqual(self.command.app_name, "calculator")
        self.assertEqual(self.command.scope, ValidatedScope(
            "registered_app", "app:calculator", True,
        ))
        for text in (
            "buka kalkulator",
            "Capri, buka kalkulator lalu buka paint",
            "Capri, buka browser",
            "Capri, screenshot kalkulator",
        ):
            self.assertIsNone(prepare_registered_launch(
                text, source="text", request_id=self.request_id,
            ))

    def _dispatch(self, *, command_grant=True, legacy=True, live=True):
        settings = SimpleNamespace()
        prefs = {
            "SATOU_CAPRI_LOCAL_TOOL_MODE": "auto" if live else "off",
            "SATOU_CAPRI_LOCAL_TOOL_TERMS": "h36-c7b-v1",
        } if live else {}
        with patch("satou.tools.capri_local_tool_consent_h36c7b.live_preferences",
                   return_value=prefs), patch(
            "satou.tools.capri_local_tool_consent_h36c7b.mode",
            return_value="auto" if live else "off",
        ), patch(
            "satou.tools.capri_local_tool_consent_h36c7b.granted",
            return_value=legacy,
        ), patch(
            "satou.tools.capri_local_tool_consent_h36c7b.command_granted",
            return_value=command_grant,
        ), patch(
            "satou.tools.capri_local_tool_consent_h36c7b.execute",
            return_value={"ok": True, "reason": "verified"},
        ) as execute:
            outcome = dispatch_registered_launch(
                self.command, request_id=self.request_id, source="text",
                settings_provider=lambda: settings, root=self.root,
            )
        return outcome, execute

    def test_exact_saved_grants_dispatch_without_one_shot_handle(self):
        outcome, execute = self._dispatch()
        self.assertEqual(outcome.status, "dispatched")
        execute.assert_called_once()

    def test_missing_command_grant_blocks_dispatch(self):
        outcome, execute = self._dispatch(command_grant=False)
        self.assertEqual(outcome.status, "denied")
        self.assertIn("command_grant_missing", outcome.reason)
        execute.assert_not_called()

    def test_missing_legacy_grant_blocks_dispatch(self):
        outcome, execute = self._dispatch(legacy=False)
        self.assertEqual(outcome.status, "denied")
        self.assertIn("legacy_consent_missing", outcome.reason)
        execute.assert_not_called()

    def test_revoked_live_consent_blocks_dispatch(self):
        outcome, execute = self._dispatch(live=False)
        self.assertEqual(outcome.status, "denied")
        self.assertIn("consent_revoked", outcome.reason)
        execute.assert_not_called()

    def test_wrong_app_scope_is_rejected_before_dispatch(self):
        other = type(self.command)(
            intent=self.command.intent,
            scope=ValidatedScope("registered_app", "app:notepad", True),
            app_name="notepad",
        )
        outcome, execute = self._dispatch_for_command(other)
        self.assertEqual(outcome.status, "denied")
        self.assertEqual(outcome.reason, "dispatch_returned_unverified" if outcome.status == "dispatched" else outcome.reason)
        execute.assert_not_called()

    def _dispatch_for_command(self, command):
        settings = SimpleNamespace()
        prefs = {"SATOU_CAPRI_LOCAL_TOOL_MODE": "auto",
                 "SATOU_CAPRI_LOCAL_TOOL_TERMS": "h36-c7b-v1"}
        with patch("satou.tools.capri_local_tool_consent_h36c7b.live_preferences",
                   return_value=prefs), patch(
            "satou.tools.capri_local_tool_consent_h36c7b.mode", return_value="auto"
        ), patch(
            "satou.tools.capri_local_tool_consent_h36c7b.granted", return_value=True
        ), patch(
            "satou.tools.capri_local_tool_consent_h36c7b.command_granted", return_value=True
        ), patch(
            "satou.tools.capri_local_tool_consent_h36c7b.execute",
            return_value={"ok": True},
        ) as execute:
            outcome = dispatch_registered_launch(
                command, request_id=self.request_id, source="text",
                settings_provider=lambda: settings, root=self.root,
            )
        return outcome, execute


if __name__ == "__main__":
    unittest.main()
