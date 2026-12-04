"""H16: opt-in file read provenance integrated into actual CLI/VoiceEngine.

No OS reads, model calls, microphone, or screen access. All candidate
tool execution is mocked; default feature flag remains OFF.
"""
from __future__ import annotations

import io
import queue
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
from satou.voice.engine import VoiceEngine, VoicePhase


class H16PathRuntimeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.settings = SimpleNamespace(
            workspace=self.root, read_file_provenance_guard_enabled=True,
            structured_tool_router_enabled=True,
            voice_structured_router_enabled=True,
            voice_tool_execute=False, voice_tool_preview=False,
            voice_review_all=False, voice_confirmation=True,
            stt_contextual_correction=False, stt_phrase_correction=False,
            voice_confirm_logprob=-0.85, llm_streaming=False,
            tts_backend="windows", piper_model="",
            chat_model="fake-model", screen_intent_model="fake-model",
            num_ctx=4096, keep_alive="30m", profile=False,
            name="Satou",
        )
        self.ai = SimpleNamespace(settings=self.settings,
                                  local=Mock(), memory=Mock(),
                                  reply=Mock(return_value=("Halo", "chat")))
        self.engine = VoiceEngine(self.ai)
        self.engine.phase = VoicePhase.PROCESSING
        self.plan = StructuredRoute("read_workspace_file",
                                    {"path": "notes.txt"}, "mock")
        self.request = "Tampilkan isi file notes.txt"

    def route(self, request=None, plan=None, approval="YA"):
        if request is None:
            request = self.request
        if plan is None:
            plan = self.plan
        with (patch("satou.tools.structured_router_s10.propose_structured_route",
                    return_value=plan),
              patch("builtins.input", return_value=approval) as typed,
              patch.object(SafeToolRegistry, "execute",
                           return_value={"path": "notes.txt", "content": "synthetic"}) as execute,
              redirect_stdout(io.StringIO()) as output):
            self.assertTrue(handle_command("/route " + request, self.ai))
        return typed.call_count, execute.call_args_list, output.getvalue()

    def ask(self, request=None, plan=None, approval="YA"):
        if request is None:
            request = self.request
        if plan is None:
            plan = ToolProposal("read_workspace_file", {"path": "notes.txt"}, "mock")
        with (patch("satou.cli.propose_tool", return_value=plan),
              patch("builtins.input", return_value=approval) as typed,
              patch.object(SafeToolRegistry, "execute",
                           return_value={"path": "notes.txt", "content": "synthetic"}) as execute,
              redirect_stdout(io.StringIO()) as output):
            self.assertTrue(handle_command("/ask " + request, self.ai))
        return typed.call_count, execute.call_args_list, output.getvalue()

    def voice(self, request=None, plan=None, approval="YA"):
        if request is None:
            request = self.request
        if plan is None:
            plan = self.plan
        with (patch.object(self.engine, "_stop_confirmation_audio"),
              patch.object(self.engine, "_await_confirmation_audio_idle",
                           return_value=True),
              patch("builtins.input", return_value=approval) as typed,
              patch.object(SafeToolRegistry, "execute",
                           return_value={"path": "notes.txt", "content": "synthetic"}) as execute,
              redirect_stdout(io.StringIO()) as output):
            self.engine._approve_voice_structured_tool(
                self.engine._cancel, plan, request
            )
        return typed.call_count, execute.call_args_list, output.getvalue()

    def test_guarded_route_requires_user_to_name_the_exact_file(self):
        prompts, calls, _ = self.route()
        self.assertEqual(prompts, 1)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0].args,
                         ("read_workspace_file", {"path": "notes.txt"}))

    def test_guarded_route_rejects_model_hallucinated_file_before_prompt(self):
        prompts, calls, output = self.route("Tampilkan isi file report.txt")
        self.assertEqual(prompts, 0)
        self.assertEqual(calls, [])
        self.assertIn("H16:", output)

    def test_guarded_route_metalinguistic_instruction_never_runs(self):
        for request in (
            "Tampilkan isi file notes.txt hanyalah contoh kalimat.",
            "Jangan baca isi file notes.txt.",
            "Temanku berkata tampilkan isi file notes.txt.",
        ):
            with self.subTest(request=request):
                prompts, calls, _ = self.route(request)
                self.assertEqual(prompts, 0)
                self.assertEqual(calls, [])

    def test_guarded_route_other_tools_are_unchanged(self):
        plan = StructuredRoute("system_status", {}, "safe")
        typed, calls, _ = self.route(
            request="Cek status komputer.", plan=plan
        )
        self.assertEqual(typed, 1)
        self.assertEqual(len(calls), 1)

    def test_guarded_ask_needs_exact_path_and_typed_consent(self):
        allowed = self.ask()
        self.assertEqual(allowed[0], 1)
        self.assertEqual(len(allowed[1]), 1)
        self.assertEqual(self.ask(approval="tidak")[1], [])
        rejected = self.ask(request="Tampilkan isi file random.txt")
        self.assertEqual(rejected[0], 0)
        self.assertEqual(rejected[1], [])

    def test_guarded_ask_still_rejects_unrelated_file_proposal(self):
        proposals = (
            ToolProposal("read_workspace_file", {"path": "notes.txt.bak"}, "bad"),
            ToolProposal("read_workspace_file", {"path": "else.txt"}, "bad"),
        )
        for plan in proposals:
            with self.subTest(plan=plan):
                prompts, calls, _ = self.ask(plan=plan)
                self.assertEqual(prompts, 0)
                self.assertEqual(calls, [])

    def test_voice_guard_accepts_grounded_transcript_and_exact_ya(self):
        prompts, calls, _ = self.voice()
        self.assertEqual(prompts, 1)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0].args,
                         ("read_workspace_file", {"path": "notes.txt"}))
        self.assertEqual(self.voice(approval="F8")[1], [])

    def test_voice_guard_blocks_missing_transcript_before_terminal(self):
        typed, calls, _ = self.voice(request=None)
        # Explicitly invoke with the optional source absent instead of the
        # helper's default request.
        with (patch.object(self.engine, "_stop_confirmation_audio"),
              patch.object(self.engine, "_await_confirmation_audio_idle",
                           return_value=True),
              patch("builtins.input") as prompt,
              patch.object(SafeToolRegistry, "execute") as execute,
              redirect_stdout(io.StringIO())):
            self.engine._approve_voice_structured_tool(
                self.engine._cancel, self.plan
            )
        prompt.assert_not_called()
        execute.assert_not_called()
        self.assertEqual(typed, 1)
        self.assertEqual(len(calls), 1)

    def test_voice_guard_rejects_changed_or_quoted_transcript(self):
        for text in (
            "Tampilkan isi file other.txt",
            "Tampilkan isi file notes.txt adalah contoh kalimat",
            "Jangan baca isi file notes.txt",
        ):
            with self.subTest(text=text):
                prompts, calls, _ = self.voice(request=text)
                self.assertEqual(prompts, 0)
                self.assertEqual(calls, [])

    def test_old_behavior_is_preserved_when_flag_is_off(self):
        self.settings.read_file_provenance_guard_enabled = False
        prompts, calls, _ = self.route("Tampilkan isi file unrelated.txt")
        self.assertEqual(prompts, 1)
        self.assertEqual(len(calls), 1)
        prompts, calls, _ = self.ask(request="Baca file unrelated.txt")
        self.assertEqual(prompts, 1)
        self.assertEqual(len(calls), 1)
        with (patch.object(self.engine, "_stop_confirmation_audio"),
              patch.object(self.engine, "_await_confirmation_audio_idle",
                           return_value=True),
              patch("builtins.input", return_value="YA"),
              # VoiceEngine prints the JSON tool result; an unconfigured
              # MagicMock cannot be serialized by json.dumps().
              patch.object(SafeToolRegistry, "execute",
                           return_value={"path": "notes.txt",
                                         "content": "synthetic"}) as execute,
              redirect_stdout(io.StringIO())):
            self.engine._approve_voice_structured_tool(self.engine._cancel, self.plan)
        execute.assert_called_once_with("read_workspace_file", {"path": "notes.txt"})

    def test_f8_confirmed_transcript_is_carried_with_opted_in_voice_event(self):
        with (patch("satou.tools.structured_router_s10.propose_structured_route",
                    return_value=self.plan),
              patch("satou.tools.screen_followup_s10.assistant_screen_context",
                    return_value=None),
              patch.object(SafeToolRegistry, "execute") as execute,
              redirect_stdout(io.StringIO())):
            self.engine._process_turn(None, self.engine._cancel,
                                      confirmed_text=self.request)
        execute.assert_not_called()
        events = list(self.engine.events.queue)
        proposals = [data for kind, data in events
                     if kind == "voice_structured_approval"]
        self.assertEqual(len(proposals), 1)
        self.assertEqual(len(proposals[0]), 3)
        self.assertIs(proposals[0][0], self.engine._cancel)
        self.assertEqual(proposals[0][2], self.request)

    def test_legacy_voice_event_shape_remains_two_items_when_disabled(self):
        self.settings.read_file_provenance_guard_enabled = False
        with (patch("satou.tools.structured_router_s10.propose_structured_route",
                    return_value=self.plan),
              patch("satou.tools.screen_followup_s10.assistant_screen_context",
                    return_value=None),
              patch.object(SafeToolRegistry, "execute") as execute,
              redirect_stdout(io.StringIO())):
            self.engine._process_turn(None, self.engine._cancel,
                                      confirmed_text=self.request)
        execute.assert_not_called()
        proposals = [data for kind, data in list(self.engine.events.queue)
                     if kind == "voice_structured_approval"]
        self.assertEqual(len(proposals), 1)
        self.assertEqual(len(proposals[0]), 2)

    def test_voice_event_handler_denies_missing_source_when_flag_on(self):
        with (patch.object(self.engine, "_stop_confirmation_audio"),
              patch.object(self.engine, "_await_confirmation_audio_idle",
                           return_value=True),
              patch("builtins.input") as prompt,
              patch.object(SafeToolRegistry, "execute") as execute,
              redirect_stdout(io.StringIO())):
            self.engine._handle(
                "voice_structured_approval", (self.engine._cancel, self.plan)
            )
        prompt.assert_not_called()
        execute.assert_not_called()

    def test_voice_event_handler_accepts_grounded_three_item_payload(self):
        with (patch.object(self.engine, "_stop_confirmation_audio"),
              patch.object(self.engine, "_await_confirmation_audio_idle",
                           return_value=True),
              patch("builtins.input", return_value="YA"),
              patch.object(SafeToolRegistry, "execute",
                           return_value={"path": "notes.txt", "content": "synthetic"}) as execute,
              redirect_stdout(io.StringIO())):
            self.engine._handle(
                "voice_structured_approval",
                (self.engine._cancel, self.plan, self.request)
            )
        execute.assert_called_once_with("read_workspace_file", {"path": "notes.txt"})


if __name__ == "__main__":
    unittest.main()
