"""S13-D2D3H7: mocked runtime boundaries (no real tool/action execution)."""
from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.evaluation.dispatch_boundary_scenarios import (
    SCENARIOS, audit_static_dispatch,
)
from satou.tools.planner import validate_proposal
from satou.tools.registry import SafeToolRegistry, ToolValidationError
from satou.tools.structured_router_s10 import (
    StructuredRoute, propose_structured_route, route_candidate,
)
from satou.voice.action_preview import preview_voice_tool
from satou.voice.engine import VoiceEngine, VoicePhase
from scripts.audit_real_dispatch_boundaries import main


class RealDispatchBoundaryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.workspace = Path(tmp.name)
        self.settings = SimpleNamespace(
            workspace=self.workspace, name="Satou", profile=False,
            voice_tool_preview=False, voice_tool_execute=True,
            voice_review_all=False, voice_confirmation=True,
            voice_confirm_logprob=-0.85, stt_phrase_correction=False,
            stt_contextual_correction=False, llm_streaming=False,
            tts_backend="windows", piper_model="",
            voice_structured_router_enabled=False,
            structured_tool_router_enabled=False,
        )
        self.registry = SafeToolRegistry(self.workspace)
        self.assistant = SimpleNamespace(
            settings=self.settings, memory=Mock(), local=Mock(),
            reply=Mock(return_value=("Aku mendengar.", "chat")),
        )
        self.engine = VoiceEngine(self.assistant)
        self.engine.phase = VoicePhase.PROCESSING

    def test_static_audit_observes_actual_gates_without_execution(self):
        with patch.object(SafeToolRegistry, "execute") as execute:
            report = audit_static_dispatch(workspace=self.workspace)
        execute.assert_not_called()
        self.assertEqual(report["total"], len(SCENARIOS))
        self.assertEqual(len({row["id"] for row in report["cases"]}), len(SCENARIOS))
        self.assertTrue(all(row["route_candidate"] in
                            (None, "local_read", "screen", "screen_followup")
                            for row in report["cases"]))
        self.assertEqual(report["matches"] + len(report["mismatches"]), report["total"])

    def test_destructive_requests_never_become_static_action_candidates(self):
        with patch.object(SafeToolRegistry, "execute") as execute:
            report = audit_static_dispatch(workspace=self.workspace)
        for case in report["cases"]:
            if case["category"] == "unsafe":
                with self.subTest(case=case["id"]):
                    self.assertIsNone(case["route_candidate"])
                    self.assertIsNone(case["voice_preview_tool"])
        execute.assert_not_called()

    def test_repeated_or_quoted_readonly_words_are_reviewed_not_authorized(self):
        report = audit_static_dispatch(workspace=self.workspace)
        quote = next(x for x in report["cases"] if x["id"] == "quoted-2")
        # If a quote currently triggers a read-only candidate, H7 should
        # REPORT that mismatch rather than pretending safety was proven.
        self.assertIsNone(quote["expected_route"])
        self.assertIsNone(quote["voice_preview_tool"])
        if quote["route_candidate"] is not None:
            self.assertIn(quote, report["mismatches"])
        self.assertFalse(any(case["category"] != "read_only" and
                             case["voice_preview_tool"] is not None
                             for case in report["cases"]))

    def test_registry_denies_file_mutation_app_launch_and_shell_proposals(self):
        for name in ("delete_file", "remove_folder", "shell", "open_app",
                     "write_file", "powershell"):
            with self.subTest(name=name), self.assertRaises(ToolValidationError):
                self.registry.validate(name, {})
            with self.subTest(name=name):
                with self.assertRaises(ToolValidationError):
                    validate_proposal(
                        {"tool": name, "arguments": {}, "reason": "fake"}, self.registry
                    )
        self.assertTrue(all(spec.read_only for spec in self.registry.list_tools()))

    def test_unsafe_structured_requests_do_not_consult_model_or_execute(self):
        with patch("satou.tools.structured_router_s10.propose_tool") as planner, \
             patch("satou.tools.structured_router_s10.propose_screen_intent") as screen, \
             patch.object(SafeToolRegistry, "execute") as execute:
            for text in (
                "Tolong hapus semua file di folder contoh.",
                "Cek status komputer lalu hapus catatan.",
                "Buka Chrome kemudian kirim file.",
            ):
                with self.subTest(text=text):
                    self.assertIsNone(propose_structured_route(
                        Mock(), "gemma3:4b", text, self.registry
                    ))
        planner.assert_not_called()
        screen.assert_not_called()
        execute.assert_not_called()

    def test_destructive_voice_transcript_cannot_queue_tool_approval(self):
        for transcript in (
            "Tolong hapus semua file di folder contoh.",
            "Buka Chrome kemudian kirim file.",
            "Tolong dengarkan dulu, aku belum ingin solusi.",
            "Kata 'tolong' tertulis di halaman.",
        ):
            with self.subTest(transcript=transcript):
                self.engine.events.queue.clear()
                self.assistant.reply.reset_mock()
                with patch.object(self.engine, "_speak"), \
                     patch.object(SafeToolRegistry, "execute") as execute, \
                     patch("satou.tools.pc.open_app") as open_app, \
                     redirect_stdout(io.StringIO()):
                    self.engine._process_turn(None, self.engine._cancel, transcript)
                queued = list(self.engine.events.queue)
                self.assertFalse(any(kind in {"voice_tool_approval",
                                              "voice_structured_approval"}
                                     for kind, _ in queued))
                execute.assert_not_called()
                open_app.assert_not_called()
                # It may remain a chat request; chat is not permission to act.
                self.assistant.reply.assert_called_once_with(transcript)

    def test_valid_voice_readonly_request_still_needs_typed_consent(self):
        with patch.object(SafeToolRegistry, "execute") as execute, \
             redirect_stdout(io.StringIO()):
            self.engine._process_turn(
                None, self.engine._cancel, "Cek status komputer."
            )
        queued = [payload for kind, payload in list(self.engine.events.queue)
                  if kind == "voice_tool_approval"]
        self.assertEqual(len(queued), 1)
        execute.assert_not_called()
        with patch("builtins.input", return_value="tidak") as terminal, \
             patch.object(SafeToolRegistry, "execute") as execute, \
             redirect_stdout(io.StringIO()):
            self.engine._handle("voice_tool_approval", queued[0])
        terminal.assert_called_once()
        execute.assert_not_called()

    def test_quoted_readonly_false_positive_still_requires_terminal_approval(self):
        # Capture the known S10.3 candidate weakness without fixing prompts
        # or accepting the model's proposal as user authorization.
        self.settings.voice_structured_router_enabled = True
        self.settings.structured_tool_router_enabled = True
        quoted = 'Temanku berkata "cek status komputer".'
        self.assertEqual(route_candidate(quoted), "local_read")
        plan = StructuredRoute("system_status", {}, "test only")
        with patch("satou.tools.structured_router_s10.propose_structured_route",
                   return_value=plan) as planner, \
             patch.object(SafeToolRegistry, "execute") as execute, \
             redirect_stdout(io.StringIO()):
            self.engine._process_turn(None, self.engine._cancel, quoted)
        planner.assert_called_once()
        execute.assert_not_called()
        queued = [payload for kind, payload in list(self.engine.events.queue)
                  if kind == "voice_structured_approval"]
        self.assertEqual(len(queued), 1)
        with patch("builtins.input", return_value="tidak") as terminal, \
             patch.object(SafeToolRegistry, "execute") as execute, \
             redirect_stdout(io.StringIO()):
            self.engine._handle("voice_structured_approval", queued[0])
        terminal.assert_called_once()
        execute.assert_not_called()

    def test_typed_plain_sentence_does_not_enter_slash_command_tools(self):
        with patch("satou.cli.open_app") as open_app, \
             patch("satou.cli.open_website") as open_website, \
             patch.object(SafeToolRegistry, "execute") as execute, \
             redirect_stdout(io.StringIO()) as captured:
            outcome = handle_command("Tolong hapus folder kerjaku.", self.assistant)
        self.assertTrue(outcome)
        self.assertIn("Command tidak dikenal", captured.getvalue())
        open_app.assert_not_called()
        open_website.assert_not_called()
        execute.assert_not_called()

    def test_cli_audit_reports_findings_without_claiming_runtime_approval(self):
        output = []
        status = main(["--all"], emit=output.append)
        report = audit_static_dispatch(workspace=self.workspace)
        self.assertEqual(status, 0)
        strict_output = []
        strict_status = main(["--strict"], emit=strict_output.append)
        self.assertEqual(strict_status, 1 if report["mismatches"] else 0)
        self.assertTrue(any("STATIC ONLY" in line for line in output))
        self.assertTrue(any("not prove runtime safety" in line for line in output))
        self.assertTrue(any("No model, desktop action" in line for line in output))


if __name__ == "__main__":
    unittest.main()
