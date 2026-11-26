"""G14.4 regression: slow subpixel pointer and sensitive, stronger 4-way scroll.

All tests are synthetic; no real camera or Win32 input is invoked.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import unittest
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_states_g12 import classify_fingers
from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_runtime_g14 import APPROVAL, main
from satou.control.gesture_three_modes_g14 import (
    NEUTRAL_DWELL_MS, PALM_MOTION_DEADZONE, SCROLL_DISPLACEMENT,
    SCROLL_INTERVAL_MS, ThreeGestureGate,
)
from test_c16_g14_three_gesture_desktop import TestCursor, pose


class SubpixelCursorTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = TestCursor()
        self.gate = ThreeGestureGate(self.cursor.bounds(), self.cursor,
                                     speed="balanced")

    def step(self, label, time_ms, dx=0.0, dy=0.0):
        pts = pose(label)
        pts = [NormalizedPoint(p.x + dx, p.y + dy) for p in pts]
        return self.gate.tick(
            pts, classify_fingers(pts), time_ms, control=self.owner,
            lease=self.lease)

    def test_neutral_ready_is_exactly_150ms(self):
        self.assertEqual(NEUTRAL_DWELL_MS, 150)
        self.step("NEUTRAL", 0)
        self.step("NEUTRAL", 149)
        self.assertFalse(self.gate.ready)
        self.step("NEUTRAL", 150)
        self.assertTrue(self.gate.ready)

    def test_small_movement_threshold_is_below_previous_version(self):
        self.assertLess(PALM_MOTION_DEADZONE, .0045)
        self.assertGreater(PALM_MOTION_DEADZONE, 0)

    def test_very_slow_index_travel_eventually_moves(self):
        self.step("INDEX_ONLY", 0)
        for i in range(1, 20):
            self.step("INDEX_ONLY", i*50, i*.00085)
        self.assertGreater(self.gate.moves, 0)
        self.assertGreater(self.cursor.xy[0], 500)

    def test_small_finger_jitter_does_not_causes_drift(self):
        self.step("INDEX_ONLY", 0)
        for i in range(1, 20):
            self.step("INDEX_ONLY", i*50, .0007 if i%2 else -.0007)
        self.assertEqual(self.cursor.xy, (500, 400))

    def test_fractional_cursor_position_retains_remainder(self):
        self.gate._move((.50, .50), 0, palm_mode=True)
        self.gate._move((.5015, .50), 50, palm_mode=True)
        self.assertIsInstance(self.gate.pointer_fractional[0], float)
        self.assertGreater(self.gate.pointer_fractional[0], 500)
        self.assertEqual(self.gate.pointer_fractional[1], 400.0)

    def test_fractional_integrator_resets_at_pose_change(self):
        self.step("INDEX_ONLY", 0)
        for i in range(1, 7):
            self.step("INDEX_ONLY", 100*i, i*.003)
        self.step("NEUTRAL", 700)
        self.assertEqual(self.gate.pointer_fractional[0],
                         float(self.gate.expected[0]))

    def test_max_balanced_step_is_never_exceeded_by_fractional_rounding(self):
        self.step("INDEX_ONLY", 0)
        self.step("INDEX_ONLY", 100, .18)
        self.step("INDEX_ONLY", 200, .21)
        observed = [(500, 400)] + self.cursor.moves
        self.assertTrue(all(
            abs(end[0]-start[0]) <= 54 and
            abs(end[1]-start[1]) <= 54
            for start, end in zip(observed[:-1], observed[1:])))

    def test_open_palm_always_freezes_despite_large_motion(self):
        for i in range(9):
            out = self.step("NEUTRAL", 100*i, i*.03)
            self.assertEqual(out.reason, "open_palm_cursor_frozen")
        self.assertEqual(self.cursor.moves, [])

    def test_f12_still_stops_before_input(self):
        self.cursor.f12 = True
        pts = pose("INDEX_ONLY")
        out = self.gate.tick(pts, classify_fingers(pts), 0,
                             control=self.owner, lease=self.lease)
        self.assertEqual(out.reason, "emergency_f12")
        self.assertEqual(self.cursor.moves, [])


class EasyScrollAndConsentTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = TestCursor()
        self.gate = ThreeGestureGate(self.cursor.bounds(), self.cursor,
                                     speed="balanced")

    def step(self, label, ms, x=0.0, y=0.0):
        points = pose(label)
        points = [NormalizedPoint(p.x+x, p.y+y) for p in points]
        return self.gate.tick(
            points, classify_fingers(points), ms,
            control=self.owner, lease=self.lease)

    def prepare_scroll(self):
        self.step("NEUTRAL", 0)
        self.step("NEUTRAL", 150)
        self.step("DRAG", 300)
        self.step("DRAG", 500)

    def test_scroll_activation_is_easier_than_g143(self):
        self.assertLess(SCROLL_DISPLACEMENT, .032)
        self.prepare_scroll()
        out = self.step("DRAG", 600, y=-.024)
        self.assertEqual(out.reason, "scroll_up")
        self.assertEqual(self.cursor.scroll_directions, ["up"])

    def test_scroll_rate_is_more_responsive(self):
        self.assertLess(SCROLL_INTERVAL_MS, 105)
        self.prepare_scroll()
        self.step("DRAG", 600, x=.03)
        self.step("DRAG", 660, x=.03)
        self.step("DRAG", 700, x=.03)
        self.assertEqual(self.cursor.scroll_directions, ["right", "right"])

    def test_small_scroll_jitter_does_not_fire(self):
        self.prepare_scroll()
        for i, ms in enumerate(range(600, 1100, 100)):
            self.step("DRAG", ms, x=.006 if i%2 else -.006)
        self.assertEqual(self.cursor.scroll_directions, [])

    def test_new_consent_isolated_from_g143(self):
        self.assertEqual(APPROVAL, "IZINKAN KONTROL GESTUR DESKTOP G14.4")
        with patch("builtins.input",
                   return_value="IZINKAN KONTROL GESTUR DESKTOP G14.3"), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock"
                   ) as lock, redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--three-gesture-balanced"]), 1)
        lock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
