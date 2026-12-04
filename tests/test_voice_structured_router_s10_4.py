"""S10.4 voice -> F8 transcript confirmation -> typed tool approval.

Tests use fake Whisper transcripts, not a live microphone or Windows UI.
"""
from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.tools.registry import SafeToolRegistry
from satou.tools.structured_router_s10 import StructuredRoute
from satou.voice.engine import VoiceEngine, VoicePhase


class StructuredVoiceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        workspace = Path(folder.name)
        (workspace / "notes.txt").write_text("private text", encoding="utf-8")
        self.settings = SimpleNamespace(
            workspace=workspace, name="Satou", profile=False,
            voice_structured_router_enabled=True,
            structured_tool_router_enabled=True,
            voice_tool_execute=False, voice_tool_preview=False,
            voice_review_all=False, voice_confirmation=True,
            voice_confirm_logprob=-0.85,
            stt_phrase_correction=False, stt_contextual_correction=False,
            llm_streaming=False, tts_backend="windows", piper_model="",
            screen_intent_model="qwen3.5:2b", num_ctx=4096, keep_alive="30m",
            window_inspection_enabled=True, screen_capture_enabled=True,
            screen_ocr_enabled=True, screen_search_mode="fallback",
            screen_search_scope="screen", screen_multi_monitor_enabled=False,
        )
        self.ai = SimpleNamespace(
            settings=self.settings, memory=Mock(), local=Mock(),
            reply=Mock(return_value=("chat", "chat"))
        )
        self.engine = VoiceEngine(self.ai)
        self.engine.phase = VoicePhase.PROCESSING

    def events_of(self, name):
        return [payload for kind, payload in list(self.engine.events.queue) if kind == name]

    def listen(self, text):
        with patch.object(self.engine, "_transcribe", return_value=text), \
             redirect_stdout(io.StringIO()):
            self.engine._process_turn(b"audio", self.engine._cancel)

    def confirmed(self, text):
        with redirect_stdout(io.StringIO()):
            self.engine._process_turn(None, self.engine._cancel, text)

    def test_microphone_intent_must_get_f8_before_model_or_tools(self):
        with patch("satou.tools.structured_router_s10.propose_structured_route") as planner, \
             patch.object(SafeToolRegistry, "execute") as execute:
            self.listen("Satou, di mana tombol Save?")
        self.assertEqual(self.events_of("confirm_required"), ["Satou, di mana tombol Save?"])
        self.assertEqual(self.events_of("voice_structured_approval"), [])
        planner.assert_not_called()
        execute.assert_not_called()

    def test_f8_event_confirms_transcript_without_authorizing_tool(self):
        # Exercise the real F8 state transition, suppress only thread startup.
        self.engine._pending_transcript = "Cek status komputer"
        self.engine.phase = VoicePhase.CONFIRMING
        with patch("threading.Thread.start") as start, \
             patch("builtins.input") as typed, \
             patch.object(SafeToolRegistry, "execute") as execute:
            self.engine._handle("f8")
        start.assert_called_once()
        typed.assert_not_called()
        execute.assert_not_called()
        self.assertEqual(self.engine.phase, VoicePhase.PROCESSING)

    def test_esc_cancels_pending_transcript_without_tool(self):
        self.engine._pending_transcript = "Cek status komputer"
        self.engine.phase = VoicePhase.CONFIRMING
        with patch("builtins.input") as typed, \
             patch.object(SafeToolRegistry, "execute") as execute:
            self.engine._handle("esc")
        self.assertIsNone(self.engine._pending_transcript)
        typed.assert_not_called()
        execute.assert_not_called()

    def test_observed_cek_error_voice_requires_f8(self):
        from satou.tools.structured_router_s10 import route_candidate
        self.assertEqual(route_candidate("Cek error di layar."), "screen")
        with patch("satou.tools.structured_router_s10.propose_structured_route") as planner, \
             patch.object(SafeToolRegistry, "execute") as execute:
            self.listen("Cek error di layar.")
        self.assertEqual(self.events_of("confirm_required"), ["Cek error di layar."])
        planner.assert_not_called()
        execute.assert_not_called()

    def test_f7_waits_for_spoken_confirmation_before_terminal_input(self):
        self.engine.phase = VoicePhase.CONFIRMING
        self.engine._pending_transcript = "Cari pegs error di layar."
        self.engine._confirmation_worker = Mock()
        self.engine._confirmation_worker.is_alive.side_effect = [True, False]
        with patch("satou.voice.transcript_editor.edit_pending_transcript",
                   return_value="Cari teks error di layar.") as editor, \
             redirect_stdout(io.StringIO()):
            self.engine._handle("f7")
        self.engine._confirmation_worker.join.assert_called_once_with(timeout=12.0)
        editor.assert_called_once()
        self.assertEqual(self.engine._pending_transcript, "Cari teks error di layar.")

    def test_f7_stuck_audio_keeps_confirmation_without_editor(self):
        self.engine.phase = VoicePhase.CONFIRMING
        self.engine._pending_transcript = "Cari pegs error di layar."
        self.engine._confirmation_worker = Mock()
        self.engine._confirmation_worker.is_alive.return_value = True
        with patch("satou.voice.transcript_editor.edit_pending_transcript") as editor, \
             redirect_stdout(io.StringIO()):
            self.engine._handle("f7")
        editor.assert_not_called()
        self.assertEqual(self.engine._pending_transcript, "Cari pegs error di layar.")
        self.assertEqual(self.engine.phase, VoicePhase.CONFIRMING)

    def test_s10_5_voice_reference_requires_f8_then_consent(self):
        from satou.tools.screen_followup_s10 import assistant_screen_context
        self.settings.contextual_screen_followups_enabled = True
        assistant_screen_context(self.ai).remember_found_target("Error")
        text = "Cari teks yang sama di jendela ini"
        with patch("satou.tools.structured_router_s10.propose_structured_route") as planner, \
             patch.object(SafeToolRegistry, "execute") as execute:
            self.listen(text)
        self.assertEqual(self.events_of("confirm_required"), [text])
        planner.assert_not_called()
        execute.assert_not_called()
        self.confirmed(text)
        queued = self.events_of("voice_structured_approval")
        self.assertEqual(len(queued), 1)
        self.assertEqual(queued[0][1].arguments, {"query": "Error"})
        with patch("builtins.input", return_value="tidak"), \
             patch("satou.cli.handle_command") as screen_cmd, \
             redirect_stdout(io.StringIO()):
            self.engine._handle("voice_structured_approval", queued[0])
        screen_cmd.assert_not_called()

    def test_s10_5_missing_reference_fails_closed_not_chat(self):
        self.settings.contextual_screen_followups_enabled = True
        text = "Cari yang sama di jendela ini"
        self.listen(text)
        self.assertEqual(self.events_of("confirm_required"), [text])
        self.confirmed(text)
        self.assertEqual(self.events_of("voice_structured_approval"), [])
        self.ai.reply.assert_not_called()

    def test_s10_5_opt_out_keeps_followup_as_chat(self):
        self.settings.contextual_screen_followups_enabled = False
        text = "Cari yang sama di jendela ini"
        with patch.object(self.engine, "_speak"), redirect_stdout(io.StringIO()):
            self.listen(text)
        self.assertEqual(self.events_of("voice_structured_approval"), [])
        # With S10.5 disabled the usual voice/chat path is unchanged.
        self.ai.reply.assert_called_once_with(text)

    def test_f8_confirmed_screen_request_only_queues_proposal(self):
        proposal = StructuredRoute("screen_find", {"query": "Save"}, "UI")
        with patch("satou.tools.structured_router_s10.propose_structured_route",
                   return_value=proposal), \
             patch.object(SafeToolRegistry, "execute") as execute, \
             patch("satou.tools.unified_screen_search.unified_screen_search") as scan:
            self.confirmed("Satou, di mana tombol Save?")
        self.assertEqual(len(self.events_of("voice_structured_approval")), 1)
        scan.assert_not_called()
        execute.assert_not_called()

    def test_audio_confirmation_finishes_before_terminal_target_prompt(self):
        proposal = StructuredRoute("screen_find", {"query": "Error"}, "UI")
        # A real F8 cancels speech, but the synthesizer may still be alive.
        spoken_worker = Mock()
        spoken_worker.is_alive.side_effect = [True, False]
        self.engine._confirmation_worker = spoken_worker
        self.engine._confirmation_cancel.clear()
        with patch("builtins.input", return_value="tidak") as typed, \
             patch("satou.cli.handle_command") as cli, \
             redirect_stdout(io.StringIO()):
            self.engine._handle(
                "voice_structured_approval", (self.engine._cancel, proposal)
            )
        spoken_worker.join.assert_called_once_with(timeout=12.0)
        self.assertTrue(self.engine._confirmation_cancel.is_set())
        typed.assert_called_once()
        cli.assert_not_called()

    def test_stuck_confirmation_audio_blocks_all_terminal_approvals(self):
        proposal = StructuredRoute("screen_find", {"query": "Error"}, "UI")
        spoken_worker = Mock()
        spoken_worker.is_alive.return_value = True
        self.engine._confirmation_worker = spoken_worker
        with patch("builtins.input") as typed, \
             patch("satou.cli.handle_command") as cli, \
             patch.object(SafeToolRegistry, "execute") as execute, \
             redirect_stdout(io.StringIO()):
            self.engine._handle(
                "voice_structured_approval", (self.engine._cancel, proposal)
            )
        spoken_worker.join.assert_called_once_with(timeout=12.0)
        typed.assert_not_called()
        cli.assert_not_called()
        execute.assert_not_called()

    def test_rejected_screen_target_never_reads_ui(self):
        proposal = StructuredRoute("screen_find", {"query": "Save"}, "UI")
        with patch("builtins.input", return_value="tidak"), \
             patch("satou.cli.handle_command") as cli, \
             redirect_stdout(io.StringIO()):
            self.engine._handle(
                "voice_structured_approval", (self.engine._cancel, proposal)
            )
        cli.assert_not_called()

    def test_accepted_target_still_requires_separate_screen_ya(self):
        proposal = StructuredRoute("screen_find", {"query": "Save"}, "UI")
        with patch("builtins.input", side_effect=["TARGET", "tidak"]), \
             patch("satou.tools.unified_screen_search.unified_screen_search") as scan, \
             redirect_stdout(io.StringIO()):
            self.engine._handle(
                "voice_structured_approval", (self.engine._cancel, proposal)
            )
        scan.assert_not_called()

    def test_only_exact_ya_runs_read_tool(self):
        proposal = StructuredRoute("system_status", {}, "status")
        for value in ("ya", "YA ", "", "F8", "tidak"):
            with self.subTest(value=value), \
                 patch("builtins.input", return_value=value), \
                 patch.object(SafeToolRegistry, "execute") as execute, \
                 redirect_stdout(io.StringIO()):
                self.engine._handle(
                    "voice_structured_approval", (self.engine._cancel, proposal)
                )
            execute.assert_not_called()
        with patch("builtins.input", return_value="YA"), \
             patch.object(SafeToolRegistry, "execute",
                          return_value={"os": "Windows"}) as execute, \
             redirect_stdout(io.StringIO()):
            self.engine._handle(
                "voice_structured_approval", (self.engine._cancel, proposal)
            )
        execute.assert_called_once_with("system_status", {})

    def test_forged_screen_payload_cannot_turn_into_cli_command(self):
        bad = StructuredRoute("screen_find", {
            "query": 'Save" /open https://example.com'}, "fake")
        with patch("builtins.input") as typed, \
             patch("satou.cli.handle_command") as cli, \
             redirect_stdout(io.StringIO()):
            self.engine._handle(
                "voice_structured_approval", (self.engine._cancel, bad)
            )
        typed.assert_not_called()
        cli.assert_not_called()

    def test_unsafe_compound_does_not_call_planner_or_execute(self):
        with patch("satou.tools.structured_router_s10.propose_structured_route") as planner, \
             patch.object(SafeToolRegistry, "execute") as execute:
            self.listen("Cari tombol Save lalu klik di layar")
        self.assertEqual(self.events_of("voice_structured_approval"), [])
        planner.assert_not_called()
        execute.assert_not_called()

    def test_escape_stale_cancelled_and_forged_event_rejected(self):
        proposal = StructuredRoute("system_status", {}, "status")
        previous = self.engine._cancel
        self.engine._cancel.set()
        with patch("builtins.input") as typed, \
             patch.object(SafeToolRegistry, "execute") as execute:
            self.engine._handle("voice_structured_approval", (previous, proposal))
        typed.assert_not_called()
        execute.assert_not_called()
        self.engine._cancel.clear()
        with patch("builtins.input") as typed, \
             patch.object(SafeToolRegistry, "execute") as execute:
            self.engine._handle("voice_structured_approval", (self.engine._cancel, {"tool": "system_status"}))
        typed.assert_not_called()
        execute.assert_not_called()

    def test_opt_out_does_not_intercept_original_voice_chat(self):
        self.settings.voice_structured_router_enabled = False
        with patch.object(self.engine, "_speak"), \
             redirect_stdout(io.StringIO()):
            self.listen("Halo Satou")
        self.ai.reply.assert_called_once_with("Halo Satou")
        self.assertEqual(self.events_of("voice_structured_approval"), [])

    def test_voice_confirmation_disabled_fails_closed_for_s10_4(self):
        self.settings.voice_confirmation = False
        self.listen("Satou, di mana tombol Save?")
        self.assertEqual(self.events_of("voice_structured_approval"), [])


if __name__ == "__main__":
    unittest.main()
