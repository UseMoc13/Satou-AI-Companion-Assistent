"""G12.2 regression: folded-to-palm thumb must not count as raised.

Uses synthetic MediaPipe Tasks landmarks only. No camera, Win32 cursor,
click/scroll, private data, file captures or network/cloud.
"""
from __future__ import annotations

import unittest

from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_finger_states_g12 import (
    UNKNOWN, classify_fingers,
)
from test_c16_g12_cvzone_finger_preview import hand, rotated
from test_c16_g121_thumb_geometry import diagonal_thumb


def thumb_tucked_into_palm(*, other_fingers_up: bool = False,
                           tip: tuple[float, float] = (0.35, 0.75)):
    """Palmward/downward thumb with a long distal segment.

    Previous G12.1 first-match reach rule would count this as 1 even
    though the thumb tip has moved onto the heel of the palm.
    """
    points = hand(index=other_fingers_up, middle=other_fingers_up,
                  ring=other_fingers_up, pinky=other_fingers_up)
    points[4] = NormalizedPoint(*tip)
    return points


class G122PalmFoldedThumbTests(unittest.TestCase):
    def test_tucked_thumb_counts_zero_with_fist(self):
        result = classify_fingers(thumb_tucked_into_palm())
        self.assertEqual(result.states, (False, False, False, False, False))
        self.assertEqual(result.label, "FIST")
        self.assertEqual(result.count, 0)
        self.assertEqual(result.preview_text(), "T I M R P: 0 0 0 0 0")

    def test_tucked_thumb_counts_four_with_other_fingers_up(self):
        result = classify_fingers(thumb_tucked_into_palm(
            other_fingers_up=True))
        self.assertEqual(result.states, (False, True, True, True, True))
        self.assertEqual(result.count, 4)
        self.assertEqual(result.preview_text(), "T I M R P: 0 1 1 1 1")

    def test_folded_thumb_across_center_of_palm_is_zero(self):
        result = classify_fingers(thumb_tucked_into_palm(
            tip=(0.43, 0.68)))
        self.assertEqual(result.states[0], False)
        self.assertEqual(result.count, 0)

    def test_palmfold_still_zero_after_rotation(self):
        for angle in (-65, -25, 35, 90):
            with self.subTest(angle=angle):
                pose = rotated(thumb_tucked_into_palm(
                    other_fingers_up=True), angle)
                result = classify_fingers(pose)
                self.assertEqual(result.states, (
                    False, True, True, True, True))

    def test_palmfold_still_zero_on_mirrored_camera(self):
        pose = thumb_tucked_into_palm(other_fingers_up=True)
        mirrored = [NormalizedPoint(1 - p.x, p.y) for p in pose]
        self.assertEqual(classify_fingers(mirrored).states,
                         (False, True, True, True, True))

    def test_open_outside_palm_is_not_falsely_tucked(self):
        # A real thumb may point down while still spread outside the
        # hand silhouette; a direction-down check alone would be wrong.
        pose = hand(thumb=True, index=True, middle=True,
                    ring=True, pinky=True)
        pose[4] = NormalizedPoint(.13, .68)
        result = classify_fingers(pose)
        self.assertEqual(result.states[0], True)

    def test_existing_diagonal_extended_thumb_not_regressed(self):
        result = classify_fingers(diagonal_thumb(
            raised=True, others=True))
        self.assertEqual(result.label, "OPEN_PALM")

    def test_existing_diagonal_folded_thumb_not_regressed(self):
        result = classify_fingers(diagonal_thumb(
            raised=False, others=True))
        self.assertEqual(result.states, (
            False, True, True, True, True))

    def test_unobservable_overlapping_thumb_still_unknown(self):
        pose = hand(index=True)
        pose[4] = pose[3]
        result = classify_fingers(pose)
        self.assertIsNone(result.states[0])
        self.assertIsNone(result.count)

    def test_invalid_landmark_shape_remains_unknown(self):
        pose = thumb_tucked_into_palm()[:-1]
        self.assertEqual(classify_fingers(pose), UNKNOWN)


if __name__ == "__main__":
    unittest.main()
