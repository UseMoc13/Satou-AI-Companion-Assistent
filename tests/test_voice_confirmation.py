"""Voice v4.2: uncertain STT confirmation state and security boundaries."""
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.voice.engine import VoiceEngine, VoicePhase
from satou.voice.confirmation import needs_confirmation, confirmation_prompt


class ConfirmationRulesTests(unittest.TestCase):
    def test_clear_utterance_does_not_prompt(self):
        self.assertFalse(needs_confirmation("Halo!", -0.48))
        self.assertFalse(needs_confirmation("Jelaskan tiga manfaat Python.", -0.5))
        self.assertFalse(needs_confirmation("Python versi 3.12", -0.3))

    def test_suspect_utterance_prompts(self):
        self.assertTrue(needs_confirmation("Kelaskan 3.4R menggunakan Python.", -0.86))
        self.assertTrue(needs_confirmation("Tolong baca catatan.", -1.01))
        self.assertTrue(needs_confirmation("3.4R", -0.7))

    def test_disabled_or_missing_confidence_does_not_prompt(self):
        self.assertFalse(needs_confirmation("Teks ambigu", -1.0, enabled=False))
        self.assertFalse(needs_confirmation("Teks ambigu", None))
        self.assertFalse(needs_confirmation("", -1.4))

    def test_prompt_mentions_controls(self):
        answer = confirmation_prompt("Kelaskan 3.4R.")
        self.assertIn("F8", answer)
        self.assertIn("F9", answer)
        self.assertIn("ESC", answer)


class ConfirmationEngineTests(unittest.TestCase):
    def engine(self):
        settings = SimpleNamespace(
            name="Satou", profile=False, voice_confirmation=True,
            voice_confirm_logprob=-0.85, stt_phrase_correction=False,
            llm_streaming=False, tts_backend="windows", piper_model="",
        )
        assistant = SimpleNamespace(settings=settings, reply=Mock(return_value=("OK", "chat")))
        return VoiceEngine(assistant), assistant

    def prompt_for_uncertain(self):
        engine, assistant = self.engine()
        def unclear(_):
            engine._last_stt_score = -0.98
            return "Kelaskan 3.4R menggunakan Python."
        # A real recording has already put the engine into PROCESSING.
        # Simulate that state before dispatching the worker's events.
        engine.phase = VoicePhase.PROCESSING
        with patch.object(engine, "_transcribe", side_effect=unclear):
            engine._process_turn(b"fake_pcm", engine._cancel)
        while not engine.events.empty():
            name, payload = engine.events.get_nowait()
            engine._handle(name, payload)
        return engine, assistant

    def test_uncertain_text_never_reaches_ai(self):
        engine, assistant = self.prompt_for_uncertain()
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
        self.assertIn("3.4R", engine._pending_transcript)
        assistant.reply.assert_not_called()

    def test_f8_confirms_exact_text_once(self):
        engine, assistant = self.prompt_for_uncertain()
        with patch.object(engine, "_speak"):
            engine._handle("f8")
            engine._worker.join(timeout=2)
        assistant.reply.assert_called_once_with("Kelaskan 3.4R menggunakan Python.")
        self.assertIsNone(engine._pending_transcript)
        while not engine.events.empty():
            engine._handle(*engine.events.get_nowait())
        self.assertEqual(engine.phase, VoicePhase.IDLE)

    def test_f9_discards_pending_text_and_records_again(self):
        engine, assistant = self.prompt_for_uncertain()
        with patch.object(engine, "_start_recording") as start:
            engine._handle("f9")
        start.assert_called_once_with()
        self.assertIsNone(engine._pending_transcript)
        assistant.reply.assert_not_called()

    def test_esc_discards_without_llm(self):
        engine, assistant = self.prompt_for_uncertain()
        engine._handle("esc")
        self.assertEqual(engine.phase, VoicePhase.IDLE)
        self.assertIsNone(engine._pending_transcript)
        assistant.reply.assert_not_called()

    def test_previous_done_does_not_stop_rerecording(self):
        engine, assistant = self.prompt_for_uncertain()
        with patch.object(engine, "_start_recording", side_effect=lambda: setattr(engine, "phase", VoicePhase.RECORDING)):
            engine._handle("f9")
        # The earlier transcription worker can report done after F9.
        engine._handle("done", engine._cancel)
        self.assertEqual(engine.phase, VoicePhase.RECORDING)
        assistant.reply.assert_not_called()

    def test_confirmation_ignores_worker_done(self):
        engine, _ = self.prompt_for_uncertain()
        engine._handle("done", engine._cancel)
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)

    def test_stale_done_event_cannot_reset_new_turn(self):
        engine, _ = self.engine()
        old_cancel = threading.Event()
        engine._cancel = threading.Event()
        engine.phase = VoicePhase.PROCESSING
        engine._handle("done", old_cancel)
        self.assertEqual(engine.phase, VoicePhase.PROCESSING)

    def test_clear_text_uses_existing_answer_path(self):
        engine, assistant = self.engine()
        def clear(_):
            engine._last_stt_score = -0.3
            return "Halo."
        with patch.object(engine, "_transcribe", side_effect=clear), patch.object(engine, "_speak"):
            engine._process_turn(b"fake_pcm", engine._cancel)
        assistant.reply.assert_called_once_with("Halo.")
        events = [x[0] for x in list(engine.events.queue)]
        self.assertNotIn("confirm_required", events)


if __name__ == "__main__":
    unittest.main()
