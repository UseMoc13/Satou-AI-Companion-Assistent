"""G14.4 startup center and scroll cursor immobility (fake devices only).

These tests do not open real cameras, move the native cursor or contact cloud.
"""
from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_states_g12 import classify_fingers
from satou.control.gesture_runtime_g14 import run_g14
from satou.control.gesture_three_modes_g14 import ThreeGestureGate
import test_c16_g14_three_gesture_desktop as fixtures


class CenterCursor(fixtures.TestCursor):
    def __init__(self, *, fail_move=False):
        super().__init__()
        self.fail_move = fail_move
        self.primary_center_calls = 0

    def primary_screen_center(self):
        self.primary_center_calls += 1
        return (960, 540)

    def move(self, x, y):
        if self.fail_move:
            return False
        return super().move(x, y)


class CenterAtStartupTests(unittest.TestCase):
    def setUp(self):
        self.session = fixtures.G14MockRuntimeTests()
        self.session.setUp()
        self.addCleanup(self.session.doCleanups)
        self.session.cv.escape_at = 18
        self.cursor = CenterCursor()

    def run_mock(self):
        from test_c16_gesture_g6_3b_camera_cursor_bridge import Monotonic
        from satou.control.gesture_prearm_stability_g6_3b44 import PrearmDecision

        # Forced ready for focus on centering; still checks permissions,
        # physical buttons, F12, actual camera and cursor postconditions.
        with patch("satou.control.gesture_runtime_g14.CursorPrearmStability"
                   ) as prearm:
            prearm.return_value.observe.return_value = PrearmDecision(
                "ready", "stable_baseline", origin=self.cursor.position())
            return run_g14(
                control=self.session.owner, lease=self.session.lease,
                approved=True, speed="balanced",
                model_path=self.session.model, cv2_module=self.session.cv,
                mp_module=self.session.mp,
                cursor_factory=lambda: self.cursor, clock=Monotonic())

    def test_center_is_applied_exactly_once_before_gesture_control(self):
        out = self.run_mock()
        self.assertEqual(out.reason, "user_stop")
        self.assertEqual(self.cursor.primary_center_calls, 1)
        self.assertEqual(self.cursor.moves[0], (960, 540))
        # The FIRST authorized OS move centers the pointer. After the
        # session arms, valid index-only motion may legitimately move it
        # again; the final position need not remain at the center.
        self.assertGreaterEqual(len(self.cursor.moves), 1)
        # The gate can subsequently bring the pointer back to the middle;
        # only the startup centering METHOD must run once.
        self.assertEqual(self.cursor.primary_center_calls, 1)
        self.assertTrue(self.session.cv.capture.released)

    def test_failed_center_fails_closed_before_any_held_action(self):
        self.cursor.fail_move = True
        out = self.run_mock()
        self.assertEqual(out.reason, "cursor_center_failed")
        self.assertEqual(out.left_clicks + out.right_clicks + out.scrolls, 0)
        self.assertEqual(self.cursor.moves, [])
        self.assertTrue(self.session.cv.capture.released)

    def test_no_permission_blocks_without_cursor_creation(self):
        from pathlib import Path
        result = run_g14(control=self.session.owner, lease=self.session.lease,
                         approved=False, model_path=self.session.model,
                         cursor_factory=lambda: self.fail("cursor created"))
        self.assertEqual(result.reason, "explicit_approval_required")
        self.assertEqual(self.cursor.primary_center_calls, 0)


class ScrollStaysOnTargetTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = CenterCursor()
        self.cursor.move(960, 540)  # simulate authorized startup centering
        self.gate = ThreeGestureGate(self.cursor.bounds(), self.cursor,
                                     speed="balanced")

    def tick(self, pose, timestamp, dx=0, dy=0):
        from satou.control.gesture_intent_g6 import NormalizedPoint
        points = fixtures.pose(pose)
        points = [NormalizedPoint(p.x+dx,p.y+dy) for p in points]
        return self.gate.tick(points, classify_fingers(points), timestamp,
                              control=self.owner, lease=self.lease)

    def test_scroll_four_directions_never_call_cursor_move(self):
        self.tick("NEUTRAL", 0)
        self.tick("NEUTRAL", 150)
        self.tick("DRAG", 300)
        self.tick("DRAG", 500)
        for timestamp, dx, dy in (
                (600, .06, 0), (700, -.06, 0),
                (800, 0, .06), (900, 0, -.06)):
            self.tick("DRAG", timestamp, dx, dy)
        self.assertEqual(self.cursor.position(), (960, 540))
        self.assertEqual(self.cursor.moves, [(960, 540)])
        self.assertEqual(set(self.cursor.scroll_directions),
                         {"right", "left", "down", "up"})
        self.assertEqual(self.cursor.downs, 0)

    def test_open_palm_after_scroll_never_changes_cursor(self):
        self.tick("NEUTRAL", 0)
        self.tick("NEUTRAL", 150)
        self.tick("DRAG", 300)
        self.tick("DRAG", 500)
        self.tick("DRAG", 600, dy=.06)
        self.tick("NEUTRAL", 750, dx=.10)
        self.assertEqual(self.cursor.moves, [(960, 540)])
        self.assertEqual(self.cursor.position(), (960, 540))


if __name__ == "__main__":
    unittest.main()
