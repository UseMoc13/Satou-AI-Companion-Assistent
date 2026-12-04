"""G23.3e stale event and owner recovery regression (synthetic only)."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.voice.engine import VoiceEngine, VoicePhase

SESSION = "a"*32
START = "gmic-" + "c"*32


def make_owned():
    engine = VoiceEngine(SimpleNamespace(settings=SimpleNamespace(
        character_id="capri", profile=False)))
    adapter = engine._gesture_mic_adapter
    assert adapter.enable(True, True)
    engine._voice_ready = True
    def start():
        engine._stream = SimpleNamespace(active=True)
        engine.phase = VoicePhase.RECORDING
    stopped = []
    def stop(discard):
        stopped.append(discard)
        engine._stream = None
        engine.phase = VoicePhase.IDLE
    adapter._start = start
    adapter._stop = stop
    key = engine._gesture_mic_owner_key
    ok = engine._gesture_mic_owner_event((key, "begin", dict(
        session_id=SESSION, request_id=START, now_ms=1000,
        pose_stable_ms=300, exact_hold_only=True, managed_capri=True,
        voice_ready=True, bridge_connected=True)))
    assert ok
    return engine, stopped


class GestureOwnerRecoveryTests(unittest.TestCase):
    def test_late_silence_submit_cancels_owned_not_transcribe(self):
        engine, stopped = make_owned()
        fake_policy = object()
        engine._mic_silence_policy = fake_policy
        with patch.object(engine, "_stop_recording") as legacy:
            engine._handle("mic_silence_timeout", (fake_policy, "submit"))
            legacy.assert_not_called()
        self.assertEqual(stopped, [True])
        self.assertIsNone(engine._gesture_mic_adapter.owner)

    def test_late_silence_verify_does_not_submit(self):
        engine, stopped = make_owned()
        engine._handle("mic_silence_timeout", (object(), "verify"))
        self.assertEqual(stopped, [True])

    def test_quit_failed_owner_close_cannot_fallback_to_generic(self):
        engine, _ = make_owned()
        def fail(_discard):
            raise RuntimeError("driver busy")
        engine._gesture_mic_adapter._stop = fail
        with patch.object(engine, "_stop_recording") as legacy:
            self.assertFalse(engine._handle("quit"))
            legacy.assert_not_called()
        self.assertIsNotNone(engine._gesture_mic_adapter.owner)
        self.assertTrue(engine._gesture_mic_adapter.blocked)

    def test_quit_success_cancels_only_once(self):
        engine, stopped = make_owned()
        with patch.object(engine, "_stop_recording") as legacy:
            self.assertFalse(engine._handle("quit"))
            legacy.assert_not_called()
        self.assertEqual(stopped, [True])

    def test_settings_disable_does_not_implicitly_submit(self):
        engine, stopped = make_owned()
        engine._gesture_mic_adapter.disable()
        self.assertEqual(stopped, [])
        self.assertIsNotNone(engine._gesture_mic_adapter.owner)
        engine._handle("esc")
        self.assertEqual(stopped, [True])

    def test_wrong_session_abort_preserves_owned_stream(self):
        engine, stopped = make_owned()
        key = engine._gesture_mic_owner_key
        self.assertFalse(engine._gesture_mic_owner_event(
            (key, "abort", {"session_id": "b"*32})))
        self.assertEqual(stopped, [])
        self.assertIsNotNone(engine._gesture_mic_adapter.owner)

    def test_phase_stream_mismatch_latches_block(self):
        engine, stopped = make_owned()
        engine.phase = VoicePhase.IDLE
        engine._handle("f9")
        self.assertEqual(stopped, [])
        self.assertTrue(engine._gesture_mic_adapter.blocked)
        self.assertIsNotNone(engine._gesture_mic_adapter.owner)


if __name__ == "__main__":
    unittest.main()
