"""G23.3o offline cross-app pointer handoff and Shaka geometry guards."""
import unittest

from satou.control.gesture_finger_states_g12 import FingerPattern
from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_mic_pose_match_g233n import (
    strong_shaka_thumb_geometry,
)
from satou.control.gesture_pointer_mapping_g6_2 import ScreenRect
from satou.control.gesture_three_modes_g14 import ThreeGestureGate
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_tuning_g15 import GestureTuning
from test_c16_g193_mapping_runtime_optin import profile
from test_c16_g14_three_gesture_desktop import TestCursor


def shaka_hand(*, thumb_open):
    pts = [NormalizedPoint(0.5, 0.5) for _ in range(21)]
    pts[0] = NormalizedPoint(0.5, 0.9)
    pts[9] = NormalizedPoint(0.5, 0.55)
    pts[5] = NormalizedPoint(0.4, 0.57)
    pts[2] = NormalizedPoint(0.3, 0.65)
    pts[3] = (NormalizedPoint(0.22, 0.58) if thumb_open else
              NormalizedPoint(0.34, 0.64))
    pts[4] = (NormalizedPoint(0.05, 0.58) if thumb_open else
              NormalizedPoint(0.36, 0.63))
    return pts


def finger_pattern(thumb):
    states = (thumb, False, False, False, True)
    return FingerPattern(states, "UNSURE", None if thumb is None else
                         sum(states))


class CrossAppHandoffTests(unittest.TestCase):
    def make(self):
        cursor = TestCursor(initial=(500, 400))
        gate = ThreeGestureGate(ScreenRect(0, 0, 1920, 1080),
                                cursor, speed="fast", session_limit_ms=None)
        return cursor, gate

    def test_external_mouse_rebases_after_release(self):
        cursor, gate = self.make()
        cursor.xy = (1040, 640)
        self.assertTrue(gate.resume_after_external_pointer(1000))
        self.assertEqual(gate.expected, (1040, 640))
        self.assertFalse(gate.ready)
        self.assertFalse(gate.pose_authorized)
        self.assertFalse(gate.finished)

    def test_mouse_button_during_handoff_cannot_rebase(self):
        cursor, gate = self.make()
        cursor.physical_button = True
        self.assertFalse(gate.resume_after_external_pointer(1000))
        self.assertEqual(gate.expected, (500, 400))

    def test_f12_is_still_emergency_stop(self):
        cursor, gate = self.make()
        cursor.f12 = True
        self.assertFalse(gate.resume_after_external_pointer(1000))

    def test_invalid_position_cannot_rebase(self):
        cursor, gate = self.make()
        cursor.xy = (99999, 88888)
        self.assertFalse(gate.resume_after_external_pointer(1000))

    def test_held_gesture_button_must_release_before_rebase(self):
        cursor, gate = self.make()
        gate.hold_button = "LEFT"
        cursor.held = True
        cursor.xy = (1000, 700)
        self.assertTrue(gate.resume_after_external_pointer(1000))
        self.assertEqual(cursor.ups, 1)
        self.assertFalse(cursor.held)

    def test_failed_button_release_blocks_rebase(self):
        cursor, gate = self.make()
        gate.hold_button = "LEFT"
        cursor.held = True
        cursor.fail_release = True
        self.assertFalse(gate.resume_after_external_pointer(1000))

    def test_mapped_handoff_requires_neutral_not_immediate_click(self):
        cursor = TestCursor(initial=(500, 400))
        gate = MappedGestureGate(cursor.bounds(), cursor, speed="balanced",
                                tuning=GestureTuning(), mapping=profile(
                                    shaka={"Enabled": True,
                                           "ActionId": "left_click",
                                           "TriggerEnabled": True,
                                           "HoldEnabled": False}))
        gate.ready = True
        gate.pose_authorized = True
        gate._trigger_fired = True
        cursor.xy = (1200, 600)
        self.assertTrue(gate.resume_after_external_pointer(800))
        self.assertEqual(gate.expected, (1200, 600))
        self.assertFalse(gate.ready)
        self.assertFalse(gate.pose_authorized)
        self.assertFalse(gate._trigger_fired)
        self.assertEqual(gate.pose, "neutral_none")

    def test_mapped_rearm_denied_while_f12_is_down(self):
        cursor = TestCursor(initial=(500, 400))
        gate = MappedGestureGate(cursor.bounds(), cursor, speed="balanced",
                                tuning=GestureTuning(), mapping=profile())
        cursor.f12 = True
        self.assertFalse(gate.resume_after_external_pointer(300))
        self.assertEqual(gate.expected, (500, 400))

    def test_strong_shaka_outward_thumb_rescues_false_label(self):
        self.assertTrue(strong_shaka_thumb_geometry(
            shaka_hand(thumb_open=True), finger_pattern(False)))

    def test_strong_shaka_rescues_uncertain_thumb_only(self):
        self.assertTrue(strong_shaka_thumb_geometry(
            shaka_hand(thumb_open=True), finger_pattern(None)))

    def test_bent_thumb_pinky_only_does_not_become_shaka(self):
        self.assertFalse(strong_shaka_thumb_geometry(
            shaka_hand(thumb_open=False), finger_pattern(False)))

    def test_wrong_three_fingers_cannot_become_shaka(self):
        self.assertFalse(strong_shaka_thumb_geometry(
            shaka_hand(thumb_open=True),
            FingerPattern((False, True, False, False, True), "OTHER", 2)))


if __name__ == "__main__":
    unittest.main()
