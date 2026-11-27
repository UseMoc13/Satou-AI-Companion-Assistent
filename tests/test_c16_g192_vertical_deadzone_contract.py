"""C16-G19.1.2: vertical and horizontal palm sizing, SYNTHETIC OFFLINE ONLY.

No camera, audio, native desktop input, cloud, or private data.
Existing 10-argument consented G15 launch remains valid with height=100.
"""
from __future__ import annotations

import math
import unittest

from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_palm_deadzone_g141 import (
    PALM_DEPTH_MIN, PALM_DEPTH_MAX, palm_depth_limits,
    palm_geometry, thumb_inside_palm, palm_preview_polygon,
    draw_palm_deadzone,
)
from satou.control.gesture_tuning_g15 import GestureTuning, parse_capri_args
from test_c16_g15_capri_gesture_settings import params
from test_c16_g12_cvzone_finger_preview import PreviewCV, hand, rotated


def edge_length(vertices, a, b):
    return math.dist(vertices[a], vertices[b])


class G192VerticalDeadzoneContractTests(unittest.TestCase):
    def test_default_preserves_original_palm_depth(self):
        tuning = GestureTuning()
        self.assertEqual(tuning.thumb_deadzone_percent, 100)
        self.assertEqual(tuning.thumb_deadzone_height_percent, 100)
        lo, hi = palm_depth_limits()
        self.assertAlmostEqual(lo, PALM_DEPTH_MIN)
        self.assertAlmostEqual(hi, PALM_DEPTH_MAX)

    def test_legacy_ten_argument_cli_migrates_to_height_100(self):
        tuning = parse_capri_args(params(thumb="135"))
        self.assertIsNotNone(tuning)
        self.assertEqual(tuning.thumb_deadzone_percent, 135)
        self.assertEqual(tuning.thumb_deadzone_height_percent, 100)

    def test_new_eleven_argument_cli_accepts_independent_values(self):
        for height in (60, 100, 140):
            with self.subTest(height=height):
                tuning = parse_capri_args(params(thumb="80") + [str(height)])
                self.assertIsNotNone(tuning)
                self.assertEqual(tuning.thumb_deadzone_percent, 80)
                self.assertEqual(tuning.thumb_deadzone_height_percent, height)

    def test_new_cli_rejects_bad_height_and_extra_flags(self):
        for raw in ("59", "141", "-1", "100.0", "x", "100;inject"):
            with self.subTest(raw=raw):
                self.assertIsNone(parse_capri_args(params() + [raw]))
        self.assertIsNone(parse_capri_args(params() + ["100", "anything"]))

    def test_typed_height_validation_rejects_bool_float_and_outside_range(self):
        for height in (True, 70.5, 59, 141, "100"):
            with self.subTest(height=height), self.assertRaises(ValueError):
                GestureTuning(thumb_deadzone_height_percent=height)

    def test_depth_range_scales_symmetrically_around_original_center(self):
        a = palm_depth_limits(60)
        b = palm_depth_limits(100)
        c = palm_depth_limits(140)
        self.assertLess(a[1] - a[0], b[1] - b[0])
        self.assertLess(b[1] - b[0], c[1] - c[0])
        center = (PALM_DEPTH_MIN + PALM_DEPTH_MAX) / 2
        for pair in (a, b, c):
            self.assertAlmostEqual(sum(pair) / 2, center)
        self.assertAlmostEqual(
            (c[1] - c[0]) / (a[1] - a[0]), 140 / 60)

    def test_vertical_height_changes_polygon_depth_not_width(self):
        narrow = palm_preview_polygon(hand(), 2400, 2400, 100, 60)
        wide = palm_preview_polygon(hand(), 2400, 2400, 100, 140)
        self.assertGreater(edge_length(wide, 0, 3),
                           edge_length(narrow, 0, 3))
        self.assertAlmostEqual(edge_length(wide, 0, 1),
                               edge_length(narrow, 0, 1), delta=2.5)

    def test_horizontal_width_does_not_modify_vertical_height(self):
        narrow = palm_preview_polygon(hand(), 2400, 2400, 60, 110)
        wide = palm_preview_polygon(hand(), 2400, 2400, 140, 110)
        self.assertGreater(edge_length(wide, 0, 1),
                           edge_length(narrow, 0, 1))
        self.assertAlmostEqual(edge_length(wide, 0, 3),
                               edge_length(narrow, 0, 3), delta=2.5)

    def test_height_changes_folded_thumb_classification(self):
        points = hand()
        wrist, (ux, uy), span = palm_geometry(points)
        # depth=.95: outside short 60% height, inside long 140% height
        points[4] = NormalizedPoint(
            wrist.x + span * (.95 * ux),
            wrist.y + span * (.95 * uy))
        self.assertFalse(thumb_inside_palm(points, 100, 60))
        self.assertTrue(thumb_inside_palm(points, 100, 140))

    def test_rotated_hand_and_draw_stay_local_four_segments(self):
        class Frame:
            shape = (720, 1280, 3)
        for angle in (0, 35, -40, 90):
            with self.subTest(angle=angle):
                points = rotated(hand(), angle)
                polygon = palm_preview_polygon(points, 1280, 720, 120, 130)
                self.assertEqual(len(polygon), 4)
                self.assertTrue(all(0 <= x < 1280 and 0 <= y < 720
                                    for x, y in polygon))
                cv = PreviewCV()
                self.assertTrue(draw_palm_deadzone(
                    cv, Frame(), points, 120, 130))
                self.assertEqual(len(cv.lines), 4)
                self.assertEqual(cv.circles, [])

    def test_legacy_overlay_and_width_only_api_unchanged(self):
        points = hand()
        self.assertEqual(palm_preview_polygon(points, 800, 600, 100),
                         palm_preview_polygon(points, 800, 600, 100, 100))
        self.assertEqual(thumb_inside_palm(points, 100),
                         thumb_inside_palm(points, 100, 100))
        for bad in (59, 141, True, 75.1):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                palm_preview_polygon(points, 800, 600, 100, bad)


if __name__ == "__main__":
    unittest.main()
