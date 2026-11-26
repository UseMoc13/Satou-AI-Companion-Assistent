"""G14.1: thumb-on-palm deadzone and cursor-only default, fake inputs.

No real camera, Win32 API, input injection, user screen, files or cloud.
"""
from __future__ import annotations

import unittest
from contextlib import redirect_stdout
import io
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_states_g12 import FingerPattern, UNKNOWN
from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_palm_deadzone_g141 import (
    apply_palm_deadzone, classify_g14_fingers, thumb_inside_palm,
    palm_preview_polygon, draw_palm_deadzone,
)
from satou.control.gesture_runtime_g14 import (
    main as g141_main, APPROVAL as G141_APPROVAL,
)
from satou.control.gesture_three_modes_g14 import (
    ThreeGestureGate, GESTURES, PALM_MOTION_DEADZONE,
)
from test_c16_g12_cvzone_finger_preview import PreviewCV, hand, rotated
from test_c16_g14_three_gesture_desktop import (
    TestCursor as FakePointer, pose as pose_fixture,
)


class PalmDeadzoneTests(unittest.TestCase):
    def test_tucked_thumb_detected_inside_palm(self):
        self.assertTrue(thumb_inside_palm(hand()))

    def test_g14_thumb_false_positive_is_masked_inside_palm(self):
        points = hand(index=True)
        mistaken = FingerPattern(
            (True, True, False, False, False), "THUMB_INDEX", 2)
        filtered = apply_palm_deadzone(points, mistaken)
        self.assertEqual(filtered.states,
                         (False, True, False, False, False))
        self.assertEqual(filtered.label, "INDEX_ONLY")
        self.assertEqual(filtered.count, 1)

    def test_false_fist_thumb_is_corrected_before_drag_classification(self):
        points = hand()
        mistaken = FingerPattern(
            (True, False, False, False, False), "THUMB_ONLY", 1)
        result = apply_palm_deadzone(points, mistaken)
        self.assertEqual(result.label, "FIST")
        self.assertEqual(GESTURES[result.states], "DRAG")

    def test_real_raised_thumb_outside_palm_kept_open(self):
        points = hand(thumb=True, index=True)
        self.assertFalse(thumb_inside_palm(points))
        result = classify_g14_fingers(points)
        self.assertEqual(result.states,
                         (True, True, False, False, False))
        self.assertEqual(GESTURES[result.states], "LEFT_CLICK")

    def test_index_only_maps_cursor_only_not_left_click(self):
        points = hand(index=True)
        result = classify_g14_fingers(points)
        self.assertEqual(result.states,
                         (False, True, False, False, False))
        self.assertNotIn(result.states, GESTURES)

    def test_tucked_thumb_deadzone_mirror_invariant(self):
        points = hand()
        mirrored = [NormalizedPoint(1-p.x, p.y) for p in points]
        self.assertTrue(thumb_inside_palm(mirrored))

    def test_tucked_thumb_deadzone_rotation_invariant(self):
        for angle in (40, -60, 90):
            with self.subTest(angle=angle):
                self.assertTrue(thumb_inside_palm(
                    rotated(hand(), angle)))

    def test_thumb_approaching_index_outside_palm_not_masked(self):
        points = hand(thumb=True, index=True)
        points[4] = NormalizedPoint(.30, .45)
        self.assertFalse(thumb_inside_palm(points))

    def test_invalid_hand_never_forces_thumb_fold(self):
        self.assertFalse(thumb_inside_palm(None))
        self.assertFalse(thumb_inside_palm(hand()[:-1]))
        self.assertEqual(classify_g14_fingers(hand()[:-1]), UNKNOWN)

    def test_ambiguous_other_fingers_stay_uncertain(self):
        points = hand()
        mistaken = FingerPattern((True, None, False, False, False),
                                 "UNSURE", None)
        result = apply_palm_deadzone(points, mistaken)
        self.assertEqual(result.states,
                         (False, None, False, False, False))
        self.assertEqual(result.label, "UNSURE")
        self.assertIsNone(result.count)

    def test_deadzone_outline_has_four_bounded_corners(self):
        polygon = palm_preview_polygon(hand(), 640, 480)
        self.assertEqual(len(polygon), 4)
        self.assertTrue(all(0 <= x < 640 and 0 <= y < 480
                            for x, y in polygon))

    def test_deadzone_is_drawn_locally_without_os_input(self):
        class Frame:
            shape = (480, 640, 3)
        cv = PreviewCV()
        self.assertTrue(draw_palm_deadzone(cv, Frame(), hand()))
        self.assertEqual(len(cv.lines), 4)
        self.assertEqual(cv.circles, [])


class CursorOnlyActionIsolationTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = FakePointer()
        self.gate = ThreeGestureGate(
            self.cursor.bounds(), self.cursor, speed="balanced")

    def step(self, p, ms):
        return self.gate.tick(
            p, classify_g14_fingers(p) if p else UNKNOWN,
            ms, control=self.owner, lease=self.lease)

    def test_index_only_may_move_but_cannot_click(self):
        for t in range(0, 500, 100):
            self.step(hand(thumb=True, index=True, middle=True,
                           ring=True, pinky=True), t)
        for i, t in enumerate(range(500, 1900, 100)):
            p = hand(index=True)
            p = [NormalizedPoint(q.x+i*.02, q.y) for q in p]
            self.step(p, t)
        self.assertGreater(self.gate.moves, 0)
        self.assertEqual(self.cursor.left_clicks, 0)
        self.assertEqual(self.cursor.right_clicks, 0)
        self.assertEqual(self.cursor.downs, 0)

    def test_open_palm_moves_without_click(self):
        for i, t in enumerate(range(0, 1500, 100)):
            p = hand(thumb=True, index=True, middle=True,
                     ring=True, pinky=True)
            p = [NormalizedPoint(q.x+i*.02, q.y) for q in p]
            self.step(p, t)
        self.assertGreater(self.gate.moves, 0)
        self.assertEqual(self.cursor.left_clicks, 0)
        self.assertEqual(self.cursor.right_clicks, 0)

    def test_very_small_palm_jitter_stays_in_deadzone(self):
        self.assertGreater(PALM_MOTION_DEADZONE, .004)
        self.step(hand(thumb=True, index=True, middle=True,
                       ring=True, pinky=True), 0)
        for i in range(1, 12):
            offset = .002 if i % 2 else -.002
            p = hand(thumb=True, index=True, middle=True,
                     ring=True, pinky=True)
            p = [NormalizedPoint(q.x+offset, q.y) for q in p]
            self.step(p, i*100)
        self.assertEqual(self.gate.moves, 0)

    def test_slow_palm_motion_accumulates_without_per_frame_jumps(self):
        for i in range(8):
            p = hand(thumb=True, index=True, middle=True,
                     ring=True, pinky=True)
            p = [NormalizedPoint(q.x+i*.006, q.y) for q in p]
            self.step(p, i*100)
        self.assertGreater(self.gate.moves, 0)
        self.assertEqual(self.cursor.left_clicks, 0)
        self.assertEqual(self.cursor.right_clicks, 0)

    def test_no_hand_always_freezes_cursor(self):
        self.step(hand(thumb=True, index=True, middle=True,
                       ring=True, pinky=True), 0)
        for t in range(100, 1000, 100):
            decision = self.step(None, t)
            self.assertEqual(decision.reason, "no_hand_no_interaction")
        self.assertEqual(self.cursor.moves, [])

    def test_undetermined_hand_moves_only_never_arms_actions(self):
        points = hand(thumb=True, index=True, middle=True,
                      ring=True, pinky=True)
        # The gate receives a valid landmark array with ambiguous states,
        # so movement is fine but action prearming stays disabled.
        uncertain = FingerPattern((None, True, False, False, False),
                                  "UNSURE", None)
        for i, t in enumerate(range(0, 800, 100)):
            moved = [NormalizedPoint(p.x+i*.02, p.y) for p in points]
            self.gate.tick(
                moved, uncertain, t,
                control=self.owner, lease=self.lease)
        self.assertGreater(self.gate.moves, 0)
        self.assertFalse(self.gate.ready)
        self.assertEqual(self.cursor.left_clicks, 0)


class G141ConsentTests(unittest.TestCase):
    def test_old_g14_consent_cannot_authorize_changed_hand_map(self):
        self.assertNotEqual(
            G141_APPROVAL, "IZINKAN KONTROL GESTUR DESKTOP G14")
        with patch("builtins.input",
                   return_value="IZINKAN KONTROL GESTUR DESKTOP G14"), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock"
                   ) as lock, redirect_stdout(io.StringIO()):
            self.assertEqual(g141_main(["--three-gesture-balanced"]), 1)
        lock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
