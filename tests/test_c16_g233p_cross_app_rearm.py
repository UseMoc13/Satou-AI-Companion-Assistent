"""G23.3p regression: cross-app neutral rearm and safe input suppression."""
import unittest

from satou.control.gesture_handoff_gate_g233p import (
    allow_gate_pose_during_handoff as allow,
)
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_tuning_g15 import GestureTuning
from test_c16_g14_three_gesture_desktop import TestCursor
from test_c16_g193_mapping_runtime_optin import profile


class CrossAppRearmRegression(unittest.TestCase):
    def test_protected_open_palm_must_reach_gate_during_rearm(self):
        self.assertTrue(allow("open_palm", rearm_pending=True))

    def test_other_handshape_suppressed_during_rearm(self):
        self.assertFalse(allow("index_only", rearm_pending=True))

    def test_mic_pose_suppressed_even_without_rearm(self):
        self.assertFalse(allow("shaka", mic_selected=True))

    def test_mic_pose_suppressed_during_rearm(self):
        self.assertFalse(allow("shaka", mic_selected=True, rearm_pending=True))

    def test_cursor_pose_allowed_after_rearm(self):
        self.assertTrue(allow("index_only", rearm_pending=False))

    def test_untrusted_flag_denied(self):
        self.assertFalse(allow("open_palm", rearm_pending=1))

    def test_real_mapped_gate_open_palm_rearms(self):
        cursor = TestCursor()
        gate = MappedGestureGate(cursor.bounds(), cursor, speed="balanced",
                                 tuning=GestureTuning(), mapping=profile())
        gate._pause_release("open_palm", 100)
        self.assertFalse(gate.ready)
        gate._pause_release("open_palm", 260)
        self.assertTrue(gate.ready)
        self.assertEqual(cursor.left_clicks, 0)
        self.assertEqual(cursor.right_clicks, 0)

    def test_no_hand_cannot_rearm_mapping(self):
        cursor = TestCursor()
        gate = MappedGestureGate(cursor.bounds(), cursor, speed="balanced",
                                 tuning=GestureTuning(), mapping=profile())
        gate._pause_release("neutral_none", 100)
        gate._pause_release("neutral_none", 300)
        self.assertFalse(gate.ready)


if __name__ == "__main__":
    unittest.main()
