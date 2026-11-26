"""G12.3: moderate thumb opening, fingertip-near-touch and visual bones.

All fixtures are SYNTHETIC. The only OpenCV calls go into a fake class;
no real camera, Windows cursor, mouse buttons or cloud service are used.
"""
from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_finger_states_g12 import classify_fingers, UNKNOWN
from satou.control.gesture_finger_skeleton_g123 import (
    FingerSkeletonPreview, FINGERTIPS, HAND_CONNECTIONS, hand_pixels,
)
from satou.control.gesture_camera_g6_1 import preview_local_camera
from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from test_c16_gesture_g6_3b_camera_cursor_bridge import FakeMP, Monotonic
import test_c16_g12_cvzone_finger_preview as _g12_fixture
from test_c16_g12_cvzone_finger_preview import (
    PreviewCV, hand, rotated,
)
from test_c16_g122_thumb_palm_fold import thumb_tucked_into_palm


def moderately_open_thumb(*, others=False):
    points = hand(index=others, middle=others, ring=others, pinky=others)
    points[4] = NormalizedPoint(0.23, 0.56)
    return points


def approaching_fingertip(*, curled=False):
    points = hand(index=True)
    if curled:
        points[4] = NormalizedPoint(0.38, 0.65)
        points[8] = NormalizedPoint(0.40, 0.65)
    else:
        points[4] = NormalizedPoint(0.30, 0.45)
        points[8] = NormalizedPoint(0.33, 0.45)
    return points


class ThumbEarlyReleaseTests(unittest.TestCase):
    def test_moderately_open_thumb_is_one_without_full_spread(self):
        result = classify_fingers(moderately_open_thumb())
        self.assertEqual(result.states, (True, False, False, False, False))
        self.assertEqual(result.label, "THUMB_ONLY")

    def test_moderately_open_thumb_with_all_fingers_is_five(self):
        result = classify_fingers(moderately_open_thumb(others=True))
        self.assertEqual(result.states, (True, True, True, True, True))
        self.assertEqual(result.count, 5)

    def test_approaching_fingertip_with_reach_is_not_folded(self):
        result = classify_fingers(approaching_fingertip())
        self.assertIs(result.states[0], True)

    def test_nearly_touching_with_ambiguous_bend_is_not_false_zero(self):
        result = classify_fingers(approaching_fingertip(curled=True))
        self.assertIsNone(result.states[0])
        self.assertIsNone(result.count)

    def test_fist_near_curled_index_is_still_zero(self):
        result = classify_fingers(hand())
        self.assertEqual(result.states, (False,) * 5)

    def test_thumb_tucked_deep_into_palm_is_still_zero(self):
        result = classify_fingers(thumb_tucked_into_palm())
        self.assertEqual(result.states, (False,) * 5)

    def test_thumb_tucked_with_four_fingers_open_is_still_zero(self):
        result = classify_fingers(thumb_tucked_into_palm(
            other_fingers_up=True))
        self.assertEqual(result.states, (False, True, True, True, True))

    def test_moderate_open_rotated_is_one(self):
        for angle in (-55, 55, 90):
            with self.subTest(angle=angle):
                self.assertIs(
                    classify_fingers(rotated(moderately_open_thumb(),
                                             angle)).states[0], True)

    def test_moderate_open_mirrored_is_one(self):
        points = moderately_open_thumb()
        mirrored = [NormalizedPoint(1-p.x, p.y) for p in points]
        self.assertIs(classify_fingers(mirrored).states[0], True)


class FakeFrame:
    shape = (480, 640, 3)


