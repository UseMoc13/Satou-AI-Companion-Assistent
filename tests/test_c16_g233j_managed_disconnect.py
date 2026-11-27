"""G23.3j GUI disconnect owned-recorder cleanup tests, synthetic only."""
import unittest
from types import SimpleNamespace
from satou.voice.engine import VoiceEngine, VoicePhase
from satou.desktop_bridge.gesture_session_g233i import ManagedGestureLifecycle

S = "a" * 32
OTHER = "b" * 32
START = "gmic-" + "c" * 32


def make():
    feed = object()
    v = VoiceEngine(SimpleNamespace(
        settings=SimpleNamespace(character_id="capri")),
        visual_feed=feed)
    v._voice_ready = True
    adapter = v._gesture_mic_adapter
    assert adapter.enable(True, True)
    closed = []
    def start():
        v._stream = SimpleNamespace(active=True)
        v.phase = VoicePhase.RECORDING
    def stop(discard):
        closed.append(discard)
        v._stream = None
        v.phase = VoicePhase.IDLE
    adapter._start = start
    adapter._stop = stop
    v._handle("gui_gesture_session", (
        ManagedGestureLifecycle("start", S, START), feed))
    assert v._gesture_mic_owner_event((
        v._gesture_mic_owner_key, "begin", dict(
            session_id=S, request_id="gmic-" + "d"*32, now_ms=1000,
            pose_stable_ms=300, exact_hold_only=True,
            managed_capri=True, voice_ready=True, bridge_connected=True)))
    return v, feed, closed


class DisconnectTests(unittest.TestCase):
    def test_matching_disconnect_cancels_once(self):
        v, feed, closed = make()
        v._handle("gui_gesture_disconnect", (None, feed))
        self.assertEqual(closed, [True])
        self.assertIsNone(v._gesture_mic_adapter.owner)

    def test_unrelated_feed_cannot_disconnect(self):
        v, feed, closed = make()
        v._handle("gui_gesture_disconnect", (None, object()))
        self.assertEqual(closed, [])
        self.assertEqual(v._managed_gesture_session.session_id, S)

    def test_disconnect_is_idempotent(self):
        v, feed, closed = make()
        v._handle("gui_gesture_disconnect", (None, feed))
        v._handle("gui_gesture_disconnect", (None, feed))
        self.assertEqual(closed, [True])

    def test_bad_disconnect_payload_inert(self):
        v, feed, closed = make()
        for bad in (None, (), [], (feed,), (None, feed, "extra")):
            v._handle("gui_gesture_disconnect", bad)
        self.assertEqual(closed, [])

    def test_failed_stop_retains_owner_and_blocks(self):
        v, feed, closed = make()
        def fail(_discard):
            raise RuntimeError("fake close failure")
        v._gesture_mic_adapter._stop = fail
        v._handle("gui_gesture_disconnect", (None, feed))
        self.assertTrue(v._gesture_mic_adapter.blocked)
        self.assertIsNotNone(v._gesture_mic_adapter.owner)
        self.assertIsNone(v._managed_gesture_session.session_id)

    def test_no_gesture_owner_preserves_manual_stream(self):
        feed = object()
        v = VoiceEngine(SimpleNamespace(
            settings=SimpleNamespace(character_id="capri")),
            visual_feed=feed)
        v.phase = VoicePhase.RECORDING
        v._stream = SimpleNamespace(active=True)
        v._handle("gui_gesture_session", (
            ManagedGestureLifecycle("start", S, START), feed))
        v._handle("gui_gesture_disconnect", (None, feed))
        self.assertEqual(v.phase, VoicePhase.RECORDING)
        self.assertTrue(v._stream.active)

    def test_other_session_exit_preserves_current_lease(self):
        v, feed, closed = make()
        v._handle("gui_gesture_session", (
            ManagedGestureLifecycle("exit", OTHER,
                                    "gmic-" + "f"*32), feed))
        self.assertEqual(closed, [])
        self.assertIsNotNone(v._gesture_mic_adapter.owner)


if __name__ == "__main__":
    unittest.main()
