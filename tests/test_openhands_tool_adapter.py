from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from satou.agent.openhands.tool_adapter import (
    SatouToolAdapter,
    ToolApprovalRequired,
)
from satou.tools.registry import SafeToolRegistry, ToolValidationError


class SatouToolAdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "notes.txt").write_text("hello satou", encoding="utf-8")
        self.registry = SafeToolRegistry(self.root)

    def test_lists_only_allowlisted_read_only_metadata(self):
        adapter = SatouToolAdapter(self.registry, approve=lambda request: True)
        self.assertEqual(
            {item["tool_id"] for item in adapter.list_tools()},
            {"system_status", "workspace_files", "read_workspace_file"},
        )
        self.assertNotIn("handler", str(adapter.list_tools()).lower())

    def test_missing_approval_fails_closed(self):
        adapter = SatouToolAdapter(self.registry)
        with self.assertRaises(ToolApprovalRequired):
            adapter.execute("system_status")

    def test_explicit_approval_executes_registry_tool(self):
        seen = []
        adapter = SatouToolAdapter(
            self.registry, approve=lambda request: seen.append(request) or True
        )
        result = adapter.execute("read_workspace_file", {"path": "notes.txt"})
        self.assertEqual(result, {"path": "notes.txt", "content": "hello satou"})
        self.assertEqual(seen[0].tool_id, "read_workspace_file")
        self.assertEqual(seen[0].permission_tier, "local_read")
        self.assertEqual(seen[0].side_effects, ())

    def test_denial_does_not_execute(self):
        adapter = SatouToolAdapter(self.registry, approve=lambda request: False)
        with patch.object(self.registry, "execute") as execute:
            with self.assertRaises(ToolApprovalRequired):
                adapter.execute("read_workspace_file", {"path": "notes.txt"})
            execute.assert_not_called()

    def test_unknown_or_non_allowlisted_tool_is_rejected(self):
        adapter = SatouToolAdapter(self.registry, approve=lambda request: True)
        with self.assertRaises(PermissionError):
            adapter.execute("terminal", {"command": "whoami"})

    def test_invalid_arguments_are_rejected_before_approval(self):
        called = []
        adapter = SatouToolAdapter(
            self.registry, approve=lambda request: called.append(request) or True
        )
        with self.assertRaises(ValueError):
            adapter.execute("read_workspace_file", {"path": "../secret.txt"})
        self.assertEqual(called, [])

    def test_gateway_preview_requires_explicit_confirmation_and_executes_once(self):
        shown = []
        adapter = SatouToolAdapter(
            self.registry,
            confirm_preview=lambda preview: shown.append(preview) or True,
            available=lambda: True,
        )
        with patch.object(self.registry, "execute", wraps=self.registry.execute) as execute:
            result = adapter.execute("read_workspace_file", {"path": "notes.txt"})
        self.assertEqual(result["content"], "hello satou")
        self.assertEqual(shown[0].tool, "read_workspace_file")
        self.assertEqual(shown[0].arguments, {"path": "notes.txt"})
        execute.assert_called_once_with("read_workspace_file", {"path": "notes.txt"})

    def test_gateway_denial_does_not_execute(self):
        adapter = SatouToolAdapter(
            self.registry,
            confirm_preview=lambda preview: False,
            available=lambda: True,
        )
        with patch.object(self.registry, "execute") as execute:
            with self.assertRaises(ToolApprovalRequired):
                adapter.execute("read_workspace_file", {"path": "notes.txt"})
            execute.assert_not_called()

    def test_gateway_rechecks_availability(self):
        available = True
        adapter = SatouToolAdapter(
            self.registry,
            confirm_preview=lambda preview: True,
            available=lambda: available,
        )
        # Availability is checked when the gateway is created and again when
        # the one-shot approval is consumed. The callback can revoke it.
        def revoke(_preview):
            nonlocal available
            available = False
            return True
        adapter = SatouToolAdapter(
            self.registry, confirm_preview=revoke, available=lambda: available
        )
        with patch.object(self.registry, "execute") as execute:
            with self.assertRaises(ToolApprovalRequired):
                adapter.execute("read_workspace_file", {"path": "notes.txt"})
            execute.assert_not_called()

    def test_gateway_confirmation_callback_is_required_to_be_exact_true(self):
        adapter = SatouToolAdapter(
            self.registry,
            confirm_preview=lambda preview: 1,
            available=lambda: True,
        )
        with patch.object(self.registry, "execute") as execute:
            with self.assertRaises(ToolApprovalRequired):
                adapter.execute("system_status")
            execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
