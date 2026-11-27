"""G23.3q regression for cross-app pointer changes after handoff.

No camera, mic, Windows input or external process.
"""
import unittest
from unittest.mock import patch
from satou.control.gesture_finger_states_g12 import UNKNOWN
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_three_modes_g14 import ThreeGestureGate
from satou.control.gesture_tuning_g15 import GestureTuning
from test_c16_g14_three_gesture_desktop import TestCursor
from test_c16_g193_mapping_runtime_optin import profile


class CrossAppContinuityTests(unittest.TestCase):
    def build(self, mapped=False, enabled=True):
        cursor = TestCursor(initial=(500, 400))
        if mapped:
            gate = MappedGestureGate(cursor.bounds(), cursor,
                                     speed="balanced", tuning=GestureTuning(),
                                     mapping=profile())
        else:
            gate = ThreeGestureGate(cursor.bounds(), cursor, speed="fast")
        gate.external_handoff_enabled = enabled
        return cursor, gate

    def tick(self, gate):
        module = ("satou.control.gesture_mapping_gate_g193" if
                  isinstance(gate, MappedGestureGate) else
                  "satou.control.gesture_three_modes_g14")
        with patch(module+"._require_gesture"):
            return gate.tick(None, UNKNOWN, 100, control=None, lease=None)

    def test_mapping_native_mouse_move_pauses_not_stops(self):
        cursor, gate = self.build(mapped=True)
        cursor.xy = (900, 620)
        result = self.tick(gate)
        self.assertEqual(result.reason, "external_pointer_handoff")
        self.assertFalse(gate.finished)

    def test_legacy_native_mouse_move_pauses_not_stops(self):
        cursor, gate = self.build()
        cursor.xy = (900, 620)
        result = self.tick(gate)
        self.assertEqual(result.reason, "external_pointer_handoff")
        self.assertFalse(gate.finished)

    def test_mapping_native_physical_click_pauses(self):
        cursor, gate = self.build(mapped=True)
        cursor.physical_button = True
        self.assertEqual(self.tick(gate).state, "paused")
        self.assertFalse(gate.finished)

    def test_mapping_legacy_default_still_stops(self):
        cursor, gate = self.build(mapped=True, enabled=False)
        cursor.physical_button = True
        self.assertEqual(self.tick(gate).reason, "mouse_button_held")
        self.assertTrue(gate.finished)

    def test_f12_cannot_be_overridden(self):
        cursor, gate = self.build(mapped=True)
        cursor.f12 = True
        self.assertEqual(self.tick(gate).reason, "emergency_f12")
        self.assertTrue(gate.finished)

    def test_invalid_position_cannot_be_overridden(self):
        cursor, gate = self.build(mapped=True)
        cursor.xy = (999999, -100)
        self.assertEqual(self.tick(gate).reason, "cursor_position_unavailable")
        self.assertTrue(gate.finished)


if __name__ == "__main__":
    unittest.main()
