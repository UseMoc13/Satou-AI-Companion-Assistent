"""G23.3l mapped Capri mic consent, Shaka pose and OS-input isolation.

Pure synthetic tests. Never opens camera, microphone or desktop input.
"""
import unittest
from types import SimpleNamespace
from satou.voice.engine import VoiceEngine, VoicePhase
from satou.desktop_bridge.gesture_session_g233i import (
    ManagedGestureLifecycle, ManagedGestureMicSignal,
)

from satou.control.gesture_mapping_profile_g193 import (
    parse_mapping_snapshot,
)
from satou.control.gesture_mic_pose_edges_g233k import (
    HoldToTalkPoseEdges, POSES,
)
from test_c16_g193_mapping_runtime_optin import document, encode


MIC_SH = dict(Enabled=True, ActionId="capri_mic_hold",
              TriggerEnabled=False, HoldEnabled=True, MoveCursor=False)


class MappedMicConsentTests(unittest.TestCase):
    def test_shaka_not_activated_without_mic_consent(self):
        self.assertIsNone(parse_mapping_snapshot(
            encode(document(shaka=MIC_SH))))

    def test_matching_authorized_shaka_is_safe_non_input_rule(self):
        snapshot = parse_mapping_snapshot(
            encode(document(shaka=MIC_SH)), permitted_mic_pose="shaka")
        self.assertIsNotNone(snapshot)
        rule = snapshot.for_pose("shaka")
        self.assertEqual(rule.action, "none")
        self.assertFalse(rule.enabled)
        self.assertFalse(rule.move_cursor)

    def test_wrong_authorized_pose_rejected(self):
        self.assertIsNone(parse_mapping_snapshot(
            encode(document(shaka=MIC_SH)),
            permitted_mic_pose="pinky_only"))

    def test_mic_trigger_forbidden(self):
        row = dict(MIC_SH, TriggerEnabled=True)
        self.assertIsNone(parse_mapping_snapshot(
            encode(document(shaka=row)), permitted_mic_pose="shaka"))

    def test_mic_cursor_move_forbidden(self):
        row = dict(MIC_SH, MoveCursor=True)
        self.assertIsNone(parse_mapping_snapshot(
            encode(document(shaka=row)), permitted_mic_pose="shaka"))

    def test_mic_hold_required(self):
        row = dict(MIC_SH, HoldEnabled=False)
        self.assertIsNone(parse_mapping_snapshot(
            encode(document(shaka=row)), permitted_mic_pose="shaka"))

    def test_two_mic_poses_disallowed_even_with_permission(self):
        self.assertIsNone(parse_mapping_snapshot(
            encode(document(shaka=MIC_SH, pinky_only=MIC_SH)),
            permitted_mic_pose="shaka"))

    def test_approved_mic_pose_cannot_authorize_keyboard(self):
        self.assertIsNone(parse_mapping_snapshot(encode(document(
            shaka=MIC_SH, ring_only=dict(
                Enabled=True, ActionId="keyboard_slot_1",
                TriggerEnabled=True, HoldEnabled=False))),
            permitted_mic_pose="shaka"))

    def test_shaka_hold_edge_is_stable_then_releases(self):
        self.assertIn("shaka", POSES)
        edge = HoldToTalkPoseEdges("shaka")
        self.assertIsNone(edge.observe("shaka", 10))
        self.assertIsNone(edge.observe("shaka", 299))
        self.assertEqual(edge.observe("shaka", 310), "hold")
        self.assertIsNone(edge.observe("open_palm", 800))
        self.assertEqual(edge.observe("open_palm", 920), "release")



class FakeVisualFeed:
    def __init__(self):
        self.states = []

    def publish_gesture_mic_state(self, state):
        self.states.append(state)


class BubbleAckStateTests(unittest.TestCase):
    def make_voice(self, allowed=True):
        feed = FakeVisualFeed()
        engine = VoiceEngine(SimpleNamespace(
            settings=SimpleNamespace(character_id="capri")), visual_feed=feed)
        engine._voice_ready = True
        engine._handle("gui_gesture_session", (
            ManagedGestureLifecycle("start", "a"*32, "gmic-"+"b"*32,
                                    allowed, "shaka" if allowed else ""), feed))
        stops = []
        def start():
            engine._stream = SimpleNamespace(active=True)
            engine.phase = VoicePhase.RECORDING
        def stop(discard):
            stops.append(discard)
            engine._stream = None
            engine.phase = VoicePhase.IDLE
        engine._gesture_mic_adapter._start = start
        engine._gesture_mic_adapter._stop = stop
        return engine, feed, stops

    def test_owner_ack_announces_listening_only_after_start(self):
        engine, feed, _ = self.make_voice()
        self.assertEqual(feed.states, [])
        engine._handle("gui_gesture_mic_signal", (
            ManagedGestureMicSignal("hold", "a"*32, "gmic-"+"c"*32), feed))
        self.assertEqual(feed.states, ["started"])
        self.assertEqual(engine.phase, VoicePhase.RECORDING)

    def test_cancel_closes_listening_without_submitting(self):
        engine, feed, stops = self.make_voice()
        engine._handle("gui_gesture_mic_signal", (
            ManagedGestureMicSignal("hold", "a"*32, "gmic-"+"c"*32), feed))
        engine._handle("gui_gesture_mic_signal", (
            ManagedGestureMicSignal("cancel", "a"*32, "gmic-"+"d"*32), feed))
        self.assertEqual(feed.states, ["started", "cancelled"])
        self.assertEqual(stops, [True])

    def test_unconsented_pose_never_announces_listening(self):
        engine, feed, stops = self.make_voice(False)
        engine._handle("gui_gesture_mic_signal", (
            ManagedGestureMicSignal("hold", "a"*32, "gmic-"+"c"*32), feed))
        self.assertEqual(feed.states, [])
        self.assertEqual(stops, [])


if __name__ == "__main__":
    unittest.main()
