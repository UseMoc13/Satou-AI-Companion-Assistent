"""S7.2 voice: explicit terminal-only approval, read-only execution."""
from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.tools.registry import SafeToolRegistry
from satou.voice.engine import VoiceEngine, VoicePhase


class VoiceToolExecutionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        workspace = Path(tmp.name)
        (workspace / "readme.txt").write_text("No secrets here", encoding="utf-8")
        self.settings = SimpleNamespace(
            name="Satou", workspace=workspace, profile=False,
            voice_tool_preview=False, voice_tool_execute=True,
            voice_review_all=False, voice_confirmation=True,
            voice_confirm_logprob=-0.85, stt_phrase_correction=False,
            stt_contextual_correction=False, llm_streaming=False,
            tts_backend="windows", piper_model="",
        )
        self.memory = Mock()
        self.assistant = SimpleNamespace(
            settings=self.settings, memory=self.memory,
            reply=Mock(return_value=("Halo", "chat")),
        )
        self.engine = VoiceEngine(self.assistant)
        self.engine.phase = VoicePhase.PROCESSING

    def request(self, transcript):
        with patch.object(self.engine, "_transcribe", return_value=transcript):
            self.engine._process_turn(b"mock", self.engine._cancel)
        events = list(self.engine.events.queue)
        proposals = [payload for kind, payload in events if kind == "voice_tool_approval"]
        return proposals

    def test_tool_request_only_queues_pending_approval(self):
        with patch.object(SafeToolRegistry, "execute") as execute:
            events = self.request("Cek status komputer.")
        self.assertEqual(len(events), 1)
        self.assistant.reply.assert_not_called()
        execute.assert_not_called()

    def test_uppercase_ya_executes_once_after_separate_terminal_prompt(self):
        proposals = self.request("Cek status komputer.")
        with patch("builtins.input", return_value="YA") as typed, \
             patch.object(SafeToolRegistry, "execute", return_value={
                 "os": "Windows", "release": "11", "python": "3.12",
                 "architecture": "AMD64",
             }) as execute, \
             redirect_stdout(io.StringIO()) as output:
            self.engine._handle("voice_tool_approval", proposals[0])
        self.assertIn("Status komputer (hasil tool nyata)", output.getvalue())
        typed.assert_called_once()
        execute.assert_called_once_with("system_status", {})
        self.memory.audit_tool.assert_any_call("system_status", "approved")
        self.memory.audit_tool.assert_any_call("system_status", "completed")

    def test_all_non_exact_approvals_deny_execution(self):
        for answer in ("ya", "Ya", "YES", "YA ", " YA", "", "tidak", "F8"):
            with self.subTest(answer=answer):
                self.engine.events.queue.clear()
                proposals = self.request("Cek status komputer.")
                with patch("builtins.input", return_value=answer), \
                     patch.object(SafeToolRegistry, "execute") as execute, \
                     redirect_stdout(io.StringIO()):
                    self.engine._handle("voice_tool_approval", proposals[0])
                execute.assert_not_called()

    def test_f8_is_never_action_consent(self):
        proposals = self.request("Check status computer.")
        with patch.object(SafeToolRegistry, "execute") as execute:
            self.engine._handle("f8")
        execute.assert_not_called()
        self.assertEqual(len(proposals), 1)

    def test_unsafe_compound_request_never_queues_approval(self):
        for phrase in ("Cek status komputer lalu hapus file",
                       "Lihat daftar files di workspace lalu buka Chrome",
                       "Cek Satou, Computer, Ralu, Hapus While."):
            with self.subTest(phrase=phrase):
                self.engine.events.queue.clear()
                self.assertEqual(self.request(phrase), [])
        self.assistant.reply.assert_not_called()

    def test_observed_jack_status_stt_typo_never_executes_or_calls_llm(self):
        with patch.object(SafeToolRegistry, "execute") as execute:
            proposals = self.request("Jack Status Computer")
        self.assertEqual(proposals, [])
        self.assistant.reply.assert_not_called()
        execute.assert_not_called()

    def test_stale_cancelled_approval_does_not_prompt_or_execute(self):
        proposals = self.request("Cek status komputer.")
        self.engine._cancel.set()
        with patch("builtins.input") as typed, \
             patch.object(SafeToolRegistry, "execute") as execute:
            self.engine._handle("voice_tool_approval", proposals[0])
        typed.assert_not_called()
        execute.assert_not_called()

    def test_opt_out_preserves_preview_only(self):
        self.settings.voice_tool_execute = False
        self.settings.voice_tool_preview = True
        with redirect_stdout(io.StringIO()) as output:
            pending = self.request("Cek status komputer.")
        self.assertEqual(pending, [])
        self.assertIn("BELUM dijalankan", output.getvalue())

    def test_opt_out_both_flags_preserves_chat(self):
        self.settings.voice_tool_execute = False
        self.settings.voice_tool_preview = False
        with patch.object(self.engine, "_speak"), redirect_stdout(io.StringIO()):
            pending = self.request("Halo Satou")
        self.assertEqual(pending, [])
        self.assistant.reply.assert_called_once_with("Halo Satou")

    def test_real_workspace_listing_requires_typed_approval(self):
        proposals = self.request("Lihat daftar files di workspace")
        self.assertEqual(len(proposals), 1)
        with patch("builtins.input", return_value="YA"), \
             redirect_stdout(io.StringIO()) as output:
            self.engine._handle("voice_tool_approval", proposals[0])
        self.assertIn("readme.txt", output.getvalue())
        self.assertNotIn("No secrets here", output.getvalue())
        self.memory.audit_tool.assert_any_call("workspace_files", "completed")

    def test_malicious_forged_event_is_not_a_valid_readonly_tool(self):
        fake = SimpleNamespace(tool="read_workspace_file", arguments={"path": "readme.txt"},
                               description="read")
        with patch("builtins.input", return_value="YA") as typed, \
             patch.object(SafeToolRegistry, "execute") as execute, \
             redirect_stdout(io.StringIO()):
            self.engine._handle("voice_tool_approval", (self.engine._cancel, fake))
        typed.assert_not_called()
        execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
