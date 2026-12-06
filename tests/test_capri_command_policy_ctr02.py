"""CTR-02C1 per-command policy catalog tests."""
import unittest

from satou.tools.capri_command_policy_ctr02 import (
    CATALOG, POLICY_VERSION, TEXT_SOURCES, check_source, policy_for,
)
from satou.tools.agent_desktop_suite_catalog_h36 import SPECS, request


class CapriCommandPolicyCtr02Tests(unittest.TestCase):
    def test_catalog_covers_every_registered_suite_tool(self):
        self.assertTrue(set(SPECS).issubset(CATALOG))
        for tool_id in SPECS:
            with self.subTest(tool_id=tool_id):
                policy = policy_for(tool_id)
                self.assertIsNotNone(policy)
                self.assertEqual(policy.tool_id, tool_id)
                self.assertEqual(policy.command_grant_version, POLICY_VERSION)
                self.assertTrue(policy.command_grant_key.startswith("SATOU_CAPRI_COMMAND_"))

    def test_legacy_read_tools_have_explicit_catalog_entries(self):
        for tool_id in ("system_status", "agent_desktop_status",
                        "agent_desktop_notepad_summary", "agent_desktop_inventory"):
            with self.subTest(tool_id=tool_id):
                self.assertIsNotNone(policy_for(tool_id))

    def test_voice_text_and_dock_are_explicitly_allowed(self):
        intent = request("agent_desktop_minimize", "notepad")
        for source in TEXT_SOURCES:
            with self.subTest(source=source):
                result = check_source(intent, source)
                self.assertTrue(result.accepted)
                self.assertEqual(result.reason, "policy_metadata_resolved")

    def test_gesture_is_not_implicitly_authorized(self):
        intent = request("agent_desktop_minimize", "notepad")
        result = check_source(intent, "gesture")
        self.assertFalse(result.accepted)
        self.assertEqual(result.reason, "source_not_allowed")

    def test_unknown_commands_fail_closed(self):
        class Unknown:
            tool_id = "model_generated_shell"
        result = check_source(Unknown(), "text")
        self.assertFalse(result.accepted)
        self.assertEqual(result.reason, "unknown_command")

    def test_window_minimize_and_close_have_distinct_command_grants(self):
        minimize = policy_for("agent_desktop_minimize")
        close = policy_for("agent_desktop_close_app")
        self.assertNotEqual(minimize.command_grant_key, close.command_grant_key)
        self.assertEqual(minimize.approval_mode, "standing_grant")
        self.assertEqual(close.approval_mode, "one_shot")
        self.assertEqual(close.risk_tier, "sensitive")

    def test_sensitive_capture_and_clipboard_require_one_shot_metadata(self):
        for tool_id in ("agent_desktop_screenshot", "agent_desktop_ocr",
                        "agent_desktop_clipboard_get", "agent_desktop_clipboard_set"):
            with self.subTest(tool_id=tool_id):
                policy = policy_for(tool_id)
                self.assertEqual(policy.risk_tier, "sensitive")
                self.assertEqual(policy.approval_mode, "one_shot")

    def test_workflows_require_plan_approval_metadata(self):
        for tool_id in ("agent_desktop_task_plan", "agent_desktop_sequence"):
            with self.subTest(tool_id=tool_id):
                self.assertEqual(policy_for(tool_id).approval_mode, "plan")

    def test_catalog_is_immutable(self):
        with self.assertRaises(TypeError):
            CATALOG["fake"] = policy_for("agent_desktop_minimize")


if __name__ == "__main__":
    unittest.main()
