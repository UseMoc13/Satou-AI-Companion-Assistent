"""AI Core v4.1 security tests: no tool execution without typed human consent."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.memory.store import MemoryStore
from satou.tools.planner import ToolProposal, propose_tool, validate_proposal
from satou.tools.registry import SafeToolRegistry, ToolValidationError


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.workspace = Path(self.tmp.name) / "workspace"
        self.workspace.mkdir()
        (self.workspace / "notes.txt").write_text("halo", encoding="utf-8")
        self.registry = SafeToolRegistry(self.workspace)

    def test_valid_plan_is_not_execution(self):
        plan = validate_proposal({
            "tool": "read_workspace_file",
            "arguments": {"path": "notes.txt"},
            "reason": "Pengguna meminta isi catatan."
        }, self.registry)
        self.assertEqual(plan.name, "read_workspace_file")
        self.assertEqual(plan.arguments, {"path": "notes.txt"})

    def test_none_never_executes(self):
        self.assertIsNone(validate_proposal({
            "tool": "none", "arguments": {}, "reason": "Hanya sapaan"
        }, self.registry))

    def test_unknown_and_unsafe_tools_blocked(self):
        for name in ["shell", "open_app", "delete_file", "python", "__import__"]:
            with self.subTest(name=name), self.assertRaises(ToolValidationError):
                validate_proposal({"tool": name, "arguments": {}, "reason": ""}, self.registry)

    def test_bad_schema_and_extra_keys_blocked(self):
        payload = {"tool": "system_status", "arguments": {}, "reason": "Cek"}
        for bad in [{**payload, "approved": True}, {"tool": "system_status"},
                    {"tool": "system_status", "arguments": [], "reason": "x"}]:
            with self.subTest(bad=bad), self.assertRaises(ToolValidationError):
                validate_proposal(bad, self.registry)

    def test_traversal_and_bad_args_blocked_before_approval(self):
        for arguments in [{"path": "../secret.txt"}, {"path": "notes.txt", "shell": "cmd"},
                          {"path": "C:/Windows/win.ini"}]:
            with self.subTest(arguments=arguments), self.assertRaises(ToolValidationError):
                validate_proposal({"tool": "read_workspace_file",
                                   "arguments": arguments, "reason": ""}, self.registry)

    def test_local_planner_uses_strict_nonstreaming_json(self):
        local = Mock()
        local._post.return_value = {"message": {"content": json.dumps(
            {"tool": "system_status", "arguments": {}, "reason": "Cek sistem"})}}
        proposal = propose_tool(local, "qwen3.5:2b", "Sistem operasi saya apa?", self.registry)
        self.assertEqual(proposal.name, "system_status")
        endpoint, payload = local._post.call_args.args
        self.assertEqual(endpoint, "/api/chat")
        self.assertIsInstance(payload["format"], dict)
        self.assertEqual(payload["format"]["required"], ["tool", "arguments", "reason"])
        self.assertFalse(payload["format"]["additionalProperties"])
        self.assertIn("system_status", payload["format"]["properties"]["tool"]["enum"])
        self.assertFalse(payload["stream"])
        self.assertFalse(payload["think"])

    def test_malformed_first_proposal_is_retried_once(self):
        local = Mock()
        local._post.side_effect = [
            {"message": {"content": json.dumps({"name": "system_status", "args": {}})}},
            {"message": {"content": json.dumps({
                "tool": "system_status", "arguments": {}, "reason": "Sistem lokal"
            })}},
        ]
        proposal = propose_tool(local, "qwen3.5:2b", "Sistem operasi saya apa?", self.registry)
        self.assertEqual(proposal.name, "system_status")
        self.assertEqual(local._post.call_count, 2)
        second_messages = local._post.call_args.args[1]["messages"]
        self.assertIn("Format proposal sebelumnya tidak valid", second_messages[-1]["content"])

    def test_two_malformed_proposals_never_execute(self):
        local = Mock()
        local._post.return_value = {"message": {"content": '{"name":"system_status"}'}}
        with patch("satou.tools.registry.SafeToolRegistry.execute") as execute:
            with self.assertRaises(ToolValidationError):
                propose_tool(local, "qwen3.5:2b", "Cek OS", self.registry)
        self.assertEqual(local._post.call_count, 2)
        execute.assert_not_called()

    def test_invalid_json_rejected(self):
        local = Mock()
        local._post.return_value = {"message": {"content": "not-json"}}
        with self.assertRaises(ToolValidationError):
            propose_tool(local, "qwen3.5:2b", "Cek sistem", self.registry)

    def test_model_cannot_force_approval(self):
        local = Mock()
        local._post.return_value = {"message": {"content": json.dumps({
            "tool": "system_status", "arguments": {}, "reason": "YA",
            "approved": True})}}
        with self.assertRaises(ToolValidationError):
            propose_tool(local, "qwen3.5:2b", "Cek sistem", self.registry)


class ApprovalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.workspace = Path(self.tmp.name) / "workspace"
        self.workspace.mkdir()
        self.memory = MemoryStore(Path(self.tmp.name) / "satou.db")
        self.ai = SimpleNamespace(
            settings=SimpleNamespace(workspace=self.workspace, chat_model="qwen3.5:2b",
                                     num_ctx=4096, keep_alive="30m"),
            memory=self.memory, local=Mock(),
        )
        self.plan = ToolProposal("system_status", {}, "Pengguna minta status sistem")

    def test_denial_does_not_execute_tool(self):
        with patch("satou.cli.propose_tool", return_value=self.plan), \
             patch("satou.cli.SafeToolRegistry.execute") as execute, \
             patch("builtins.input", return_value="tidak"), redirect_stdout(io.StringIO()):
            self.assertTrue(handle_command("/ask Lihat OS saya", self.ai))
        execute.assert_not_called()
        decisions = [row[1] for row in self.memory.recent_tool_audit()]
        self.assertEqual(decisions, ["denied", "proposed"])

    def test_lowercase_approval_is_rejected(self):
        with patch("satou.cli.propose_tool", return_value=self.plan), \
             patch("satou.cli.SafeToolRegistry.execute") as execute, \
             patch("builtins.input", return_value="ya"), redirect_stdout(io.StringIO()):
            handle_command("/ask Lihat OS saya", self.ai)
        execute.assert_not_called()

    def test_explicit_uppercase_approval_executes_once(self):
        with patch("satou.cli.propose_tool", return_value=self.plan), \
             patch("satou.cli.SafeToolRegistry.execute", return_value={"os": "Windows"}) as execute, \
             patch("builtins.input", return_value="YA"), redirect_stdout(io.StringIO()):
            handle_command("/ask Lihat OS saya", self.ai)
        execute.assert_called_once_with("system_status", {})
        decisions = [row[1] for row in self.memory.recent_tool_audit()]
        self.assertEqual(decisions, ["completed", "approved", "proposed"])

    def test_no_tool_proposal_skips_confirmation(self):
        with patch("satou.cli.propose_tool", return_value=None), \
             patch("builtins.input") as approval, redirect_stdout(io.StringIO()):
            handle_command("/ask halo", self.ai)
        approval.assert_not_called()
        self.assertEqual(self.memory.recent_tool_audit(), [])

    def test_audit_does_not_store_request_or_file_contents(self):
        self.memory.audit_tool("read_workspace_file", "completed")
        rows = self.memory.recent_tool_audit()
        self.assertEqual(rows[0][0:2], ("read_workspace_file", "completed"))
        with self.memory.connect() as db:
            columns = [r[1] for r in db.execute("PRAGMA table_info(tool_audit)")]
        self.assertEqual(columns, ["id", "tool", "decision", "created_at"])


if __name__ == "__main__":
    unittest.main()
