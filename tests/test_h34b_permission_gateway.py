"""Approval binds the preview shown by the caller, even when a proposal changes."""
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.tools.permission_gateway import ToolPermissionGateway
from satou.tools.planner import ToolProposal
from satou.tools.registry import SafeToolRegistry, ToolValidationError


class PermissionGatewayTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.registry = SafeToolRegistry(Path(folder))
        self.available = True

    def prepare(self):
        return ToolPermissionGateway(
            self.registry, "read_workspace_file", {"path": "sample.txt"},
            available=lambda: self.available,
        )

    def test_requires_approval_and_never_reuses_it(self):
        gateway = self.prepare()
        preview = gateway.preview
        with patch.object(self.registry, "execute", side_effect=OSError("mock failure")) as execute:
            self.assertTrue(gateway.approve(preview, terminal_accepted=True))
            with self.assertRaises(OSError):
                gateway.execute(preview)
            with self.assertRaises(ToolValidationError):
                gateway.execute(preview)
            execute.assert_called_once_with("read_workspace_file", {"path": "sample.txt"})

    def test_denied_changed_or_unapproved_preview_cannot_run(self):
        for action in ("denied", "different", "unapproved"):
            with self.subTest(action=action), patch.object(self.registry, "execute") as execute:
                gateway = self.prepare()
                preview = gateway.preview
                if action == "denied":
                    self.assertFalse(gateway.approve(preview, terminal_accepted=False))
                if action == "different":
                    self.assertTrue(gateway.approve(preview, terminal_accepted=True))
                    preview = replace(preview, _arguments_json='{"path":"other.txt"}')
                with self.assertRaises(ToolValidationError):
                    gateway.execute(preview)
                self.assertFalse(gateway.approve(gateway.preview, terminal_accepted=True))
                execute.assert_not_called()

    def test_rechecks_availability_at_approval_and_execution(self):
        for after_approval in (False, True):
            self.available = True
            gateway = self.prepare()
            preview = gateway.preview
            if after_approval:
                self.assertTrue(gateway.approve(preview, terminal_accepted=True))
            self.available = False
            if not after_approval:
                self.assertFalse(gateway.approve(preview, terminal_accepted=True))
            with patch.object(self.registry, "execute") as execute:
                with self.assertRaises(ToolValidationError):
                    gateway.execute(preview)
                execute.assert_not_called()

    def test_invalid_proposal_never_becomes_a_preview(self):
        with self.assertRaises(ToolValidationError):
            ToolPermissionGateway(self.registry, "unknown", {}, available=lambda: True)
        with self.assertRaises(ToolValidationError):
            ToolPermissionGateway(self.registry, "read_workspace_file", {}, available=lambda: True)
        with self.assertRaises(ToolValidationError):
            ToolPermissionGateway(self.registry, "system_status", {}, available=lambda: False)

    def test_cli_executes_the_displayed_path_even_if_original_proposal_changes(self):
        proposed = {"path": "sample.txt"}
        ai = SimpleNamespace(
            settings=SimpleNamespace(workspace=self.registry.workspace, assistant_enabled=True,
                                     chat_model="mock", num_ctx=1024, keep_alive="1m"),
            local=Mock(), memory=Mock(),
        )

        def answer(_):
            proposed["path"] = "other.txt"
            return "YA"

        with (patch("satou.cli.propose_tool", return_value=ToolProposal(
                  "read_workspace_file", proposed, "mock")),
              patch("builtins.input", side_effect=answer),
              patch.object(SafeToolRegistry, "execute", return_value={}) as execute,
              redirect_stdout(StringIO()) as output):
            handle_command("/ask Baca sample.txt", ai)

        self.assertIn('"path": "sample.txt"', output.getvalue())
        execute.assert_called_once_with("read_workspace_file", {"path": "sample.txt"})


if __name__ == "__main__":
    unittest.main()
