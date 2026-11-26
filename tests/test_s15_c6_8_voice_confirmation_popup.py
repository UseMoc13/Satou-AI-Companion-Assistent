"""S15 C6.8: GUI voice confirmation is a nonce-bound UI request.

Offline tests do not access user audio, microphone, cloud, LLM or OS GUI.
"""
import json
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.desktop_bridge.voice_feed import validate_gui_voice_confirmation
from satou.voice.engine import VoiceEngine, VoicePhase


ID = "confirm-" + "a" * 32


def packet(action, text="", ident=ID, character="capri"):
    return json.dumps({
        "version": 1, "type": "voice.confirm.action",
        "request_id": ident,
        "payload": {"action": action, "text": text, "character": character},
    })


class GuiConfirmationTests(unittest.TestCase):
    def make_engine(self):
        settings = SimpleNamespace(character_id="capri", mic_device="",
                                   profile=False, voice_confirmation=True,
                                   stt_phrase_correction=False,
                                   stt_contextual_correction=False)
        engine = VoiceEngine(SimpleNamespace(settings=settings))
        feed = object()
        engine._visual_feed = feed
        engine._gui_confirmation_id = ID
        engine._pending_transcript = "teks awal"
        engine.phase = VoicePhase.CONFIRMING
        return engine, feed

    def test_only_strict_bounded_actions_cross_gui_bridge(self):
        self.assertEqual(validate_gui_voice_confirmation(packet("retry")),
                         (ID, "retry", ""))
        self.assertEqual(validate_gui_voice_confirmation(packet("edit", "Halo")),
                         (ID, "edit", "Halo"))
        self.assertEqual(validate_gui_voice_confirmation(packet("accept")),
                         (ID, "accept", ""))
        self.assertEqual(validate_gui_voice_confirmation(packet("cancel")),
                         (ID, "cancel", ""))
        for bad in (
            packet("execute"), packet("accept", "hidden"),
            packet("edit", "x" * 501), packet("retry", ident="confirm-bad"),
            packet("edit", "secret", character="satou"),
            packet("edit", "x" + chr(0) + "y"),
            "{}",
        ):
            with self.subTest(bad=bad):
                self.assertIsNone(validate_gui_voice_confirmation(bad))

    def test_stale_or_wrong_session_never_confirms(self):
        engine, feed = self.make_engine()
        with patch.object(engine, "_handle", wraps=engine._handle) as handle:
            engine._handle("gui_voice_confirmation", ("confirm-" + "b"*32, "accept", "", feed))
            engine._handle("gui_voice_confirmation", (ID, "accept", "", object()))
            self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
            self.assertEqual(engine._pending_transcript, "teks awal")

    def test_edit_does_not_approve_and_accept_uses_owner_f8(self):
        engine, feed = self.make_engine()
        engine._handle("gui_voice_confirmation", (ID, "edit", "teks baru", feed))
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
        self.assertEqual(engine._pending_transcript, "teks baru")
        self.assertIsNone(engine._pending_correction)
        with patch("satou.voice.engine.threading.Thread") as worker:
            engine._handle("gui_voice_confirmation", (ID, "accept", "", feed))
            worker.assert_called_once()
            self.assertEqual(engine.phase, VoicePhase.PROCESSING)
            self.assertIsNone(engine._gui_confirmation_id)
            engine._handle("gui_voice_confirmation", (ID, "accept", "", feed))
            self.assertEqual(engine.phase, VoicePhase.PROCESSING)
        # Worker tests elsewhere cover the processing/authorization boundary.

    def test_empty_transcript_cannot_be_approved(self):
        engine, feed = self.make_engine()
        engine._pending_transcript = ""
        engine._handle("gui_voice_confirmation", (ID, "accept", "", feed))
        self.assertEqual(engine.phase, VoicePhase.CONFIRMING)
        self.assertEqual(engine._pending_transcript, "")

    def test_cancel_uses_existing_esc_path_without_ai_request(self):
        engine, feed = self.make_engine()
        engine._handle("gui_voice_confirmation", (ID, "cancel", "", feed))
        self.assertEqual(engine.phase, VoicePhase.IDLE)
        self.assertIsNone(engine._gui_confirmation_id)
        self.assertIsNone(engine._pending_transcript)
        self.assertFalse(any(
            item[0] == "workspace_voice"
            for item in list(engine.events.queue)))

    def test_visual_capri_never_speaks_confirmation_instructions(self):
        engine, feed = self.make_engine()
        engine.settings.voice_spoken_confirmation = True
        with patch("satou.voice.tts.speak") as synth:
            engine._start_confirmation_audio("teks awal")
            synth.assert_not_called()

    def test_retry_uses_existing_f9_path(self):
        engine, feed = self.make_engine()
        with patch.object(engine, "_start_recording") as start:
            engine._handle("gui_voice_confirmation", (ID, "retry", "", feed))
            start.assert_called_once_with()
        self.assertIsNone(engine._gui_confirmation_id)
        self.assertTrue(engine._gui_mic_capture)

    def test_transcript_empty_offers_review_only_with_gui(self):
        engine, feed = self.make_engine()
        engine.phase = VoicePhase.PROCESSING
        with patch.object(engine, "_transcribe", return_value=""):
            engine._process_turn(b"pcm", threading.Event())
        items = [engine.events.get_nowait()[0] for _ in range(engine.events.qsize())]
        self.assertIn("confirm_required", items)
        self.assertNotIn("workspace_voice", items)


if __name__ == "__main__":
    unittest.main()
