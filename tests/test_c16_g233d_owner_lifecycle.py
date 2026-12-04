"""G23.3d offline gesture-owned recorder interruption tests."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.voice.engine import VoiceEngine, VoicePhase

SESSION = "a" * 32
START = "gmic-" + "c" * 32
STOP = "gmic-" + "d" * 32


class FakeFeed:
    def __init__(self):
        self.results = []

    def publish_voice_control_result(self, *args):
        self.results.append(args)


class GestureOwnerLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.feed = FakeFeed()
        self.engine = VoiceEngine(
            SimpleNamespace(settings=SimpleNamespace(character_id="capri")),
            visual_feed=self.feed)
        self.engine._voice_ready = True

    def arm_owner(self):
        e = self.engine
        e._gesture_mic_adapter.enable(True, True)
        def begin():
            e.phase = VoicePhase.RECORDING
            e._stream = SimpleNamespace(active=True)
        e._gesture_mic_adapter._start = begin
        self.stops = []
        def stop(discard):
            self.stops.append(discard)
            e._stream = None
            e.phase = VoicePhase.IDLE if discard else VoicePhase.PROCESSING
        e._gesture_mic_adapter._stop = stop
        self.assertTrue(e._gesture_mic_owner_event((
            e._gesture_mic_owner_key, "begin", dict(
                session_id=SESSION, request_id=START, now_ms=1000,
                pose_stable_ms=300, exact_hold_only=True,
                managed_capri=True, voice_ready=True,
                bridge_connected=True))))
        self.assertIsNotNone(e._gesture_mic_adapter.owner)

    def test_f9_cancels_owned_recorder_not_submit(self):
        self.arm_owner()
        with patch.object(self.engine, "_stop_recording") as legacy:
            self.engine._handle("f9")
            legacy.assert_not_called()
        self.assertEqual(self.stops, [True])
        self.assertIsNone(self.engine._gesture_mic_adapter.owner)

    def test_esc_cancels_owned_recorder(self):
        self.arm_owner()
        self.engine._handle("esc")
        self.assertEqual(self.stops, [True])

    def test_max_recording_cancels_owned_recorder(self):
        self.arm_owner()
        self.engine._handle("max_recording")
        self.assertEqual(self.stops, [True])

    def test_gui_mic_busy_does_not_touch_owner(self):
        self.arm_owner()
        self.engine._handle("gui_voice_control",
                            ("mic-owned", "toggle", self.feed))
        self.assertEqual(self.feed.results[-1],
                         ("mic-owned", False, "recording", "busy"))
        self.assertEqual(self.stops, [])

    def test_quit_cancels_owner_before_exit(self):
        self.arm_owner()
        self.assertFalse(self.engine._handle("quit"))
        self.assertEqual(self.stops, [True])
        self.assertIsNone(self.engine._gesture_mic_adapter.owner)

    def test_private_abort_cancels_only_matching_session(self):
        self.arm_owner()
        key = self.engine._gesture_mic_owner_key
        self.assertFalse(self.engine._gesture_mic_owner_event(
            (key, "abort", {"session_id": "b"*32})))
        self.assertEqual(self.stops, [])
        self.assertTrue(self.engine._gesture_mic_owner_event(
            (key, "abort", {"session_id": SESSION})))
        self.assertEqual(self.stops, [True])

    def test_bad_abort_request_never_closes(self):
        self.arm_owner()
        self.assertFalse(self.engine._gesture_mic_owner_event(
            (object(), "abort", {"session_id": SESSION})))
        self.assertFalse(self.engine._gesture_mic_owner_event(
            (self.engine._gesture_mic_owner_key, "abort", {"wrong": SESSION})))
        self.assertEqual(self.stops, [])

    def test_failed_close_blocks_and_retains_owner(self):
        self.arm_owner()
        def fail(_discard):
            raise RuntimeError("synthetic failure")
        self.engine._gesture_mic_adapter._stop = fail
        with patch.object(self.engine, "_stop_recording") as legacy:
            self.engine._handle("f9")
            legacy.assert_not_called()
        self.assertTrue(self.engine._gesture_mic_adapter.blocked)
        self.assertIsNotNone(self.engine._gesture_mic_adapter.owner)
        self.assertTrue(self.engine._stream.active)

    def test_manual_f9_still_uses_existing_handler(self):
        with patch.object(self.engine, "_start_recording") as start:
            self.engine._handle("f9")
            start.assert_called_once_with()

    def test_no_owner_cancel_is_inert(self):
        self.assertFalse(self.engine._cancel_gesture_owned())
        self.assertEqual(self.engine.phase, VoicePhase.IDLE)


if __name__ == "__main__":
    unittest.main()
