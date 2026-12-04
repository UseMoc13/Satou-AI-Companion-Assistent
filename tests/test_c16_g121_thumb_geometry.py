"""G12.1: owner-reported '?0000'/'?1111' thumb uncertainty regression.

Synthetic normalized landmarks only. No camera, OS cursor, mouse buttons,
files containing private data, network, cloud or external ML dependencies.
"""
from __future__ import annotations

import unittest

from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_finger_states_g12 import classify_fingers
from test_c16_g12_cvzone_finger_preview import hand, rotated


def diagonal_thumb(*, raised: bool, others: bool = False):
    """Near-neutral CVZone sideways projection, clear index-MCP reach."""
    points = hand(thumb=False, index=others, middle=others,
                  ring=others, pinky=others)
    # Historical G12 lateral test alone would return '?' at these tips.
    points[4] = (NormalizedPoint(0.195, 0.505) if raised
                 else NormalizedPoint(0.32, 0.61))
    return points


class G121ThumbGeometryTests(unittest.TestCase):
    def test_raised_diagonal_thumb_replaces_question_zeroes(self):
        out = classify_fingers(diagonal_thumb(raised=True))
        self.assertEqual(out.states, (True, False, False, False, False))
        self.assertEqual(out.label, "THUMB_ONLY")
        self.assertEqual(out.preview_text(), "T I M R P: 1 0 0 0 0")
        self.assertEqual(out.count, 1)

    def test_raised_diagonal_thumb_replaces_question_ones(self):
        out = classify_fingers(diagonal_thumb(raised=True, others=True))
        self.assertEqual(out.states, (True, True, True, True, True))
        self.assertEqual(out.label, "OPEN_PALM")
        self.assertEqual(out.count, 5)

    def test_folded_thumb_replaces_question_zeroes(self):
        out = classify_fingers(diagonal_thumb(raised=False))
        self.assertEqual(out.states, (False, False, False, False, False))
        self.assertEqual(out.label, "FIST")
        self.assertEqual(out.count, 0)

    def test_folded_thumb_replaces_question_ones(self):
        out = classify_fingers(diagonal_thumb(raised=False, others=True))
        self.assertEqual(out.states, (False, True, True, True, True))
        self.assertEqual(out.label, "OTHER")
        self.assertEqual(out.count, 4)

    def test_thumb_reach_fallback_survives_rotation(self):
        for angle in (35, -55, 90):
            with self.subTest(angle=angle):
                out = classify_fingers(rotated(
                    diagonal_thumb(raised=True, others=True), angle))
                self.assertEqual(out.label, "OPEN_PALM")

    def test_folded_thumb_fallback_survives_rotation(self):
        for angle in (-45, 65):
            with self.subTest(angle=angle):
                out = classify_fingers(rotated(
                    diagonal_thumb(raised=False), angle))
                self.assertEqual(out.label, "FIST")

    def test_reach_fallback_survives_mirror(self):
        hand_points = diagonal_thumb(raised=True)
        mirror = [NormalizedPoint(1 - p.x, p.y) for p in hand_points]
        out = classify_fingers(mirror)
        self.assertEqual(out.label, "THUMB_ONLY")

    def test_overlapping_tip_and_ip_still_uncertain(self):
        points = hand(index=True)
        points[4] = points[3]
        out = classify_fingers(points)
        self.assertIsNone(out.states[0])
        self.assertEqual(out.label, "UNSURE")
        self.assertIsNone(out.count)

    def test_degenerate_thumb_joint_does_not_force_state(self):
        points = hand(index=True)
        points[3] = points[2]
        out = classify_fingers(points)
        self.assertIsNone(out.states[0])
        self.assertIsNone(out.count)

    def test_tiny_side_axis_does_not_force_state(self):
        points = hand(index=True)
        points[2] = points[5]
        out = classify_fingers(points)
        self.assertIsNone(out.states[0])
        self.assertEqual(out.label, "UNSURE")


if __name__ == "__main__":
    unittest.main()
