"""S6c terminal F7: synchronous correction, no Tk/GUI, explicit F8 approval."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.voice.engine import VoiceEngine, VoicePhase
from satou.voice.transcript_editor import edit_pending_transcript, validate_edited_transcript


class TerminalEditorTests(unittest.TestCase):
    def test_strips_whitespace_and_preserves_unicode(self):
        self.assertEqual(validate_edited_transcript("  Jelaskan   manfaat\nPython  "),
                         "Jelaskan manfaat Python")
        self.assertEqual(validate_edited_transcript("Aku suka Pokémon."), "Aku suka Pokémon.")

    def test_empty_oversized_and_nonstring_not_accepted(self):
        for value in ("", " \n ", "x" * 3001, None, 123):
            self.assertIsNone(validate_edited_transcript(value))

    def test_edit_from_terminal_returns_replacement(self):
        with patch("builtins.input", return_value="  Jelaskan tiga manfaat Python. "):
            self.assertEqual(edit_pending_transcript("Jelaskan tiga mankuat Python."),
                             "Jelaskan tiga manfaat Python.")

    def test_blank_and_eof_cancel_edit(self):
        with patch("builtins.input", return_value="  "):
            self.assertIsNone(edit_pending_transcript("Teks lama"))
        with patch("builtins.input", side_effect=EOFError):
            self.assertIsNone(edit_pending_transcript("Teks lama"))

    def test_keyboard_interrupt_not_swallowed(self):
        with patch("builtins.input", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                edit_pending_transcript("Teks lama")

    def test_terminal_editor_never_imports_tk(self):
        import inspect
        import satou.voice.transcript_editor as module
        source = inspect.getsource(module)
        self.assertNotIn("tkinter", source)
        self.assertNotIn("tk.Tk(", source)


class F7TerminalFlowTests(unittest.TestCase):
    def engine(self, *, review_all=False):
        settings = SimpleNamespace(
            name="Satou", profile=False, voice_confirmation=True,
            voice_confirm_logprob=-0.85, voice_review_all=review_all,
            stt_phrase_correction=False, stt_contextual_correction=False,
            llm_streaming=False, tts_backend="windows", piper_model="",
            stt_vocabulary_learning=True, voice_spoken_confirmation=False,
        )
        assistant = SimpleNamespace(settings=settings, reply=Mock(return_value=("OK", "chat")))
        engine = VoiceEngine(assistant)
        engine.phase = VoicePhase.CONFIRMING
        engine._pending_transcript = "Jelaskan tiga mankuat Python."
        return engine, assistant

    def test_f7_edits_without_sending_to_ai(self):
        engine, assistant = self.engine()
        with patch("builtins.input", return_value="Jelaskan tiga manfaat Python.") as typed:
            engine._handle("f7")
        typed.assert_called_once_with("Koreksi > ")
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
        self.assertEqual(engine._pending_transcript, "Jelaskan tiga manfaat Python.")
        self.assertFalse(engine._terminal_editing)
        assistant.reply.assert_not_called()

    def test_f8_after_edit_sends_only_corrected_text(self):
        engine, assistant = self.engine()
        with patch("builtins.input", return_value="Jelaskan tiga manfaat Python."), \
             patch.object(engine, "_speak"), \
             patch("satou.voice.vocabulary_learning.save_approved_alias") as learn:
            engine._handle("f7")
            engine._handle("f8")
            engine._worker.join(timeout=2)
        assistant.reply.assert_called_once_with("Jelaskan tiga manfaat Python.")
        learn.assert_not_called()

    def test_input_does_not_execute_a_cli_command(self):
        engine, assistant = self.engine()
        with patch("builtins.input", return_value="/tool-run dangerous"):
            engine._handle("f7")
        assistant.reply.assert_not_called()
        self.assertEqual(engine._pending_transcript, "/tool-run dangerous")

    def test_f7_guard_while_typing(self):
        engine, assistant = self.engine()
        def during_input(_prompt):
            self.assertTrue(engine._terminal_editing)
            self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
            assistant.reply.assert_not_called()
            return "Kalimat baru"
        with patch("builtins.input", side_effect=during_input):
            engine._handle("f7")
        self.assertFalse(engine._terminal_editing)
        self.assertEqual(engine._pending_transcript, "Kalimat baru")

    def test_cancel_and_bad_edit_preserve_original(self):
        engine, assistant = self.engine()
        with patch("builtins.input", return_value=""):
            engine._handle("f7")
        self.assertEqual(engine._pending_transcript, "Jelaskan tiga mankuat Python.")
        with patch("builtins.input", return_value="x" * 3001):
            engine._handle("f7")
        self.assertEqual(engine._pending_transcript, "Jelaskan tiga mankuat Python.")
        assistant.reply.assert_not_called()

    def test_terminal_failure_preserves_confirmation(self):
        engine, assistant = self.engine()
        with patch("builtins.input", side_effect=OSError("stdin unavailable")):
            engine._handle("f7")
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
        self.assertEqual(engine._pending_transcript, "Jelaskan tiga mankuat Python.")
        self.assertFalse(engine._terminal_editing)
        assistant.reply.assert_not_called()

    def test_f7_ignored_during_speaking_and_processing(self):
        engine, assistant = self.engine()
        with patch("builtins.input") as typed:
            for phase in (VoicePhase.IDLE, VoicePhase.SPEAKING, VoicePhase.PROCESSING):
                engine.phase = phase
                engine._handle("f7")
        typed.assert_not_called()
        assistant.reply.assert_not_called()

    def test_manual_edit_does_not_approve_automatic_alias_learning(self):
        engine, assistant = self.engine()
        engine._pending_correction = Mock()
        with patch("builtins.input", return_value="Aku bermain Arknights."), \
             patch.object(engine, "_speak"), \
             patch("satou.voice.vocabulary_learning.save_approved_alias") as learn:
            engine._handle("f7")
            self.assertIsNone(engine._pending_correction)
            engine._handle("f8")
            engine._worker.join(timeout=2)
        learn.assert_not_called()
        assistant.reply.assert_called_once_with("Aku bermain Arknights.")

    def test_review_all_opt_in_holds_high_confidence_before_ai(self):
        engine, assistant = self.engine(review_all=True)
        engine.phase = VoicePhase.PROCESSING
        engine._pending_transcript = None
        with patch.object(engine, "_transcribe", return_value="Halo Satou"), \
             patch.object(engine, "_speak"):
            engine._last_stt_score = -0.1
            engine._process_turn(b"fake", engine._cancel)
        self.assertIn("confirm_required", [name for name, _ in list(engine.events.queue)])
        assistant.reply.assert_not_called()


if __name__ == "__main__":
    unittest.main()
