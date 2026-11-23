"""H14 batch A: exercise the actual S7.2 VoiceEngine approval handler.

Input and registry execution are mocked. No real computer tools, mic,
LLM, or screen are invoked. This is a production-path integration test,
not a replacement for a trusted consent provider.
"""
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
from satou.voice.engine import VoiceEngine, VoicePhase


class H14VoiceS7RuntimeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.workspace = Path(tmp.name)
        self.settings = SimpleNamespace(
            workspace=self.workspace, name="Satou", profile=False,
            voice_tool_execute=True, voice_tool_preview=False,
            voice_structured_router_enabled=False,
            structured_tool_router_enabled=False,
            voice_review_all=False, voice_confirmation=True,
            voice_confirm_logprob=-0.85, stt_phrase_correction=False,
            stt_contextual_correction=False, llm_streaming=False,
            tts_backend="windows", piper_model="",
        )
        self.ai = SimpleNamespace(
            settings=self.settings, memory=Mock(),
            reply=Mock(return_value=("Halo", "chat")),
        )
        self.engine = VoiceEngine(self.ai)
        self.engine.phase = VoicePhase.PROCESSING
        self.status = SimpleNamespace(
            tool="system_status", arguments={}, description="Read system status",
        )
        self.files = SimpleNamespace(
            tool="workspace_files", arguments={}, description="List files",
        )

    def invoke(self, plan=None, *, answer="tidak", cancel=None, side_effect=None):
        received = []
        def fake_input(prompt):
            received.append((prompt, self.engine._terminal_editing))
            if side_effect is not None:
                return side_effect()
            return answer
        with (patch("builtins.input", side_effect=fake_input),
              patch.object(SafeToolRegistry, "execute",
                           return_value={"os": "Windows", "files": []}) as execute,
              redirect_stdout(io.StringIO()) as output):
            self.engine._approve_voice_readonly_tool(
                self.engine._cancel if cancel is None else cancel,
                self.status if plan is None else plan,
            )
        return execute.call_args_list, received, output.getvalue()

    def test_exact_typed_ya_calls_registry_once_and_is_audited(self):
        calls, prompt, output = self.invoke(answer="YA")
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0].args, ("system_status", {}))
        self.assertEqual(len(prompt), 1)
        self.assertTrue(prompt[0][1])
        self.assertFalse(self.engine._terminal_editing)
        self.assertIn("hasil tool nyata", output)
        self.ai.memory.audit_tool.assert_any_call("system_status", "completed")

    def test_workspace_files_allowed_with_its_own_exact_approval(self):
        calls, prompts, output = self.invoke(self.files, answer="YA")
        self.assertEqual(calls[0].args, ("workspace_files", {}))
        self.assertEqual(len(prompts), 1)
        self.assertIn("File workspace", output)

    def test_twelve_nonexact_answers_fail_closed(self):
        for value in ("ya", "Ya", "YES", "YA ", " YA", "F8", "", "tidak",
                      "true", "Yes", "TARGET", None):
            with self.subTest(value=value):
                calls, prompts, output = self.invoke(answer=value)
                self.assertEqual(calls, [])
                self.assertEqual(len(prompts), 1)
                self.assertIn("dibatalkan", output)

    def test_no_tool_when_disabled(self):
        self.settings.voice_tool_execute = False
        calls, prompts, _ = self.invoke(answer="YA")
        self.assertEqual(calls, [])
        self.assertEqual(prompts, [])

    def test_cancelled_event_does_not_prompt(self):
        self.engine._cancel.set()
        calls, prompts, _ = self.invoke(answer="YA")
        self.assertEqual(calls, [])
        self.assertEqual(prompts, [])

    def test_foreign_event_does_not_prompt(self):
        calls, prompts, _ = self.invoke(answer="YA", cancel=threading.Event())
        self.assertEqual(calls, [])
        self.assertEqual(prompts, [])

    def test_cancellation_during_prompt_blocks_execution(self):
        def cancel_after_read():
            self.engine._cancel.set()
            return "YA"
        calls, prompts, _ = self.invoke(side_effect=cancel_after_read)
        self.assertEqual(len(prompts), 1)
        self.assertEqual(calls, [])
        self.assertFalse(self.engine._terminal_editing)

    def test_unapproved_tools_never_prompt_even_with_ya(self):
        for tool in ("read_workspace_file", "delete_file", "open_app",
                     "shell", "powershell"):
            with self.subTest(tool=tool):
                plan = SimpleNamespace(tool=tool, arguments={},
                                       description="untrusted")
                calls, prompts, _ = self.invoke(plan, answer="YA")
                self.assertEqual(calls, [])
                self.assertEqual(prompts, [])

    def test_extra_arguments_or_missing_description_fail_closed(self):
        for plan in (
            SimpleNamespace(tool="system_status", arguments={"x": "y"},
                            description="bad"),
            SimpleNamespace(tool="workspace_files", arguments=None,
                            description="bad"),
            SimpleNamespace(tool="system_status", arguments={},
                            description=None),
            SimpleNamespace(tool="system_status", arguments={}),
        ):
            with self.subTest(plan=plan):
                calls, prompts, _ = self.invoke(plan, answer="YA")
                self.assertEqual(calls, [])
                self.assertEqual(prompts, [])

    def test_terminal_errors_deny(self):
        for error in (EOFError("gone"), OSError("unavailable"),
                      KeyboardInterrupt()):
            with self.subTest(error=type(error).__name__):
                def raise_error():
                    raise error
                calls, prompts, _ = self.invoke(side_effect=raise_error)
                self.assertEqual(calls, [])
                self.assertEqual(len(prompts), 1)
                self.assertFalse(self.engine._terminal_editing)

    def test_registry_failure_is_audited_without_second_execution(self):
        with (patch("builtins.input", return_value="YA"),
              patch.object(SafeToolRegistry, "execute",
                           side_effect=OSError("synthetic")) as execute,
              redirect_stdout(io.StringIO())):
            self.engine._approve_voice_readonly_tool(self.engine._cancel, self.status)
        execute.assert_called_once_with("system_status", {})
        self.ai.memory.audit_tool.assert_any_call("system_status", "failed")

    def test_preview_or_f8_transcript_is_not_terminal_approval(self):
        with (patch.object(SafeToolRegistry, "execute") as execute,
              patch("builtins.input") as input_mock):
            self.engine._handle("f8")
        execute.assert_not_called()
        input_mock.assert_not_called()

    def test_plain_chitchat_does_not_queue_s7_action(self):
        with (patch.object(self.engine, "_speak"),
              patch.object(SafeToolRegistry, "execute") as execute,
              redirect_stdout(io.StringIO())):
            self.engine._process_turn(None, self.engine._cancel, "Halo Satou.")
        self.assertFalse(any(
            tag == "voice_tool_approval" for tag, _ in list(self.engine.events.queue)
        ))
        execute.assert_not_called()

    def test_tool_audit_exception_does_not_allow_extra_execution(self):
        self.ai.memory.audit_tool.side_effect = RuntimeError("synthetic logging failure")
        calls, _, _ = self.invoke(answer="YA")
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
