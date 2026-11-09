"""E5g-d2b: regression coverage for focus confusion and queued F7 input.

Offline: fake Windows console, no mic, real keyboard hooks, Ollama, network,
persistent memory, actual typing, shell commands or audio generation.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import sys
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.voice.engine import VoiceEngine, VoicePhase


def make_engine(*, typed=True):
    settings = SimpleNamespace(
        name="Satou", profile=False,
        voice_confirmation=True,
        voice_spoken_confirmation=False,
        voice_typed_correction_enabled=typed,
        stt_phrase_correction=False,
        tts_backend="windows", piper_model="",
        llm_streaming=False,
    )
    assistant = SimpleNamespace(
        settings=settings, reply=Mock(return_value=("OK", "chat")),
    )
    engine = VoiceEngine(assistant)
    engine.phase = VoicePhase.PROCESSING
    return engine, assistant


def enter_typing(engine):
    with redirect_stdout(io.StringIO()):
        engine._handle("confirm_required", "Apakah kamu tahu game zeler?")
        engine._handle("f7")
    return engine


class F7ConsoleFocusTests(unittest.TestCase):
    def test_f7_mode_shows_focus_instruction_immediately(self):
        e, a = make_engine()
        with redirect_stdout(io.StringIO()) as out:
            e._handle("confirm_required", "zeler")
            e._handle("f7")
        self.assertIn("Pastikan jendela PowerShell/terminal Satou aktif", out.getvalue())
        self.assertEqual(e.phase, VoicePhase.TYPING_CORRECTION)
        a.reply.assert_not_called()

    def test_no_input_shows_one_reminder_without_cancelling(self):
        e, a = make_engine()
        enter_typing(e)
        e._typed_input_started = time.monotonic() - 8.0
        fake = SimpleNamespace(kbhit=lambda: False, getwch=Mock())
        with patch.dict(sys.modules, {"msvcrt": fake}), redirect_stdout(io.StringIO()) as out:
            e._poll_typed_correction()
            e._poll_typed_correction()
        self.assertEqual(out.getvalue().count("Belum ada ketikan masuk"), 1)
        self.assertEqual(e.phase, VoicePhase.TYPING_CORRECTION)
        self.assertEqual(e._pending_transcript, "Apakah kamu tahu game zeler?")
        self.assertEqual(e._typed_buffer.text, "")
        fake.getwch.assert_not_called()
        a.reply.assert_not_called()

    def test_no_premature_reminder_when_recently_entered(self):
        e, a = make_engine()
        enter_typing(e)
        fake = SimpleNamespace(kbhit=lambda: False, getwch=Mock())
        with patch.dict(sys.modules, {"msvcrt": fake}), redirect_stdout(io.StringIO()) as out:
            e._poll_typed_correction()
        self.assertNotIn("Belum ada ketikan masuk", out.getvalue())
        self.assertEqual(e.phase, VoicePhase.TYPING_CORRECTION)
        a.reply.assert_not_called()

    def test_user_typing_suppresses_later_missing_input_reminder(self):
        e, a = make_engine()
        enter_typing(e)
        chars = list("Arknights")
        fake = SimpleNamespace(kbhit=lambda: bool(chars), getwch=lambda: chars.pop(0))
        with patch.dict(sys.modules, {"msvcrt": fake}), redirect_stdout(io.StringIO()) as out:
            e._poll_typed_correction()
            e._typed_input_started = time.monotonic() - 10.0
            e._poll_typed_correction()
        self.assertNotIn("Belum ada ketikan masuk", out.getvalue())
        self.assertIn("Arknights", out.getvalue())
        self.assertEqual(e._typed_buffer.text, "Arknights")
        a.reply.assert_not_called()

    def test_invalid_console_fallback_preserves_original_confirmation(self):
        e, a = make_engine()
        enter_typing(e)
        with patch.dict(sys.modules, {"msvcrt": None}), redirect_stdout(io.StringIO()) as out:
            e._poll_typed_correction()
        self.assertIn("Input ketikan melalui console Windows tidak tersedia", out.getvalue())
        self.assertEqual(e.phase, VoicePhase.CONFIRMING)
        self.assertEqual(e._pending_transcript, "Apakah kamu tahu game zeler?")
        a.reply.assert_not_called()

    def test_escape_diagnostic_and_no_forwarding_to_model(self):
        e, a = make_engine()
        enter_typing(e)
        with redirect_stdout(io.StringIO()) as out:
            e._typed_buffer.feed("A")
            e._handle("esc")
        self.assertIn("Transkripsi dibatalkan (ESC diterima)", out.getvalue())
        self.assertEqual(e.phase, VoicePhase.IDLE)
        self.assertEqual(e._typed_buffer.text, "")
        self.assertIsNone(e._pending_transcript)
        a.reply.assert_not_called()

    def test_optout_f7_does_not_start_terminal_input(self):
        e, a = make_engine(typed=False)
        with redirect_stdout(io.StringIO()):
            e._handle("confirm_required", "zeler")
            e._handle("f7")
        self.assertEqual(e.phase, VoicePhase.CONFIRMING)
        a.reply.assert_not_called()

    def test_busy_event_queue_does_not_starve_console_input(self):
        e, a = make_engine()
        e.events.put(("confirm_required", "Apakah kamu tahu game zeler?"))
        e.events.put(("f7", None))
        # An old implementation only polled msvcrt on queue.Empty; a busy
        # event queue could reach quit without reading valid console input.
        for i in range(12):
            e.events.put(("warning", f"synthetic event {i}"))
        e.events.put(("quit", None))

        characters = list("Apakah kamu tahu game ZELE?\r")
        console = SimpleNamespace(
            kbhit=lambda: bool(characters),
            getwch=lambda: characters.pop(0),
        )
        fake_keyboard = SimpleNamespace(
            Key=SimpleNamespace(f7="f7", f8="f8", f9="f9", esc="esc"),
            Listener=lambda **kwargs: SimpleNamespace(start=Mock(), stop=Mock()),
        )
        fake_pynput = SimpleNamespace(keyboard=fake_keyboard)
        with patch.dict(sys.modules, {
            "pynput": fake_pynput,
            "pynput.keyboard": fake_keyboard,
            "msvcrt": console,
        }), patch.object(e, "warmup"), patch.object(
            e, "_accept_confirmed_transcript"
        ) as accepted, redirect_stdout(io.StringIO()) as out:
            e.run()

        accepted.assert_called_once_with("Apakah kamu tahu game ZELE?", typed=True)
        self.assertIn("Koreksi > Apakah kamu tahu game ZELE?", out.getvalue())
        self.assertEqual(characters, [])
        a.reply.assert_not_called()

    def test_console_chars_only_consumed_in_explicit_edit_mode(self):
        e, a = make_engine()
        characters = list("private test")
        console = SimpleNamespace(
            kbhit=Mock(return_value=True),
            getwch=lambda: characters.pop(0),
        )
        with patch.dict(sys.modules, {"msvcrt": console}):
            e._poll_typed_correction()
        self.assertEqual(characters, list("private test"))
        console.kbhit.assert_not_called()
        a.reply.assert_not_called()


if __name__ == "__main__":
    unittest.main()
