"""Pure, offline tests for Voice Engine v2 state transitions."""
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.voice.engine import VoiceEngine, VoicePhase, pcm_duration, join_segments


class VoiceTests(unittest.TestCase):
    def create_engine(self):
        settings = SimpleNamespace(name="Satou")
        assistant = SimpleNamespace(settings=settings)
        return VoiceEngine(assistant)

    def test_pcm_duration(self):
        self.assertAlmostEqual(pcm_duration(b"\x00\x00" * 16000), 1.0)
        self.assertEqual(pcm_duration(b""), 0.0)

    def test_join_segments(self):
        segments = [SimpleNamespace(text=" Halo "), SimpleNamespace(text=" dunia. ")]
        self.assertEqual(join_segments(segments), "Halo dunia.")

    def test_initial_phase(self):
        engine = self.create_engine()
        self.assertEqual(engine.phase, VoicePhase.IDLE)
        self.assertFalse(engine._cancel.is_set())

    def test_f9_from_idle_starts_recording(self):
        engine = self.create_engine()
        with patch.object(engine, "_start_recording") as start:
            engine._handle("f9")
            start.assert_called_once_with()

    def test_esc_during_processing_cancels(self):
        engine = self.create_engine()
        engine.phase = VoicePhase.PROCESSING
        engine._handle("esc")
        self.assertTrue(engine._cancel.is_set())

    def test_spoken_text_never_invokes_cli_command(self):
        # The voice engine only calls Assistant.reply(), not handle_command().
        # This structural check is intentionally lightweight and offline.
        import inspect
        source = inspect.getsource(VoiceEngine._process_turn)
        self.assertIn("self.assistant.reply(transcript)", source)
        self.assertNotIn("handle_command(", source)

    def test_done_event_resets_phase(self):
        engine = self.create_engine()
        engine.phase = VoicePhase.SPEAKING
        engine._worker = threading.Thread(target=lambda: None)
        engine._handle("done")
        self.assertEqual(engine.phase, VoicePhase.IDLE)
        self.assertIsNone(engine._worker)


if __name__ == "__main__":
    unittest.main()
