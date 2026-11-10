"""S7.1 regression: spoken read-only requests are previews, never approvals."""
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
from satou.voice.action_preview import (preview_voice_tool, preview_message,
                                        needs_voice_tool_retry)
from satou.voice.engine import VoiceEngine, VoicePhase


class PreviewRulesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.registry = SafeToolRegistry(Path(self.tmp.name))

    def test_two_exact_readonly_intents(self):
        for utterance, tool in (
            ("Cek status komputer.", "system_status"),
            ("Cek status, computer.", "system_status"),
            ("Cek status computer.", "system_status"),
            ("Check status computer.", "system_status"),
            ("Check status komputer.", "system_status"),
            ("Tolong lihat informasi sistem", "system_status"),
            ("Lihat daftar file di workspace", "workspace_files"),
            ("Lihat daftar files di workspace.", "workspace_files"),
            ("Tampilkan berkas dalam workspace!", "workspace_files"),
        ):
            with self.subTest(utterance=utterance):
                plan = preview_voice_tool(utterance, self.registry)
                self.assertIsNotNone(plan)
                self.assertEqual(plan.tool, tool)
                self.assertEqual(plan.arguments, {})
                self.assertIn("BELUM dijalankan", preview_message(plan))

    def test_rejects_unsafe_and_ambiguous_intents(self):
        for phrase in (
            "Buka Chrome", "Buka Notepad", "Hapus file notes.txt",
            "Jalankan PowerShell", "Baca isi notes.txt", "Kirim email",
            "Cek status komputer dan hapus file",
            "Lihat file di workspace lalu buka Chrome",
            "/tool system_status", "YA", "status komputer",
            "Cek status komputer; YA", "", "A" * 201,
        ):
            with self.subTest(phrase=phrase):
                self.assertIsNone(preview_voice_tool(phrase, self.registry))

    def test_missed_system_status_request_requires_retry_not_llm(self):
        self.assertTrue(needs_voice_tool_retry("Cek status komputar."))
        self.assertTrue(needs_voice_tool_retry("Cek status, computerr."))
        self.assertFalse(needs_voice_tool_retry("Halo Satou"))
        self.assertFalse(needs_voice_tool_retry("Apa itu JavaScript?"))
        self.assertTrue(needs_voice_tool_retry("Di harddafter file di workspace."))
        self.assertTrue(needs_voice_tool_retry("Cek Satou, Computer, Ralu, Hapus While."))
        self.assertTrue(needs_voice_tool_retry("Jack Status Computer"))
        self.assertFalse(needs_voice_tool_retry("Jack sedang bermain game"))
        self.assertTrue(needs_voice_tool_retry("Lihat daftar fail di workspace."))
        self.assertFalse(needs_voice_tool_retry("Lihat video JavaScript"))

    def test_preview_never_reads_files_or_runs_tool(self):
        with patch.object(SafeToolRegistry, "execute") as run:
            plan = preview_voice_tool("Lihat daftar file di workspace", self.registry)
            self.assertIsNotNone(plan)
            preview_message(plan)
            run.assert_not_called()


class VoicePreviewFlowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings = SimpleNamespace(
            name="Satou", workspace=Path(self.tmp.name), profile=False,
            voice_tool_preview=True, voice_review_all=False,
            voice_confirmation=True, voice_confirm_logprob=-0.85,
            stt_phrase_correction=False, stt_contextual_correction=False,
            llm_streaming=False, tts_backend="windows", piper_model="",
        )
        self.assistant = SimpleNamespace(settings=self.settings, reply=Mock(return_value=("Hello", "chat")))
        self.engine = VoiceEngine(self.assistant)
        self.engine.phase = VoicePhase.PROCESSING

    def test_preview_intercepts_without_chat_or_execution(self):
        with patch.object(self.engine, "_transcribe", return_value="Cek status komputer."), \
             patch.object(SafeToolRegistry, "execute") as run, \
             redirect_stdout(io.StringIO()) as output:
            self.engine._process_turn(b"mock", self.engine._cancel)
        self.assertIn("S7.1 pratinjau saja", output.getvalue())
        self.assertIn("BELUM dijalankan", output.getvalue())
        self.assistant.reply.assert_not_called()
        run.assert_not_called()
        self.assertIn("done", [event for event, _ in self.engine.events.queue])

    def test_bilingual_mic_transcript_previews_instead_of_chat(self):
        with patch.object(self.engine, "_transcribe", return_value="Cek status, computer."), \
             patch.object(SafeToolRegistry, "execute") as execute, \
             redirect_stdout(io.StringIO()) as output:
            self.engine._process_turn(b"mock", self.engine._cancel)
        self.assertIn("pratinjau saja: system_status", output.getvalue())
        self.assistant.reply.assert_not_called()
        execute.assert_not_called()

    def test_unrecognized_status_request_fails_closed_without_chat(self):
        with patch.object(self.engine, "_transcribe", return_value="Cek status computerr."), \
             patch.object(SafeToolRegistry, "execute") as execute, \
             redirect_stdout(io.StringIO()) as output:
            self.engine._process_turn(b"mock", self.engine._cancel)
        self.assertIn("Belum ada pemeriksaan", output.getvalue())
        self.assistant.reply.assert_not_called()
        execute.assert_not_called()

    def test_observed_english_and_plural_spoken_variants(self):
        for transcript, expected in (
            ("Check status computer.", "system_status"),
            ("Lihat daftar files di workspace.", "workspace_files"),
        ):
            with self.subTest(transcript=transcript):
                self.assistant.reply.reset_mock()
                with patch.object(self.engine, "_transcribe", return_value=transcript), \
                     patch.object(SafeToolRegistry, "execute") as execute, \
                     redirect_stdout(io.StringIO()) as output:
                    self.engine._process_turn(b"mock", self.engine._cancel)
                self.assertIn("pratinjau saja: " + expected, output.getvalue())
                self.assistant.reply.assert_not_called()
                execute.assert_not_called()

    def test_unreadable_workspace_and_mixed_delete_fail_closed(self):
        for transcript in (
            "Di harddafter file di workspace.",
            "Cek Satou, Computer, Ralu, Hapus While.",
            "Cek status komputer, lalu hapus file.",
        ):
            with self.subTest(transcript=transcript):
                self.assistant.reply.reset_mock()
                with patch.object(self.engine, "_transcribe", return_value=transcript), \
                     patch.object(SafeToolRegistry, "execute") as execute, \
                     redirect_stdout(io.StringIO()) as output:
                    self.engine._process_turn(b"mock", self.engine._cancel)
                self.assertIn("Belum ada pemeriksaan", output.getvalue())
                self.assertNotIn("pratinjau saja", output.getvalue())
                self.assistant.reply.assert_not_called()
                execute.assert_not_called()

    def test_uncertain_transcript_requires_f8_before_preview(self):
        def transcribe(_):
            self.engine._last_stt_score = -0.99
            return "Cek status komputer."
        with patch.object(self.engine, "_transcribe", side_effect=transcribe), \
             patch.object(SafeToolRegistry, "execute") as run, \
             redirect_stdout(io.StringIO()) as output:
            self.engine._process_turn(b"mock", self.engine._cancel)
        self.assertNotIn("S7.1 pratinjau saja", output.getvalue())
        self.assertIn("confirm_required", [event for event, _ in self.engine.events.queue])
        run.assert_not_called()
        self.assistant.reply.assert_not_called()

    def test_f8_confirms_text_but_still_never_approves_tool(self):
        def transcribe(_):
            self.engine._last_stt_score = -0.99
            return "Cek status komputer."
        with patch.object(self.engine, "_transcribe", side_effect=transcribe), \
             patch.object(SafeToolRegistry, "execute") as run, \
             redirect_stdout(io.StringIO()) as output:
            self.engine._process_turn(b"mock", self.engine._cancel)
            self.engine._handle("confirm_required", "Cek status komputer.")
            self.assertEqual(self.engine.phase, VoicePhase.CONFIRMING)
            self.engine._handle("f8")
            self.engine._worker.join(timeout=3)
        self.assertIn("BELUM dijalankan", output.getvalue())
        run.assert_not_called()
        self.assistant.reply.assert_not_called()

    def test_disabled_preview_keeps_ordinary_conversation(self):
        self.settings.voice_tool_preview = False
        with patch.object(self.engine, "_transcribe", return_value="Cek status komputer."), \
             patch.object(self.engine, "_speak"), \
             redirect_stdout(io.StringIO()):
            self.engine._process_turn(b"mock", self.engine._cancel)
        self.assistant.reply.assert_called_once_with("Cek status komputer.")


if __name__ == "__main__":
    unittest.main()
