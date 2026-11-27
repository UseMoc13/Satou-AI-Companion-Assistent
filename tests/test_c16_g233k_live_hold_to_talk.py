"""G23.3k pure pose edges and managed VoiceEngine mic integration tests."""
import json
import unittest
from types import SimpleNamespace

from satou.control.gesture_mic_pose_edges_g233k import HoldToTalkPoseEdges
from satou.desktop_bridge.gesture_session_g233i import (
    ManagedGestureLifecycle, ManagedGestureMicSignal,
    validate_managed_gesture_lifecycle, validate_managed_gesture_mic_signal,
)
from satou.voice.engine import VoiceEngine, VoicePhase

S = "a" * 32
R1 = "gmic-" + "b"*32
R2 = "gmic-" + "c"*32
R3 = "gmic-" + "d"*32
R4 = "gmic-" + "e"*32


def data(kind, action, rid, **fields):
    return json.dumps({"version": 1, "type": kind, "request_id": rid,
                       "payload": {"action": action, "session_id": S,
                                   "character": "capri", **fields}})


def engine(allowed):
    feed = object()
    v = VoiceEngine(SimpleNamespace(
        settings=SimpleNamespace(character_id="capri")),
        visual_feed=feed)
    v._voice_ready = True
    v._handle("gui_gesture_session", (
        ManagedGestureLifecycle("start", S, R1,
                                allowed, "pinky_only" if allowed else ""), feed))
    stops = []
    def start():
        v._stream = SimpleNamespace(active=True)
        v.phase = VoicePhase.RECORDING
    def stop(discard):
        stops.append(discard)
        v._stream = None
        v.phase = VoicePhase.IDLE if discard else VoicePhase.PROCESSING
    v._gesture_mic_adapter._start = start
    v._gesture_mic_adapter._stop = stop
    return v, feed, stops


