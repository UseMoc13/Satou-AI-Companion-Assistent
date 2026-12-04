"""G23.3v: camera must survive benign app cursor confinement/handoff.

Offline, all cursor backends are mocked. NO camera, microphone, Windows
input, file system access, cloud or privilege changes.
"""
import unittest
from unittest.mock import patch

from satou.control.gesture_three_modes_g14 import ThreeGestureGate
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_tuning_g15 import GestureTuning
from test_c16_g14_three_gesture_desktop import TestCursor
from test_c16_g193_mapping_runtime_optin import profile


class CrossApplicationLifecycleTests(unittest.TestCase):
    def build(self, mapped=False, allow=True):
        cur = TestCursor(initial=(500, 400))
        gate = (MappedGestureGate(cur.bounds(), cur, speed="balanced",
                                  tuning=GestureTuning(), mapping=profile())
                if mapped else
                ThreeGestureGate(cur.bounds(), cur, speed="fast"))
        gate.external_handoff_enabled = allow
        return cur, gate

    @staticmethod
    def prepare_move(gate):
        gate.point = (0.4, 0.5)
        gate.filtered_point = (0.4, 0.5)
        gate.last_motion_sample_ts = 1

    def test_native_clipped_cursor_yields_bounded_pause(self):
        cur, gate = self.build(allow=True)
        self.prepare_move(gate)
        # Windows accepted SetCursorPos but foreground captured the
        # pointer: the OS returns another valid on-screen position.
        with patch.object(cur, "move", return_value=True):
            problem = gate._move((0.8, 0.5), 200)
        self.assertEqual(problem, "cursor_output_constrained")
        result = gate._cursor_output_failure(problem)
        self.assertEqual((result.state, result.reason),
                         ("paused", "cursor_output_constrained"))
        self.assertFalse(gate.finished)
        self.assertEqual(gate.moves, 0)

    def test_old_mode_clipped_cursor_still_stops(self):
        cur, gate = self.build(allow=False)
        self.prepare_move(gate)
        with patch.object(cur, "move", return_value=True):
            problem = gate._move((0.8, 0.5), 200)
        self.assertEqual(problem, "cursor_postcheck_failed")
        self.assertEqual(gate._cursor_output_failure(problem).state, "stopped")
        self.assertTrue(gate.finished)

    def test_mapped_gate_constrained_has_same_safe_pause(self):
        cur, gate = self.build(mapped=True)
        self.prepare_move(gate)
        with patch.object(cur, "move", return_value=True):
            problem = gate._move((0.8, 0.5), 200)
        self.assertEqual(gate._cursor_output_failure(problem).reason,
                         "cursor_output_constrained")
        self.assertFalse(gate.finished)

    def test_invalid_cursor_readback_remains_fatal(self):
        cur, gate = self.build()
        self.prepare_move(gate)
        def invalid_readback(_x, _y):
            cur.xy = (99999, 200)
            return True
        with patch.object(cur, "move", side_effect=invalid_readback):
            problem = gate._move((0.8, 0.5), 200)
        self.assertEqual(problem, "cursor_postcheck_failed")
        result = gate._cursor_output_failure(problem)
        self.assertEqual(result.state, "stopped")
        self.assertTrue(gate.finished)

    def test_physical_button_race_pauses_native(self):
        _, gate = self.build(mapped=True)
        result = gate._cursor_output_failure("mouse_button_held")
        self.assertEqual(result.reason, "external_pointer_handoff")
        self.assertFalse(gate.finished)

    def test_pointer_takeover_race_pauses_native(self):
        _, gate = self.build()
        result = gate._cursor_output_failure("manual_pointer_takeover")
        self.assertEqual(result.reason, "external_pointer_handoff")
        self.assertFalse(gate.finished)

    def test_injection_failure_remains_fatal(self):
        _, gate = self.build(mapped=True)
        result = gate._cursor_output_failure("gesture_input_failed")
        self.assertEqual(result.state, "stopped")
        self.assertTrue(gate.finished)

    def test_f12_never_suppressed(self):
        _, gate = self.build()
        result = gate._cursor_output_failure("emergency_f12")
        self.assertEqual(result.reason, "emergency_f12")
        self.assertTrue(gate.finished)

    def test_failed_up_never_ignored(self):
        cur, gate = self.build()
        gate.hold_button = "LEFT"
        cur.held = True
        cur.fail_release = True
        result = gate._cursor_output_failure("cursor_output_constrained")
        self.assertEqual((result.state, result.reason),
                         ("stopped", "drag_release_failed"))
        self.assertTrue(gate.finished)

    def test_native_rearm_requires_new_pointer_origin(self):
        cur, gate = self.build(mapped=True)
        gate._cursor_output_failure("cursor_output_constrained")
        cur.xy = (900, 640)
        self.assertTrue(gate.resume_after_external_pointer(300))
        self.assertEqual(gate.expected, (900, 640))
        self.assertFalse(gate.ready)
        self.assertFalse(gate.pose_authorized)


if __name__ == "__main__":
    unittest.main()
