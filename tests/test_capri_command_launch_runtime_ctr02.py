"""CTR-02D3C: narrow registered-app one-shot launch adapter tests."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from satou.tools.capri_command_approval_ctr02 import issue_approval
from satou.tools.capri_command_permission_ctr02 import ValidatedScope
from satou.tools.capri_command_policy_ctr02 import policy_for
from satou.tools.capri_command_launch_runtime_ctr02 import (
    dispatch_registered_launch,
    prepare_registered_launch,
)


class CapriCommandLaunchRuntimeCtr02Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.request_id = "chat-ctr02d3c-001"
        self.scope = ValidatedScope("registered_app", "app:calculator", True)
        self.command = prepare_registered_launch(
            "Capri, buka kalkulator",
            source="text",
            request_id=self.request_id,
        )
        self.assertIsNotNone(self.command)
        self.now = 50_000.0

    def tearDown(self):
        self.temp.cleanup()

    def handle(self):
        return issue_approval(
            tool_id="agent_desktop_launch",
            request_id=self.request_id,
            scope=self.scope,
            confirmed=True,
            root=self.root,
            ttl_seconds=30,
        )

    def test_only_explicit_capri_single_builtin_launch_is_prepared(self):
        self.assertEqual(self.command.app_name, "calculator")
        self.assertEqual(self.command.scope, self.scope)
        self.assertIsNone(prepare_registered_launch(
            "buka kalkulator", source="text", request_id=self.request_id,
        ))
        self.assertIsNone(prepare_registered_launch(
            "Capri, buka kalkulator lalu buka paint",
            source="text", request_id=self.request_id,
        ))
        self.assertIsNone(prepare_registered_launch(
            "Capri, buka browser",
            source="text", request_id=self.request_id,
        ))
        self.assertIsNone(prepare_registered_launch(
            "Capri, screenshot kalkulator",
            source="text", request_id=self.request_id,
        ))

    def test_launch_policy_is_one_shot_and_registered_app_scoped(self):
        policy = policy_for("agent_desktop_launch")
        self.assertEqual(policy.approval_mode, "one_shot")
        self.assertEqual(policy.scope_kind, "registered_app")

    def test_missing_approval_handle_never_dispatches(self):
        calls = []
        outcome = dispatch_registered_launch(
            self.command,
            request_id=self.request_id,
            source="text",
            approval_handle=None,
            settings_provider=lambda: object(),
            root=self.root,
        )
        self.assertEqual(outcome.status, "denied")
        self.assertEqual(outcome.reason, "approval_handle_required")

    def test_wrong_app_scope_cannot_use_calculator_approval(self):
        handle = self.handle()
        other = type(self.command)(
            intent=self.command.intent,
            scope=ValidatedScope("registered_app", "app:notepad", True),
            app_name="notepad",
        )
        with patch("satou.tools.capri_local_tool_consent_h36c7b.live_preferences",
                   return_value={}):
            outcome = dispatch_registered_launch(
                other,
                request_id=self.request_id,
                source="text",
                approval_handle=handle,
                settings_provider=lambda: object(),
                root=self.root,
            )
        self.assertEqual(outcome.status, "denied")
        self.assertEqual(outcome.reason, "approval_invalid_expired_or_replayed")

    def test_revoked_grant_after_approval_blocks_dispatch(self):
        handle = self.handle()
        settings = SimpleNamespace()
        with patch("satou.tools.capri_local_tool_consent_h36c7b.live_preferences",
                   return_value={"SATOU_CAPRI_LOCAL_TOOL_MODE": "auto",
                                 "SATOU_CAPRI_LOCAL_TOOL_TERMS": "h36-c7b-v1"}), patch(
            "satou.tools.capri_local_tool_consent_h36c7b.mode",
            return_value="auto",
        ), patch(
            "satou.tools.capri_local_tool_consent_h36c7b.granted",
            return_value=True,
        ), patch(
            "satou.tools.capri_local_tool_consent_h36c7b.command_granted",
            return_value=False,
        ), patch(
            "satou.tools.capri_local_tool_consent_h36c7b.execute",
        ) as execute:
            outcome = dispatch_registered_launch(
                self.command,
                request_id=self.request_id,
                source="text",
                approval_handle=handle,
                settings_provider=lambda: settings,
                root=self.root,
            )
        self.assertEqual(outcome.status, "denied")
        self.assertEqual(outcome.reason,
                         "permission_denied:command_grant_missing_or_mismatched")
        execute.assert_not_called()

    def test_exact_approval_and_live_grants_reach_existing_executor(self):
        handle = self.handle()
        settings = SimpleNamespace()
        policy = policy_for("agent_desktop_launch")
        with patch("satou.tools.capri_local_tool_consent_h36c7b.live_preferences",
                   return_value={"SATOU_CAPRI_LOCAL_TOOL_MODE": "auto",
                                 "SATOU_CAPRI_LOCAL_TOOL_TERMS": "h36-c7b-v1"}), patch(
            "satou.tools.capri_local_tool_consent_h36c7b.mode",
            return_value="auto",
        ), patch(
            "satou.tools.capri_local_tool_consent_h36c7b.granted",
            return_value=True,
        ), patch(
            "satou.tools.capri_local_tool_consent_h36c7b.command_granted",
            return_value=True,
        ), patch(
            "satou.tools.capri_local_tool_consent_h36c7b.execute",
            return_value={"ok": True, "reason": "verified"},
        ) as execute:
            outcome = dispatch_registered_launch(
                self.command,
                request_id=self.request_id,
                source="text",
                approval_handle=handle,
                settings_provider=lambda: settings,
                root=self.root,
            )
        self.assertEqual(outcome.status, "dispatched")
        execute.assert_called_once()
        self.assertEqual(execute.call_args.args[:2], (settings, "agent_desktop_launch"))
        self.assertEqual(execute.call_args.kwargs["intent"], self.command.intent)

    def test_replayed_handle_is_rejected(self):
        handle = self.handle()
        settings = SimpleNamespace()
        live = {"SATOU_CAPRI_LOCAL_TOOL_MODE": "auto",
                "SATOU_CAPRI_LOCAL_TOOL_TERMS": "h36-c7b-v1"}
        common = patch.multiple(
            "satou.tools.capri_local_tool_consent_h36c7b",
            live_preferences=lambda root: live,
            mode=lambda settings, root=None: "auto",
            granted=lambda settings, tool, root=None: True,
            command_granted=lambda settings, tool, root=None: True,
        )
        with common, patch(
            "satou.tools.capri_local_tool_consent_h36c7b.execute",
            return_value={"ok": True, "reason": "verified"},
        ) as execute:
            first = dispatch_registered_launch(
                self.command, request_id=self.request_id, source="text",
                approval_handle=handle, settings_provider=lambda: settings,
                root=self.root,
            )
            second = dispatch_registered_launch(
                self.command, request_id=self.request_id, source="text",
                approval_handle=handle, settings_provider=lambda: settings,
                root=self.root,
            )
        self.assertEqual(first.status, "dispatched")
        self.assertEqual(second.reason, "approval_invalid_expired_or_replayed")
        self.assertEqual(execute.call_count, 1)


if __name__ == "__main__":
    unittest.main()