class SkeletonDrawingTests(unittest.TestCase):
    def setUp(self):
        self.skeleton = FingerSkeletonPreview()
        self.cv = PreviewCV()
        self.frame = FakeFrame()

    def test_valid_landmarks_convert_to_frame_pixels(self):
        pixels = hand_pixels(hand(index=True), 640, 480)
        self.assertEqual(len(pixels), 21)
        self.assertTrue(all(0 <= x < 640 and 0 <= y < 480
                            for x, y in pixels))

    def test_bad_landmark_shape_fails_closed_before_drawing(self):
        self.assertIsNone(hand_pixels(hand()[:-1], 640, 480))
        self.assertIsNone(hand_pixels(hand(), 0, 480))
        self.assertIsNone(hand_pixels(hand(), 640, 1))

    def test_full_skeleton_does_draw_21_bones_and_tip_markers(self):
        points = hand(index=True)
        self.assertTrue(self.skeleton.draw(
            self.cv, self.frame, [points], classify_fingers(points)))
        self.assertEqual(len(HAND_CONNECTIONS), 21)
        self.assertEqual(len(FINGERTIPS), 5)
        self.assertGreaterEqual(len(self.cv.lines), 23)  # 21 bones+crosshair
        self.assertGreaterEqual(len(self.cv.circles), 26)  # 21 joints+5 tips

    def test_index_tip_trail_shows_camera_movement(self):
        for x in (.45, .48, .53, .57):
            points = hand(index=True)
            points[8] = NormalizedPoint(x, .17)
            self.skeleton.draw(
                self.cv, self.frame, [points], classify_fingers(points))
        self.assertEqual(len(self.skeleton._index_trail), 4)
        self.assertTrue(any(
            start != end for start, end, _, _ in self.cv.lines))

    def test_trail_has_short_bounded_memory_and_resets_on_no_hand(self):
        for i in range(35):
            points = hand(index=True)
            points[8] = NormalizedPoint(.42 + .003 * i, .18)
            self.skeleton.draw(
                self.cv, self.frame, [points], classify_fingers(points))
        self.assertEqual(len(self.skeleton._index_trail), 12)
        self.assertFalse(self.skeleton.draw(
            self.cv, self.frame, [], UNKNOWN))
        self.assertEqual(len(self.skeleton._index_trail), 0)

    def test_multihand_does_not_draw_ambiguous_skeleton(self):
        h = hand(index=True)
        self.assertFalse(self.skeleton.draw(
            self.cv, self.frame, [h, h], UNKNOWN))
        self.assertEqual(self.cv.lines, [])
        self.assertEqual(self.cv.circles, [])


class SkeletonCameraIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.model = Path(tmp.name) / "hand_landmarker.task"
        self.model.write_bytes(b"x" * 100001)

    def session(self, overlay):
        cv = PreviewCV()
        cv.escape_at = 5
        p = hand(index=True)
        mp = FakeMP([
            [[SimpleNamespace(x=v.x, y=v.y) for v in p]]
            for _ in range(8)])
        result = preview_local_camera(
            control=self.owner, lease=self.lease, approved=True,
            model_path=self.model, cv2_module=cv, mp_module=mp,
            clock=Monotonic(), finger_preview_enabled=overlay)
        return result, cv

    def test_camera_finger_preview_has_bones_and_ends_cleanly(self):
        result, cv = self.session(True)
        self.assertEqual(result.reason, "user_stop")
        self.assertTrue(cv.capture.released)
        self.assertGreater(len(cv.lines), 0)
        self.assertGreater(len(cv.circles), 0)

    def test_legacy_camera_preview_still_has_no_bones(self):
        result, cv = self.session(False)
        self.assertEqual(result.reason, "user_stop")
        self.assertEqual(cv.lines, [])

    def test_g11_finger_overlay_draws_without_affecting_cursor(self):
        # Reuse the existing synthetic movement test harness. No Win32 calls.
        normal, cursor1, cv1 = _g12_fixture.G12MovementOverlayTests.session(
            self, overlay=False)
        visible, cursor2, cv2 = _g12_fixture.G12MovementOverlayTests.session(
            self, overlay=True)
        self.assertEqual(normal.reason, visible.reason)
        self.assertEqual(cursor1.moves, cursor2.moves)
        self.assertEqual(cv1.lines, [])
        self.assertGreater(len(cv2.lines), 0)


if __name__ == "__main__":
    unittest.main()
