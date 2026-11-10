"""S6c regression: F7 editor cannot block the main voice hotkey loop."""
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.voice.engine import VoiceEngine, VoicePhase
from satou.voice.transcript_editor import validate_edited_transcript


class EditorValidationTests(unittest.TestCase):
    def test_strips_spaces_and_preserves_unicode(self):
        self.assertEqual(validate_edited_transcript("  Jelaskan   manfaat\nPython  "),
                         "Jelaskan manfaat Python")
        self.assertEqual(validate_edited_transcript("Aku suka Pokémon."), "Aku suka Pokémon.")

    def test_empty_oversized_and_nonstring_not_accepted(self):
        for value in ("", " \n ", "x" * 3001, None, 123):
            self.assertIsNone(validate_edited_transcript(value))


class F7FlowTests(unittest.TestCase):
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

    def finish_editor(self, engine):
        engine._editor_worker.join(timeout=2)
        self.assertFalse(engine._editor_worker.is_alive(), "Mock editor worker did not finish")
        queued = list(engine.events.queue)
        for name, payload in queued:
            if name == "editor_result":
                engine._handle(name, payload)
        self.assertFalse(engine._editor_open)

    def test_f7_edits_without_sending_to_ai(self):
        engine, assistant = self.engine()
        with patch("satou.voice.transcript_editor.edit_pending_transcript", return_value="Jelaskan tiga manfaat Python.") as editor:
            engine._handle("f7")
            self.finish_editor(engine)
        editor.assert_called_once_with("Jelaskan tiga mankuat Python.", engine._editor_cancel)
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
        self.assertEqual(engine._pending_transcript, "Jelaskan tiga manfaat Python.")
        assistant.reply.assert_not_called()

    def test_f8_after_f7_sends_only_corrected_text(self):
        engine, assistant = self.engine()
        with patch("satou.voice.transcript_editor.edit_pending_transcript", return_value="Jelaskan tiga manfaat Python."), \
             patch.object(engine, "_speak"), \
             patch("satou.voice.vocabulary_learning.save_approved_alias") as learn:
            engine._handle("f7")
            self.finish_editor(engine)
            engine._handle("f8")
            engine._worker.join(timeout=2)
        assistant.reply.assert_called_once_with("Jelaskan tiga manfaat Python.")
        learn.assert_not_called()

    def test_f8_while_editor_open_is_ignored(self):
        engine, assistant = self.engine()
        entered = threading.Event()
        release = threading.Event()
        def waiting(_initial, _cancel):
            entered.set()
            release.wait(timeout=2)
            return "Corrected"
        with patch("satou.voice.transcript_editor.edit_pending_transcript", side_effect=waiting):
            engine._handle("f7")
            self.assertTrue(entered.wait(timeout=1))
            self.assertTrue(engine._editor_open)
            engine._handle("f8")
            assistant.reply.assert_not_called()
            self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
            release.set()
            self.finish_editor(engine)

    def test_escape_while_editor_open_cancels_and_ignores_stale_result(self):
        engine, assistant = self.engine()
        entered = threading.Event()
        def waiting(_initial, cancel):
            entered.set()
            cancel.wait(timeout=2)
            return "Should never be sent"
        with patch("satou.voice.transcript_editor.edit_pending_transcript", side_effect=waiting):
            engine._handle("f7")
            self.assertTrue(entered.wait(timeout=1))
            engine._handle("esc")
            self.assertEqual(engine.phase, VoicePhase.IDLE)
            self.assertIsNone(engine._pending_transcript)
            engine._editor_worker.join(timeout=2)
            for action, payload in list(engine.events.queue):
                if action == "editor_result":
                    engine._handle(action, payload)
        assistant.reply.assert_not_called()

    def test_cancel_editor_keeps_original_and_does_not_send(self):
        engine, assistant = self.engine()
        with patch("satou.voice.transcript_editor.edit_pending_transcript", return_value=None):
            engine._handle("f7")
            self.finish_editor(engine)
        self.assertEqual(engine._pending_transcript, "Jelaskan tiga mankuat Python.")
        assistant.reply.assert_not_called()

    def test_f7_ignored_during_speaking_and_processing(self):
        engine, assistant = self.engine()
        with patch("satou.voice.transcript_editor.edit_pending_transcript") as editor:
            for phase in (VoicePhase.IDLE, VoicePhase.SPEAKING, VoicePhase.PROCESSING):
                engine.phase = phase
                engine._handle("f7")
        editor.assert_not_called()
        assistant.reply.assert_not_called()

    def test_editor_failure_preserves_confirmation_state(self):
        engine, assistant = self.engine()
        with patch("satou.voice.transcript_editor.edit_pending_transcript", side_effect=RuntimeError("headless")):
            engine._handle("f7")
            self.finish_editor(engine)
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
        self.assertEqual(engine._pending_transcript, "Jelaskan tiga mankuat Python.")
        assistant.reply.assert_not_called()

    def test_manual_edit_does_not_approve_auto_alias_learning(self):
        engine, assistant = self.engine()
        engine._pending_correction = Mock()
        with patch("satou.voice.transcript_editor.edit_pending_transcript", return_value="Aku bermain Arknights."), \
             patch.object(engine, "_speak"), \
             patch("satou.voice.vocabulary_learning.save_approved_alias") as learn:
            engine._handle("f7")
            self.finish_editor(engine)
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
