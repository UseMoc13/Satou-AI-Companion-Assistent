"""Offline security tests for Satou AI Core v4 explicit tool registry."""
import tempfile
import unittest
from pathlib import Path

from satou.tools.registry import (
    SafeToolRegistry, ToolValidationError, parse_explicit_tool_command,
)


class ToolRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.workspace = self.base / "workspace"
        self.workspace.mkdir()
        (self.workspace / "notes.txt").write_text("Halo Satou!", encoding="utf-8")
        (self.workspace / "image.exe").write_text("not an allowed file", encoding="utf-8")
        (self.base / "secret.txt").write_text("private", encoding="utf-8")
        self.tools = SafeToolRegistry(self.workspace)

    def test_tool_list_is_read_only(self):
        names = [spec.name for spec in self.tools.list_tools()]
        self.assertEqual(names, ["system_status", "workspace_files", "read_workspace_file"])
        self.assertTrue(all(spec.read_only for spec in self.tools.list_tools()))

    def test_system_status_sanitized(self):
        result = self.tools.execute("system_status")
        self.assertIn("os", result)
        self.assertIn("python", result)
        self.assertNotIn("username", result)
        self.assertNotIn("env", result)

    def test_workspace_file_list_filtered(self):
        result = self.tools.execute("workspace_files")
        self.assertEqual(result["files"], ["notes.txt"])

    def test_read_in_workspace(self):
        result = self.tools.execute("read_workspace_file", {"path": "notes.txt"})
        self.assertEqual(result["content"], "Halo Satou!")

    def test_path_traversal_rejected(self):
        with self.assertRaises(ValueError):
            self.tools.execute("read_workspace_file", {"path": "../secret.txt"})
        with self.assertRaises(ValueError):
            self.tools.execute("read_workspace_file", {"path": str(self.base / "secret.txt")})

    def test_non_allowlisted_tool_rejected(self):
        for name in ("shell", "delete_file", "open_app", "run_python", "write_file"):
            with self.subTest(name=name), self.assertRaises(ToolValidationError):
                self.tools.execute(name, {})

    def test_unexpected_keys_rejected(self):
        with self.assertRaises(ToolValidationError):
            self.tools.execute("system_status", {"shell": "whoami"})
        with self.assertRaises(ToolValidationError):
            self.tools.execute("read_workspace_file", {"path": "notes.txt", "write": True})

    def test_explicit_command_requires_json(self):
        self.assertEqual(parse_explicit_tool_command("/tool system_status"), ("system_status", {}))
        self.assertEqual(
            parse_explicit_tool_command('/tool read_workspace_file {"path":"notes.txt"}'),
            ("read_workspace_file", {"path": "notes.txt"}),
        )
        with self.assertRaises(ToolValidationError):
            parse_explicit_tool_command("/tool shell not-json")
        with self.assertRaises(ToolValidationError):
            parse_explicit_tool_command('/tool shell ["cmd.exe"]')

    def test_large_file_rejected(self):
        (self.workspace / "huge.txt").write_bytes(b"X" * 256001)
        with self.assertRaises(ValueError):
            self.tools.execute("read_workspace_file", {"path": "huge.txt"})


if __name__ == "__main__":
    unittest.main()
