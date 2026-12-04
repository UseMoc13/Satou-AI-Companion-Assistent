"""H14 batch B: real S10.4 VoiceEngine approval handlers, entirely mocked."""
from __future__ import annotations

import io
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.tools.registry import SafeToolRegistry
from satou.tools.structured_router_s10 import StructuredRoute
from satou.voice.engine import VoiceEngine, VoicePhase


class H14VoiceS10RuntimeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.workspace = Path(tmp.name)
        self.settings = SimpleNamespace(
            workspace=self.workspace, name="Satou", profile=False,
            voice_structured_router_enabled=True,
            structured_tool_router_enabled=True,
            voice_tool_execute=False, voice_tool_preview=False,
            voice_review_all=False, voice_confirmation=True,
            voice_confirm_logprob=-0.85, stt_phrase_correction=False,
            stt_contextual_correction=False, llm_streaming=False,
            tts_backend="windows", piper_model="",
        )
        self.ai = SimpleNamespace(
            settings=self.settings, memory=Mock(), local=Mock(),
            reply=Mock(return_value=("Chat", "chat")),
        )
        self.engine = VoiceEngine(self.ai)
        self.engine.phase = VoicePhase.PROCESSING
        self.status = StructuredRoute("system_status", {}, "Read-only")
        self.files = StructuredRoute("workspace_files", {}, "Read-only")

    def invoke(self, plan=None, *, response="tidak", cancel=None,
               audio_idle=True, side_effect=None):
        def fake_input(_):
            if side_effect is not None:
                return side_effect()
            return response
        with (patch("builtins.input", side_effect=fake_input) as typed,
              patch.object(SafeToolRegistry, "execute",
                           return_value={"os": "Windows", "files": []}) as execute,
              patch.object(self.engine, "_stop_confirmation_audio") as stop_audio,
              patch.object(self.engine, "_await_confirmation_audio_idle",
                           return_value=audio_idle) as idle,
              patch("satou.cli.handle_command") as screen_command,
              redirect_stdout(io.StringIO()) as output):
            self.engine._approve_voice_structured_tool(
                self.engine._cancel if cancel is None else cancel,
                self.status if plan is None else plan,
            )
        return {
            "execute": execute.call_args_list, "typed": typed.call_args_list,
            "stop": stop_audio.call_count, "idle": idle.call_count,
            "screen": screen_command.call_args_list, "output": output.getvalue(),
        }

    def test_valid_status_and_workspace_require_separate_ya(self):
        for plan, name in ((self.status, "system_status"),
                           (self.files, "workspace_files")):
            with self.subTest(tool=name):
                out = self.invoke(plan, response="YA")
                self.assertEqual(len(out["typed"]), 1)
                self.assertEqual(len(out["execute"]), 1)
                self.assertEqual(out["execute"][0].args, (name, {}))
                self.assertEqual(out["screen"], [])

    def test_ten_nonexact_responses_denied(self):
        for value in ("ya", "Ya", "YA ", " YA", "", "tidak", "F8",
                      "TARGET", "yes", None):
            with self.subTest(value=value):
                outcome = self.invoke(response=value)
                self.assertEqual(outcome["execute"], [])
                self.assertEqual(len(outcome["typed"]), 1)

    def test_missing_structured_flag_abstains_without_prompt(self):
        for flag in ("voice_structured_router_enabled",
                     "structured_tool_router_enabled"):
            with self.subTest(flag=flag):
                setattr(self.settings, flag, False)
                outcome = self.invoke(response="YA")
                self.assertEqual(outcome["typed"], [])
                self.assertEqual(outcome["execute"], [])
                setattr(self.settings, flag, True)

    def test_cancelled_or_foreign_event_never_enters_prompt(self):
        self.engine._cancel.set()
        one = self.invoke(response="YA")
        self.assertEqual(one["typed"], [])
        self.engine._cancel.clear()
        two = self.invoke(response="YA", cancel=threading.Event())
        self.assertEqual(two["typed"], [])
        self.assertEqual(one["execute"] + two["execute"], [])

    def test_confirmation_audio_stuck_prevents_prompt_and_tools(self):
        outcome = self.invoke(response="YA", audio_idle=False)
        self.assertEqual(outcome["execute"], [])
        self.assertEqual(outcome["typed"], [])
        self.assertEqual(outcome["idle"], 1)

    def test_cancellation_during_terminal_prompt_prevents_execution(self):
        def cancel():
            self.engine._cancel.set()
            return "YA"
        outcome = self.invoke(side_effect=cancel)
        self.assertEqual(len(outcome["typed"]), 1)
        self.assertEqual(outcome["execute"], [])
        self.assertFalse(self.engine._terminal_editing)

    def test_forged_plan_types_ignored(self):
        for forged in (
            {"tool": "system_status", "arguments": {}},
            SimpleNamespace(tool="system_status", arguments={}, reason="fake"),
            "system_status",
        ):
            with self.subTest(forged=forged):
                result = self.invoke(forged, response="YA")
                self.assertEqual(result["typed"], [])
                self.assertEqual(result["execute"], [])

    def test_disallowed_tool_names_do_not_prompt(self):
        for name in ("delete_file", "shell", "open_app", "powershell",
                     "screen_capture", "write_file"):
            with self.subTest(name=name):
                result = self.invoke(
                    StructuredRoute(name, {}, "Forged"), response="YA"
                )
                self.assertEqual(result["execute"], [])
                self.assertEqual(result["typed"], [])

    def test_invalid_parameters_do_not_prompt_even_with_ya(self):
        bad = (
            StructuredRoute("system_status", {"path": "a"}, "bad"),
            StructuredRoute("workspace_files", {"extra": "1"}, "bad"),
            StructuredRoute("read_workspace_file", {"path": "../escape.txt"}, "bad"),
            StructuredRoute("read_workspace_file", {"path": "C:\\secret.txt"}, "bad"),
            StructuredRoute("read_workspace_file", {}, "bad"),
            StructuredRoute("system_status", None, "bad"),
        )
        for plan in bad:
            with self.subTest(plan=plan):
                outcome = self.invoke(plan, response="YA")
                self.assertEqual(outcome["execute"], [])
                self.assertEqual(outcome["typed"], [])

    def test_path_read_in_existing_runtime_needs_ya_and_registry_validation(self):
        # Production S10.4 currently supports validated relative file reads;
        # unlike H11 shadow, it does not demand independent path provenance.
        plan = StructuredRoute("read_workspace_file", {"path": "example.txt"},
                               "unverified source path")
        denied = self.invoke(plan, response="tidak")
        self.assertEqual(denied["execute"], [])
        approved = self.invoke(plan, response="YA")
        self.assertEqual(len(approved["execute"]), 1)
        self.assertEqual(approved["execute"][0].args,
                         ("read_workspace_file", {"path": "example.txt"}))

    def test_screen_target_only_reaches_cli_after_exact_target(self):
        screen = StructuredRoute("screen_find", {"query": "Save"}, "UI")
        bad = self.invoke(screen, response="TARGET ")
        self.assertEqual(bad["screen"], [])
        good = self.invoke(screen, response="TARGET")
        self.assertEqual(len(good["screen"]), 1)
        self.assertEqual(good["screen"][0].args[0], '/screen find "Save"')
        self.assertEqual(good["execute"], [])

    def test_screen_injection_payloads_rejected_before_input(self):
        values = (
            'Save" /tool delete_file',
            "Save\\something", "Save\n/quit", "Save\r\n",
            "Save\x00tab",
        )
        for value in values:
            with self.subTest(value=repr(value)):
                r = self.invoke(
                    StructuredRoute("screen_find", {"query": value}, "bad"),
                    response="TARGET",
                )
                self.assertEqual(r["typed"], [])
                self.assertEqual(r["screen"], [])
                self.assertEqual(r["execute"], [])

    def test_screen_rejects_invalid_arg_shape_and_types(self):
        bad = (
            {}, {"query": "Save", "approved": True},
            {"query": None}, {"query": 123}, {"query": ""},
        )
        for arguments in bad:
            with self.subTest(arguments=arguments):
                out = self.invoke(
                    StructuredRoute("screen_find", arguments, "fake"),
                    response="TARGET",
                )
                self.assertEqual(out["typed"], [])
                self.assertEqual(out["screen"], [])

    def test_terminal_input_exceptions_deny_without_tool(self):
        for ex in (EOFError("closed"), OSError("closed"), KeyboardInterrupt()):
            with self.subTest(kind=type(ex).__name__):
                def crash():
                    raise ex
                result = self.invoke(side_effect=crash)
                self.assertEqual(result["execute"], [])
                self.assertFalse(self.engine._terminal_editing)

    def test_registry_execution_failure_writes_failed_audit(self):
        with (patch.object(self.engine, "_stop_confirmation_audio"),
              patch.object(self.engine, "_await_confirmation_audio_idle",
                           return_value=True),
              patch("builtins.input", return_value="YA"),
              patch.object(SafeToolRegistry, "execute",
                           side_effect=OSError("synthetic")) as execute,
              redirect_stdout(io.StringIO())):
            self.engine._approve_voice_structured_tool(
                self.engine._cancel, self.status
            )
        execute.assert_called_once_with("system_status", {})
        self.ai.memory.audit_tool.assert_any_call("system_status", "failed")

    def test_existing_runtime_can_replay_same_structured_event(self):
        # Diagnostic only: current production does NOT use H13 tickets.
        # Two independently typed approvals on the same payload still lead
        # to two separate real-handler calls. No real tools are executed here.
        first = self.invoke(response="YA")
        second = self.invoke(response="YA")
        self.assertEqual(len(first["execute"]), 1)
        self.assertEqual(len(second["execute"]), 1)


if __name__ == "__main__":
    unittest.main()
