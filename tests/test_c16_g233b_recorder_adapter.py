"""G23.3b mocked recorder tests. No hardware or camera involved."""
import unittest
from satou.voice.gesture_mic_engine_adapter_g233b import RecorderBoundMicAdapter

S = "a" * 32
OTHER = "b" * 32
START = "gmic-" + "c" * 32
STOP = "gmic-" + "d" * 32


class FakeRecorder:
    def __init__(self):
        self.phase = "idle"
        self.stream = False
        self.starts = 0
        self.stops = []

    def start(self):
        self.starts += 1
        self.phase = "recording"
        self.stream = True

    def stop(self, discard):
        self.stops.append(discard)
        self.phase = "idle" if discard else "processing"
        self.stream = False

    def adapter(self, start=None, stop=None):
        return RecorderBoundMicAdapter(
            phase=lambda: self.phase, stream_active=lambda: self.stream,
            start_recording=start or self.start, stop_recording=stop or self.stop)


def begin(adapter, **changes):
    args = dict(session_id=S, request_id=START, now_ms=1000,
                pose_stable_ms=300, exact_hold_only=True,
                managed_capri=True, voice_ready=True, bridge_connected=True)
    args.update(changes)
    return adapter.begin(**args)


def finish(adapter, **changes):
    args = dict(session_id=S, request_id=STOP, now_ms=1600,
                pose_released=True, emergency_stop=False,
                bridge_connected=True)
    args.update(changes)
    return adapter.finish(**args)


class RecorderAdapterTests(unittest.TestCase):
    def test_default_disabled(self):
        rec = FakeRecorder()
        self.assertIsNone(begin(rec.adapter()))
        self.assertEqual(rec.starts, 0)

    def test_independent_consent(self):
        rec = FakeRecorder()
        adapter = rec.adapter()
        self.assertFalse(adapter.enable(True, False))
        self.assertFalse(adapter.enable(1, True))
        self.assertIsNone(begin(adapter))

    def test_successful_owner_ack(self):
        rec = FakeRecorder()
        adapter = rec.adapter()
        self.assertTrue(adapter.enable(True, True))
        ack = begin(adapter)
        self.assertEqual(rec.starts, 1)
        self.assertEqual(len(ack.owner_token), 37)
        self.assertIsNone(begin(adapter))

    def test_manual_recorder_not_taken_over(self):
        rec = FakeRecorder()
        rec.start()
        adapter = rec.adapter()
        adapter.enable(True, True)
        self.assertIsNone(begin(adapter))
        self.assertEqual(rec.stops, [])

    def test_wrong_session_cannot_finish(self):
        rec = FakeRecorder()
        adapter = rec.adapter()
        adapter.enable(True, True)
        begin(adapter)
        self.assertIsNone(finish(adapter, session_id=OTHER))
        self.assertEqual(rec.stops, [])

    def test_submit_once(self):
        rec = FakeRecorder()
        adapter = rec.adapter()
        adapter.enable(True, True)
        begin(adapter)
        self.assertEqual(finish(adapter), "submit")
        self.assertEqual(rec.stops, [False])
        self.assertIsNone(finish(adapter))

    def test_short_hold_cancels(self):
        rec = FakeRecorder()
        adapter = rec.adapter()
        adapter.enable(True, True)
        begin(adapter)
        self.assertEqual(finish(adapter, now_ms=1100), "cancel")
        self.assertEqual(rec.stops, [True])

    def test_emergency_cancels(self):
        rec = FakeRecorder()
        adapter = rec.adapter()
        adapter.enable(True, True)
        begin(adapter)
        self.assertEqual(finish(adapter, emergency_stop=True,
                                pose_released=False), "cancel")
        self.assertEqual(rec.stops, [True])

    def test_start_failure_blocks_retry(self):
        rec = FakeRecorder()
        def fail():
            raise RuntimeError("synthetic")
        adapter = rec.adapter(start=fail)
        adapter.enable(True, True)
        self.assertIsNone(begin(adapter))
        self.assertTrue(adapter.blocked)
        self.assertFalse(adapter.enable(True, True))

    def test_stop_failure_retains_owner(self):
        rec = FakeRecorder()
        def fail(_discard):
            raise RuntimeError("synthetic")
        adapter = rec.adapter(stop=fail)
        adapter.enable(True, True)
        begin(adapter)
        self.assertIsNone(finish(adapter))
        self.assertTrue(adapter.blocked)
        self.assertIsNotNone(adapter.owner)

    def test_disable_does_not_touch_owner(self):
        rec = FakeRecorder()
        adapter = rec.adapter()
        adapter.enable(True, True)
        begin(adapter)
        adapter.disable()
        self.assertEqual(rec.stops, [])
        self.assertIsNotNone(adapter.owner)

    def test_missing_state_ack_blocks(self):
        rec = FakeRecorder()
        adapter = rec.adapter(start=lambda: None)
        adapter.enable(True, True)
        self.assertIsNone(begin(adapter))
        self.assertTrue(adapter.blocked)


if __name__ == "__main__":
    unittest.main()
