"""G14.4: offline synthetic slow-pointer smoothness and scroll usability.

Pure fake hand, fake cursor, fake Win32 packets; never opens camera,
controls physical mouse, saves images or contacts cloud.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import math
import unittest
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_states_g12 import classify_fingers
from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_three_modes_g14 import (
    ThreeGestureGate, NEUTRAL_DWELL_MS, MOTION_WAKE_PALM,
    MOTION_START_SOFTEN, SCROLL_DISPLACEMENT, SCROLL_RETURN_ZONE,
    SCROLL_INTERVAL_MS,
)
from satou.control.gesture_runtime_g14 import (
    APPROVAL, G14Result, main as g144_main,
)
from test_c16_g14_three_gesture_desktop import TestCursor as FakeCursor, pose


class G144SmoothingTests(unittest.TestCase):
    def setUp(self):
        self.control = ExclusiveControl()
        self.control.request(ControlMode.GESTURE)
        self.lease = self.control.acknowledge_started(ControlMode.GESTURE)
        self.cursor = FakeCursor()
        self.gate = ThreeGestureGate(
            self.cursor.bounds(), self.cursor, speed="balanced")

    def step(self, name, timestamp, x=0.0, y=0.0):
        hand = pose(name)
        pts = [NormalizedPoint(p.x + x, p.y + y) for p in hand]
        pattern = classify_fingers(pts)
        return self.gate.tick(
            pts, pattern, timestamp,
            control=self.control, lease=self.lease)

    def arm(self):
        self.step("NEUTRAL", 0)
        self.step("NEUTRAL", 50)
        self.step("NEUTRAL", 100)
        self.step("NEUTRAL", 150)
        self.assertTrue(self.gate.ready)

    def test_exact_neutral_dwell_is_150ms(self):
        self.assertEqual(NEUTRAL_DWELL_MS, 150)
        self.step("NEUTRAL", 0)
        self.step("NEUTRAL", 100)
        self.assertFalse(self.gate.ready)
        self.step("NEUTRAL", 150)
        self.assertTrue(self.gate.ready)

    def test_slow_motion_emits_many_small_steps_not_sudden_large_jump(self):
        self.arm()
        for i in range(80):
            self.step("INDEX_ONLY", 200+i*33, x=i*.0002)
        self.assertGreater(len(self.cursor.moves), 38)
        path = [(500, 400)] + self.cursor.moves
        dx = [abs(a[0]-b[0]) for a,b in zip(path,path[1:])]
        self.assertLessEqual(max(dx), 5)
        self.assertGreater(self.cursor.xy[0]-500, 25)
        self.assertEqual(self.cursor.left_clicks, 0)
        self.assertEqual(self.cursor.right_clicks, 0)

    def test_negative_slow_motion_keeps_pixel_substeps(self):
        self.arm()
        for i in range(65):
            self.step("INDEX_ONLY", 200+i*33, x=-i*.0002)
        self.assertLess(self.cursor.xy[0], 470)
        self.assertGreater(len(self.cursor.moves), 25)

    def test_subpixel_target_is_fractional_even_before_pointer_moves(self):
        self.arm()
        for i in range(12):
            self.step("INDEX_ONLY", 200+i*33, x=i*.0002)
        self.assertIsInstance(self.gate.virtual_position[0], float)
        # New implementation must retain fractional pixel position.
        self.assertNotEqual(
            self.gate.virtual_position[0],
            float(round(self.gate.virtual_position[0])))

    def test_alternating_camera_jitter_remains_filtered(self):
        self.arm()
        for i in range(70):
            offset = .0018 if i%2 else -.0018
            self.step("INDEX_ONLY", 200+i*33, x=offset)
        self.assertEqual(self.cursor.moves, [])

    def test_mouse_drift_still_stops_immediately(self):
        self.arm()
        for i in range(10):
            self.step("INDEX_ONLY", 200+i*33, x=i*.003)
        self.cursor.xy = (880, 600)
        result = self.step("INDEX_ONLY", 600, x=.03)
        self.assertEqual(result.reason, "manual_pointer_takeover")
        self.assertTrue(self.gate.finished)

    def test_f12_stops_without_mouse_move(self):
        self.arm()
        self.cursor.f12 = True
        result = self.step("INDEX_ONLY", 200, x=.2)
        self.assertEqual(result.reason, "emergency_f12")
        self.assertEqual(self.cursor.moves, [])

    def test_open_palm_still_freezes_and_resets_subpixel_history(self):
        self.arm()
        for i in range(10):
            self.step("INDEX_ONLY", 200+i*33, x=i*.004)
        moved = self.gate.moves
        self.step("NEUTRAL", 530)
        self.assertEqual(self.gate.moves, moved)
        self.assertIsNone(self.gate.filtered_point)
        self.assertIsNone(self.gate.point)
        self.assertEqual(
            self.gate.virtual_position,
            (float(self.gate.expected[0]), float(self.gate.expected[1])))

    def test_frame_step_never_exceeds_balanced_limit(self):
        self.arm()
        for i in range(20):
            self.step("INDEX_ONLY", 200+i*33, x=i*.015)
        pts = [(500,400)] + self.cursor.moves
        jumps = [abs(q[0]-p[0]) for p,q in zip(pts,pts[1:])]
        self.assertTrue(jumps)
        self.assertLessEqual(max(jumps), 54)


class G144ScrollTuningTests(unittest.TestCase):
    def setUp(self):
        self.control = ExclusiveControl()
        self.control.request(ControlMode.GESTURE)
        self.lease = self.control.acknowledge_started(ControlMode.GESTURE)
        self.cursor = FakeCursor()
        self.gate = ThreeGestureGate(
            self.cursor.bounds(), self.cursor, speed="balanced")

    def tick(self, name, ts, x=0.0, y=0.0):
        pts = [NormalizedPoint(p.x + x, p.y + y) for p in pose(name)]
        return self.gate.tick(
            pts, classify_fingers(pts), ts,
            control=self.control, lease=self.lease)

    def center(self):
        self.tick("NEUTRAL", 0)
        self.tick("NEUTRAL", 150)
        self.tick("DRAG", 200)
        self.tick("DRAG", 350)
        self.assertEqual(self.gate.pose, "SCROLL")

    def test_scroll_activates_with_smaller_than_previous_threshold(self):
        self.assertLess(SCROLL_DISPLACEMENT, .032)
        self.center()
        result = self.tick("DRAG", 470, y=.022)
        self.assertEqual(result.reason, "scroll_down")
        self.assertEqual(self.cursor.scroll_directions, ["down"])

    def test_small_fist_motion_does_not_scroll(self):
        self.center()
        self.tick("DRAG", 470, x=.010)
        self.tick("DRAG", 590, x=-.009)
        self.assertEqual(self.cursor.scroll_directions, [])

    def test_return_to_origin_stops_repeated_scrolling(self):
        self.center()
        self.tick("DRAG", 470, y=.022)
        self.tick("DRAG", 590)
        self.tick("DRAG", 710)
        self.assertEqual(self.cursor.scroll_directions, ["down"])
        self.assertLess(SCROLL_RETURN_ZONE, .015)

    def test_scroll_interval_still_bounded(self):
        self.assertGreaterEqual(SCROLL_INTERVAL_MS, 90)
        self.center()
        for t in (470, 510, 590):
            self.tick("DRAG", t, y=.022)
        self.assertEqual(self.cursor.scroll_directions, ["down", "down"])

    def test_four_directions_still_separate(self):
        self.center()
        self.tick("DRAG", 470, x=.022)
        self.tick("DRAG", 590, x=-.022)
        self.tick("DRAG", 710, y=.022)
        self.tick("DRAG", 830, y=-.022)
        self.assertEqual(self.cursor.scroll_directions,
                         ["right", "left", "down", "up"])
        self.assertEqual(self.cursor.moves, [])
        self.assertEqual(self.cursor.downs, 0)
        self.assertEqual(self.cursor.right_downs, 0)

    def test_f12_stops_before_scroll(self):
        self.center()
        self.cursor.f12 = True
        self.assertEqual(self.tick("DRAG", 470, y=.022).reason,
                         "emergency_f12")
        self.assertEqual(self.cursor.scroll_directions, [])


class G144ConsentTests(unittest.TestCase):
    def test_changed_scroll_sensitivity_requires_new_approval(self):
        self.assertEqual(APPROVAL, "IZINKAN KONTROL GESTUR DESKTOP G14.4")
        with patch("builtins.input", return_value=
                   "IZINKAN KONTROL GESTUR DESKTOP G14.3"), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock"
                   ) as locked, redirect_stdout(io.StringIO()):
            self.assertEqual(g144_main(["--three-gesture-balanced"]), 1)
        locked.assert_not_called()

    def test_exact_approval_still_uses_locked_balanced_profile(self):
        with patch("builtins.input", return_value=APPROVAL), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock",
                   side_effect=lambda fn: fn()) as lock, \
             patch("satou.control.gesture_runtime_g14.run_g14",
                   return_value=G14Result("stopped", "emergency_f12")
                   ) as session, redirect_stdout(io.StringIO()):
            self.assertEqual(g144_main(["--three-gesture-balanced"]), 0)
        self.assertEqual(lock.call_count, 1)
        self.assertEqual(session.call_args.kwargs["speed"], "balanced")


if __name__ == "__main__":
    unittest.main()
