"""G23.3m: Gesture Control is the only voice pose source.

Offline and synthetic only: no camera, microphone, desktop input or cloud.
"""
import inspect
import unittest
from types import SimpleNamespace

from satou.control.gesture_mapping_profile_g193 import parse_mapping_snapshot
from satou.control.gesture_mic_pose_edges_g233k import HoldToTalkPoseEdges
from satou.desktop_bridge.gesture_session_g233i import ManagedGestureLifecycle
from satou.voice.engine import VoiceEngine
from test_c16_g193_mapping_runtime_optin import document, encode


class GestureControlSoleSourceTests(unittest.TestCase):
    def test_mapping_parser_exposes_no_mic_permission_override(self):
        self.assertNotIn("permitted_mic_pose",
                         inspect.signature(parse_mapping_snapshot).parameters)

    def test_enabled_old_mic_mapping_blocked_even_hold_only(self):
        self.assertIsNone(parse_mapping_snapshot(encode(document(
            shaka=dict(Enabled=True, ActionId="capri_mic_hold",
                       TriggerEnabled=False, HoldEnabled=True,
                       MoveCursor=False)))))

    def test_disabled_old_mic_row_is_inert(self):
        snapshot = parse_mapping_snapshot(encode(document(
            shaka=dict(Enabled=False, ActionId="capri_mic_hold"))))
        self.assertIsNotNone(snapshot)
        self.assertFalse(snapshot.for_pose("shaka").enabled)

    def test_shaka_mic_pose_edges_require_stable_hold(self):
        edge = HoldToTalkPoseEdges("shaka")
        self.assertIsNone(edge.observe("shaka", 10))
        self.assertIsNone(edge.observe("shaka", 309))
        self.assertEqual(edge.observe("shaka", 310), "hold")

    def test_gesture_control_without_mic_consent_keeps_adapter_off(self):
        feed = object()
        engine = VoiceEngine(
            SimpleNamespace(settings=SimpleNamespace(character_id="capri")),
            visual_feed=feed)
        engine._voice_ready = True
        engine._handle("gui_gesture_session", (
            ManagedGestureLifecycle("start", "a"*32, "gmic-"+"b"*32,
                                    False, ""), feed))
        self.assertIsNone(engine._gesture_mic_adapter.owner)
        self.assertFalse(engine._managed_gesture_session.mic_allowed)

    def test_explicit_control_consent_retains_exact_pose(self):
        feed = object()
        engine = VoiceEngine(
            SimpleNamespace(settings=SimpleNamespace(character_id="capri")),
            visual_feed=feed)
        engine._voice_ready = True
        engine._handle("gui_gesture_session", (
            ManagedGestureLifecycle("start", "a"*32, "gmic-"+"b"*32,
                                    True, "shaka"), feed))
        self.assertEqual(engine._managed_gesture_session.hold_pose, "shaka")
        self.assertTrue(engine._managed_gesture_session.mic_allowed)
        self.assertIsNone(engine._gesture_mic_adapter.owner)


if __name__ == "__main__":
    unittest.main()
