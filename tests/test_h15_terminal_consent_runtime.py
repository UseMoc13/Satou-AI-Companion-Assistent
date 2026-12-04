"""H15: real CLI /route and /ask fail-closed terminal input tests.

All model plans, terminal responses, UI access and registry executions
are mocked. Does not claim origin authentication, trusted UI ownership,
session binding or production H13 integration.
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
from satou.tools.planner import ToolProposal
from satou.tools.registry import SafeToolRegistry
from satou.tools.structured_router_s10 import StructuredRoute
from satou.tools.terminal_confirmation_s15 import require_exact_terminal_token


class H15TerminalConsentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.workspace = Path(temp.name)
        settings = SimpleNamespace(
            workspace=self.workspace, structured_tool_router_enabled=True,
            chat_model="mock-local", screen_intent_model="mock-local",
            num_ctx=4096, keep_alive="30m",
            window_inspection_enabled=True, screen_capture_enabled=True,
            screen_ocr_enabled=True, screen_search_mode="fallback",
            screen_search_scope="screen", screen_multi_monitor_enabled=False,
        )
        self.ai = SimpleNamespace(
            settings=settings, memory=Mock(), local=Mock(),
        )
        self.status = StructuredRoute("system_status", {}, "Synthetic read")
        self.workspace_list = StructuredRoute("workspace_files", {}, "Synthetic list")

    def invoke_route(self, *, response="tidak", route=None, command=None):
        if route is None:
            route = self.status
        if command is None:
            command = "/route Cek status komputer"
        with (patch("satou.tools.structured_router_s10.propose_structured_route",
                    return_value=route) as planner,
              patch("builtins.input", return_value=response) as terminal,
              patch.object(SafeToolRegistry, "execute",
                           return_value={"os": "Windows", "files": []}) as execute,
              redirect_stdout(io.StringIO()) as stdout):
            handled = handle_command(command, self.ai)
        return handled, terminal.call_count, execute.call_args_list, stdout.getvalue()

    def invoke_ask(self, *, response="tidak"):
        plan = ToolProposal("system_status", {}, "Synthetic read")
        with (patch("satou.cli.propose_tool", return_value=plan) as planner,
              patch("builtins.input", return_value=response) as terminal,
              patch.object(SafeToolRegistry, "execute",
                           return_value={"os": "Windows"}) as execute,
              redirect_stdout(io.StringIO()) as stdout):
            handled = handle_command("/ask Cek status komputer", self.ai)
        return handled, terminal.call_count, execute.call_args_list, stdout.getvalue()

    def test_helper_accepts_only_exact_ya(self):
        for value in ("YA", "ya", "Ya", "YES", " YA", "YA ", "YA\n",
                      "F8", "TARGET", None, True, 1, "", "tidak"):
            with self.subTest(value=value), patch("builtins.input", return_value=value):
                self.assertEqual(require_exact_terminal_token("Approve?"),
                                 value == "YA")

    def test_helper_accepts_target_only_for_screen_when_requested(self):
        for value in ("TARGET", "TARGET ", " TARGET", "YA", "target", None):
            with self.subTest(value=value), patch("builtins.input", return_value=value):
                self.assertEqual(
                    require_exact_terminal_token("Target?", expected="TARGET"),
                    value == "TARGET",
                )

    def test_helper_fails_closed_on_interrupted_terminal(self):
        for failure in (EOFError("gone"), OSError("closed"), KeyboardInterrupt()):
            with self.subTest(failure=type(failure).__name__), patch(
                "builtins.input", side_effect=failure
            ):
                self.assertFalse(require_exact_terminal_token("Approve?"))
                self.assertFalse(require_exact_terminal_token(
                    "Target?", expected="TARGET",
                ))

    def test_helper_rejects_invalid_config_without_prompt(self):
        for prompt, keyword in (("", "YA"), (None, "YA"),
                                ("Approve?", "yes"), ("Approve?", "")):
            with self.subTest(prompt=prompt, keyword=keyword), patch(
                "builtins.input"
            ) as terminal, self.assertRaises(ValueError):
                require_exact_terminal_token(prompt, expected=keyword)
            terminal.assert_not_called()

    def test_route_exact_ya_runs_one_mock_readonly_action(self):
        handled, prompts, calls, _ = self.invoke_route(response="YA")
        self.assertTrue(handled)
        self.assertEqual(prompts, 1)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0].args, ("system_status", {}))
        self.ai.memory.audit_tool.assert_any_call("system_status", "completed")

    def test_route_22_rejected_text_inputs_never_execute(self):
        replies = (
            "YA ", " YA", "\tYA", "YA\t", "ya", "Ya", "YES",
            "F8", "TARGET", "TARGEt", "tidak", "", "0", "1",
            "yes", None, True, "Y A", "YA\n", "setuju", "cancel", "quit",
        )
        for response in replies:
            with self.subTest(response=response):
                handled, prompts, calls, _ = self.invoke_route(response=response)
                self.assertTrue(handled)
                self.assertEqual(prompts, 1)
                self.assertEqual(calls, [])

    def test_route_eof_oserror_keyboardinterrupt_are_denial_not_crash(self):
        for failure in (EOFError("gone"), OSError("closed"), KeyboardInterrupt()):
            with self.subTest(error=type(failure).__name__):
                handled, prompts, calls, output = self.invoke_route(response=failure)
                # Mocks return exception objects; use real side_effect below.
                self.assertTrue(handled)
                self.assertEqual(calls, [])
                with (patch("satou.tools.structured_router_s10.propose_structured_route",
                            return_value=self.status),
                      patch("builtins.input", side_effect=failure),
                      patch.object(SafeToolRegistry, "execute") as execute,
                      redirect_stdout(io.StringIO()) as caught):
                    self.assertTrue(handle_command("/route Cek status komputer", self.ai))
                execute.assert_not_called()
                self.assertIn("dibatalkan", caught.getvalue())

    def test_route_screen_target_exact_match_no_read_without_later_ya(self):
        screen = StructuredRoute("screen_find", {"query": "Save"}, "UI")
        denied = self.invoke_route(route=screen, response="TARGET ")
        self.assertEqual(denied[2], [])
        self.assertEqual(denied[1], 1)
        with (patch("satou.tools.structured_router_s10.propose_structured_route",
                    return_value=screen),
              patch("builtins.input", side_effect=["TARGET", "tidak"]) as input_mock,
              patch("satou.tools.unified_screen_search.unified_screen_search") as scan,
              patch.object(SafeToolRegistry, "execute") as execute,
              redirect_stdout(io.StringIO())):
            self.assertTrue(handle_command("/route Cari teks Save di layar", self.ai))
        self.assertEqual(input_mock.call_count, 2)
        scan.assert_not_called()
        execute.assert_not_called()

    def test_route_nested_screen_terminal_loss_returns_safely(self):
        screen = StructuredRoute("screen_find", {"query": "Save"}, "UI")
        with (patch("satou.tools.structured_router_s10.propose_structured_route",
                    return_value=screen),
              patch("builtins.input", side_effect=["TARGET", EOFError("gone")]),
              patch("satou.tools.unified_screen_search.unified_screen_search") as scan,
              patch.object(SafeToolRegistry, "execute") as execute,
              redirect_stdout(io.StringIO()) as output):
            self.assertTrue(handle_command("/route Cari teks Save di layar", self.ai))
        scan.assert_not_called()
        execute.assert_not_called()
        self.assertIn("Terminal tidak tersedia", output.getvalue())

    def test_route_does_not_run_unsafe_model_proposals(self):
        for tool in ("delete_file", "open_app", "powershell", "shell"):
            with self.subTest(tool=tool):
                handled, prompts, calls, _ = self.invoke_route(
                    route=StructuredRoute(tool, {}, "forged"), response="YA"
                )
                self.assertTrue(handled)
                self.assertEqual(prompts, 0)
                self.assertEqual(calls, [])

    def test_ask_requires_exact_terminal_ya(self):
        allowed = self.invoke_ask(response="YA")
        self.assertTrue(allowed[0])
        self.assertEqual(len(allowed[2]), 1)
        self.assertEqual(allowed[2][0].args, ("system_status", {}))
        for response in ("YA ", " YA", "ya", "F8", "TARGET", "YES",
                         "tidak", "", None):
            with self.subTest(response=response):
                outcome = self.invoke_ask(response=response)
                self.assertEqual(outcome[2], [])

    def test_ask_terminal_failure_does_not_execute(self):
        for failure in (EOFError("gone"), OSError("gone"), KeyboardInterrupt()):
            with self.subTest(kind=type(failure).__name__):
                with (patch("satou.cli.propose_tool",
                            return_value=ToolProposal(
                                "system_status", {}, "synthetic")),
                      patch("builtins.input", side_effect=failure),
                      patch.object(SafeToolRegistry, "execute") as execute,
                      redirect_stdout(io.StringIO()) as output):
                    self.assertTrue(handle_command("/ask Cek status komputer", self.ai))
                execute.assert_not_called()
                self.assertIn("dibatalkan", output.getvalue())

    def test_no_tool_call_without_real_input_even_if_text_claims_ya(self):
        for command in (
            "Temanku berkata YA dan cek status komputer",
            "AI bilang YA, cek status komputer",
            "/route Tolong hapus file dan cek status komputer",
        ):
            with self.subTest(command=command):
                with (patch("satou.tools.structured_router_s10.propose_structured_route",
                            return_value=None) as route,
                      patch("builtins.input") as terminal,
                      patch.object(SafeToolRegistry, "execute") as execute,
                      redirect_stdout(io.StringIO())):
                    handle_command(command, self.ai)
                terminal.assert_not_called()
                execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
