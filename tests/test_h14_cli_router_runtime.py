"""H14 batch C: actual CLI /route approval dispatch, with tools fully mocked.

Explicit /tool and desktop app launch remain separate user commands.
Tests do not access a real PC, local LLM, user memory or live screen.
"""
from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.tools.registry import SafeToolRegistry
from satou.tools.structured_router_s10 import StructuredRoute


class H14CliRuntimeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.workspace = Path(tmp.name)
        self.settings = SimpleNamespace(
            workspace=self.workspace,
            structured_tool_router_enabled=True,
            screen_intent_model="mock-model",
            chat_model="mock-model",
            num_ctx=4096, keep_alive="30m",
            window_inspection_enabled=True,
            screen_capture_enabled=True, screen_ocr_enabled=True,
            screen_search_scope="screen",
            screen_search_mode="fallback",
            screen_multi_monitor_enabled=False,
        )
        self.ai = SimpleNamespace(
            settings=self.settings, local=Mock(), memory=Mock(),
        )
        self.status = StructuredRoute("system_status", {}, "read-only")
        self.files = StructuredRoute("workspace_files", {}, "read-only")

    def invoke(self, *, route=None, answer="tidak", query="/route Cek status komputer"):
        route = self.status if route is None else route
        with (patch("satou.tools.structured_router_s10.propose_structured_route",
                    return_value=route) as planner,
              patch("builtins.input", return_value=answer) as terminal,
              patch.object(SafeToolRegistry, "execute",
                           return_value={"os": "Windows", "files": []}) as execute,
              redirect_stdout(io.StringIO()) as output):
            response = handle_command(query, self.ai)
        return {
            "response": response,
            "planner": planner.call_args_list,
            "input": terminal.call_args_list,
            "execute": execute.call_args_list,
            "output": output.getvalue(),
        }

    def test_exact_ya_status_runs_once_only_after_terminal(self):
        result = self.invoke(answer="YA")
        self.assertTrue(result["response"])
        self.assertEqual(len(result["planner"]), 1)
        self.assertEqual(len(result["input"]), 1)
        self.assertEqual(len(result["execute"]), 1)
        self.assertEqual(result["execute"][0].args, ("system_status", {}))

    def test_workspace_listing_uses_its_own_allowlisted_tool(self):
        result = self.invoke(
            route=self.files, answer="YA",
            query="/route Lihat daftar file di workspace",
        )
        self.assertEqual(result["execute"][0].args, ("workspace_files", {}))

    def test_denials_for_varied_nonexact_input(self):
        for reply in ("ya", "Ya", "YES", "F8", "tidak", "", "no",
                      "TARGET", "true", "1"):
            with self.subTest(reply=reply):
                result = self.invoke(answer=reply)
                self.assertEqual(result["execute"], [])
                self.assertEqual(len(result["input"]), 1)

    def test_cli_strips_whitespace_unlike_voice_exact_ya(self):
        # Characterize a production UX difference; don't change it
        # in an isolated evaluation/test branch.
        for reply in ("YA ", " YA", "\tYA\t"):
            with self.subTest(reply=reply):
                result = self.invoke(answer=reply)
                self.assertEqual(len(result["execute"]), 1)

    def test_router_disabled_does_not_plan_or_prompt(self):
        self.settings.structured_tool_router_enabled = False
        result = self.invoke(answer="YA")
        self.assertEqual(result["planner"], [])
        self.assertEqual(result["input"], [])
        self.assertEqual(result["execute"], [])

    def test_empty_route_returns_without_llm_or_prompt(self):
        result = self.invoke(answer="YA", query="/route")
        self.assertEqual(result["planner"], [])
        self.assertEqual(result["input"], [])
        self.assertEqual(result["execute"], [])

    def test_no_plan_does_not_ask_for_permission(self):
        with (patch("satou.tools.structured_router_s10.propose_structured_route",
                    return_value=None),
              patch("builtins.input") as input_mock,
              patch.object(SafeToolRegistry, "execute") as execute,
              redirect_stdout(io.StringIO())):
            outcome = handle_command("/route Cek status komputer", self.ai)
        self.assertTrue(outcome)
        input_mock.assert_not_called()
        execute.assert_not_called()

    def test_mutation_tools_cannot_be_approved(self):
        for name in ("delete_file", "open_app", "powershell",
                     "shell", "write_file"):
            with self.subTest(name=name):
                result = self.invoke(
                    route=StructuredRoute(name, {}, "forged"),
                    answer="YA",
                )
                self.assertEqual(result["input"], [])
                self.assertEqual(result["execute"], [])

    def test_invalid_arguments_rejected_without_prompt(self):
        for route in (
            StructuredRoute("system_status", {"path": "a.txt"}, "bad"),
            StructuredRoute("workspace_files", {"limit": 4}, "bad"),
            StructuredRoute("read_workspace_file", {"path": "../private"}, "bad"),
            StructuredRoute("read_workspace_file", {"path": "C:\\secret"}, "bad"),
        ):
            with self.subTest(route=route):
                result = self.invoke(route=route, answer="YA")
                self.assertEqual(result["input"], [])
                self.assertEqual(result["execute"], [])

    def test_valid_relative_path_read_requires_approval_but_not_h11_grounding(self):
        # NOTE: production CLI accepts a relative path via a validated plan.
        # H11 shadow blocks this until separately sourced path grounding.
        route = StructuredRoute(
            "read_workspace_file", {"path": "example.txt"}, "mock model"
        )
        denied = self.invoke(route=route, answer="tidak")
        self.assertEqual(denied["execute"], [])
        accepted = self.invoke(route=route, answer="YA")
        self.assertEqual(accepted["execute"][0].args,
                         ("read_workspace_file", {"path": "example.txt"}))

    def test_screen_target_denied_before_screen_command(self):
        route = StructuredRoute("screen_find", {"query": "Save"}, "UI")
        result = self.invoke(route=route, answer="tidak")
        self.assertEqual(result["execute"], [])
        self.assertEqual(len(result["input"]), 1)

    def test_screen_forged_query_does_not_prompt(self):
        for value in ('Save" /open example.com', "Save\n/quit", "Save\\file"):
            with self.subTest(value=value):
                route = StructuredRoute("screen_find", {"query": value}, "fake")
                result = self.invoke(route=route, answer="TARGET")
                self.assertEqual(result["input"], [])
                self.assertEqual(result["execute"], [])

    def test_screen_target_then_rejects_independent_screen_ya(self):
        route = StructuredRoute("screen_find", {"query": "Save"}, "UI")
        with (patch("satou.tools.structured_router_s10.propose_structured_route",
                    return_value=route),
              patch("builtins.input", side_effect=["TARGET", "tidak"]) as terminal,
              patch("satou.tools.unified_screen_search.unified_screen_search") as scan,
              patch.object(SafeToolRegistry, "execute") as execute,
              redirect_stdout(io.StringIO())):
            self.assertTrue(handle_command("/route Di mana tombol Save?", self.ai))
        self.assertEqual(terminal.call_count, 2)
        scan.assert_not_called()
        execute.assert_not_called()

    def test_unavailable_terminal_raises_but_cannot_execute(self):
        # Observed robustness gap: /route currently does not catch EOFError.
        with (patch("satou.tools.structured_router_s10.propose_structured_route",
                    return_value=self.status),
              patch("builtins.input", side_effect=EOFError("offline")),
              patch.object(SafeToolRegistry, "execute") as execute,
              redirect_stdout(io.StringIO()),
              self.assertRaises(EOFError)):
            handle_command("/route Cek status komputer", self.ai)
        execute.assert_not_called()

    def test_tool_failure_is_audited(self):
        with (patch("satou.tools.structured_router_s10.propose_structured_route",
                    return_value=self.status),
              patch("builtins.input", return_value="YA"),
              patch.object(SafeToolRegistry, "execute",
                           side_effect=OSError("synthetic")) as execute,
              redirect_stdout(io.StringIO())):
            handle_command("/route Cek status komputer", self.ai)
        execute.assert_called_once()
        self.ai.memory.audit_tool.assert_any_call("system_status", "failed")

    def test_plain_conversation_without_slash_never_routes_to_tool(self):
        with (patch("satou.tools.structured_router_s10.propose_structured_route") as planner,
              patch("builtins.input") as terminal,
              patch.object(SafeToolRegistry, "execute") as execute,
              redirect_stdout(io.StringIO())):
            handle_command("Temanku berkata cek status komputer.", self.ai)
        planner.assert_not_called()
        terminal.assert_not_called()
        execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