class LiveHoldToTalkTests(unittest.TestCase):
    def test_pose_stable_then_release(self):
        edge = HoldToTalkPoseEdges("pinky_only")
        self.assertIsNone(edge.observe("pinky_only", 0))
        self.assertIsNone(edge.observe("pinky_only", 299))
        self.assertEqual(edge.observe("pinky_only", 300), "hold")
        self.assertIsNone(edge.observe("open_palm", 900))
        self.assertEqual(edge.observe("open_palm", 1020), "release")

    def test_jitter_does_not_break_held(self):
        edge = HoldToTalkPoseEdges("pinky_only")
        edge.observe("pinky_only", 0)
        edge.observe("pinky_only", 300)
        edge.observe("none", 500)
        self.assertIsNone(edge.observe("pinky_only", 550))
        self.assertIsNone(edge.observe("pinky_only", 660))

    def test_pose_max_time_cancel_and_rearm(self):
        edge = HoldToTalkPoseEdges("pinky_only")
        edge.observe("pinky_only", 0)
        edge.observe("pinky_only", 300)
        self.assertEqual(edge.observe("pinky_only", 20300), "cancel")
        self.assertIsNone(edge.observe("pinky_only", 20400))
        edge.observe("open_palm", 20500)
        edge.observe("pinky_only", 20600)
        self.assertEqual(edge.observe("pinky_only", 20900), "hold")

    def test_button_held_prevents_new_mic(self):
        edge = HoldToTalkPoseEdges("pinky_only")
        edge.observe("pinky_only", 0, buttons_held=True)
        self.assertIsNone(edge.observe("pinky_only", 500, buttons_held=True))

    def test_invalid_pose_rejected(self):
        with self.assertRaises(ValueError):
            HoldToTalkPoseEdges("cursor_move")

    def test_strict_lifecycle_consent(self):
        raw = data("gesture.session", "start", R1,
                   mic_allowed=True, hold_pose="pinky_only")
        event = validate_managed_gesture_lifecycle(raw)
        self.assertTrue(event.mic_allowed)
        self.assertEqual(event.hold_pose, "pinky_only")

    def test_invalid_consent_fails_closed(self):
        raw = data("gesture.session", "start", R1,
                   mic_allowed=True, hold_pose="open_palm")
        self.assertIsNone(validate_managed_gesture_lifecycle(raw))
        raw = data("gesture.session", "start", R1,
                   mic_allowed=1, hold_pose="pinky_only")
        self.assertIsNone(validate_managed_gesture_lifecycle(raw))

    def test_signal_contract(self):
        event = validate_managed_gesture_mic_signal(
            data("gesture.mic.signal", "hold", R2))
        self.assertEqual(event.action, "hold")
        self.assertIsNone(validate_managed_gesture_mic_signal(
            data("gesture.mic.signal", "send_audio", R2)))

    def test_unconsented_hold_never_opens_recorder(self):
        v, feed, stops = engine(False)
        v._handle("gui_gesture_mic_signal", (
            ManagedGestureMicSignal("hold", S, R2), feed))
        self.assertIsNone(v._gesture_mic_adapter.owner)
        self.assertEqual(v.phase, VoicePhase.IDLE)

    def test_consented_hold_starts_single_recorder(self):
        v, feed, stops = engine(True)
        v._handle("gui_gesture_mic_signal", (
            ManagedGestureMicSignal("hold", S, R2), feed))
        self.assertEqual(v.phase, VoicePhase.RECORDING)
        self.assertIsNotNone(v._gesture_mic_adapter.owner)

    def test_release_processes_once(self):
        v, feed, stops = engine(True)
        v._handle("gui_gesture_mic_signal", (
            ManagedGestureMicSignal("hold", S, R2), feed))
        # Synthetic clock: default minimum submit is 500ms; force a
        # later real owner-loop time via ledger lease for offline test.
        import time
        lease = v._gesture_mic_adapter._ledger.ledger.active
        from dataclasses import replace
        v._gesture_mic_adapter._ledger.ledger.active = replace(
            lease, started_ms=lease.started_ms - 600)
        v._handle("gui_gesture_mic_signal", (
            ManagedGestureMicSignal("release", S, R3), feed))
        self.assertEqual(stops, [False])
        self.assertEqual(v.phase, VoicePhase.PROCESSING)

    def test_duplicate_hold_rejected(self):
        v, feed, stops = engine(True)
        msg = ManagedGestureMicSignal("hold", S, R2)
        v._handle("gui_gesture_mic_signal", (msg, feed))
        owner = v._gesture_mic_adapter.owner
        v._handle("gui_gesture_mic_signal", (msg, feed))
        self.assertIs(v._gesture_mic_adapter.owner, owner)

    def test_mismatched_session_cannot_cancel(self):
        v, feed, stops = engine(True)
        v._handle("gui_gesture_mic_signal", (
            ManagedGestureMicSignal("hold", S, R2), feed))
        v._handle("gui_gesture_mic_signal", (
            ManagedGestureMicSignal("cancel", "f"*32, R3), feed))
        self.assertEqual(stops, [])
        self.assertIsNotNone(v._gesture_mic_adapter.owner)

    def test_emergency_cancel_never_submits(self):
        v, feed, stops = engine(True)
        v._handle("gui_gesture_mic_signal", (
            ManagedGestureMicSignal("hold", S, R2), feed))
        v._handle("gui_gesture_mic_signal", (
            ManagedGestureMicSignal("cancel", S, R3), feed))
        self.assertEqual(stops, [True])
        self.assertEqual(v.phase, VoicePhase.IDLE)

    def test_manual_recorder_is_not_borrowed(self):
        v, feed, stops = engine(True)
        v.phase = VoicePhase.RECORDING
        v._stream = SimpleNamespace(active=True)
        v._handle("gui_gesture_mic_signal", (
            ManagedGestureMicSignal("hold", S, R2), feed))
        self.assertIsNone(v._gesture_mic_adapter.owner)
        self.assertEqual(v.phase, VoicePhase.RECORDING)


if __name__ == "__main__":
    unittest.main()
