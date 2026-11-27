"""C16-G19.1 thumb-deadzone custom range + geometry: OFFLINE ONLY.

No camera import, Windows input, cloud, subprocess or private landmarks.
The static WinForms hand diagram uses identical palm span/depth/width ratios.
"""
from __future__ import annotations

import math
import unittest

from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_palm_deadzone_g141 import (
    PALM_DEPTH_MIN, PALM_DEPTH_MAX, PALM_HALF_WIDTH,
    palm_geometry, thumb_inside_palm, palm_preview_polygon,
    draw_palm_deadzone,
)
from satou.control.gesture_tuning_g15 import GestureTuning, parse_capri_args
from test_c16_g15_capri_gesture_settings import params
from test_c16_g12_cvzone_finger_preview import PreviewCV, hand, rotated


def extent(poly):
    return math.dist(poly[0], poly[1])


class G191DeadzoneVisualContractTests(unittest.TestCase):
    def test_migrated_default_remains_100(self):
        self.assertEqual(GestureTuning().thumb_deadzone_percent, 100)

    def test_boundaries_10_and_200_are_valid_cli(self):
        for size in (10, 100, 200):
            with self.subTest(size=size):
                setting = parse_capri_args(params(thumb=str(size)))
                self.assertIsNotNone(setting)
                self.assertEqual(setting.thumb_deadzone_percent, size)

    def test_outside_range_is_rejected_before_camera(self):
        for size in ("9", "201", "0", "-1", "0;inject"):
            with self.subTest(size=size):
                self.assertIsNone(parse_capri_args(params(thumb=size)))

    def test_runtime_validator_refuses_bool_float_and_negative(self):
        for value in (True, 79.5, -1, 999):
            with self.subTest(value=value), self.assertRaises(ValueError):
                GestureTuning(thumb_deadzone_percent=value)

    def test_camera_overlay_polygon_grows_proportionally(self):
        widths = [
            extent(palm_preview_polygon(hand(), 2000, 1800, value))
            for value in (10, 100, 200)
        ]
        self.assertLess(widths[0], widths[1])
        self.assertLess(widths[1], widths[2])
        # 10% width rounds to relatively few camera pixels, so allow
        # the expected integer-pixel quantization at this extreme.
        self.assertAlmostEqual(widths[2] / widths[0], 200/10, delta=.25)

    def test_depth_stays_fixed_while_width_changes(self):
        a = palm_preview_polygon(hand(), 2400, 2000, 10)
        b = palm_preview_polygon(hand(), 2400, 2000, 200)
        self.assertAlmostEqual(math.dist(a[0], a[3]),
                               math.dist(b[0], b[3]), delta=2.5)
        self.assertAlmostEqual(PALM_DEPTH_MIN, .18)
        self.assertAlmostEqual(PALM_DEPTH_MAX, .87)
        self.assertAlmostEqual(PALM_HALF_WIDTH, .59)

    def test_rotated_hand_polygon_remains_four_points(self):
        for angle in (0, 35, -45, 90):
            with self.subTest(angle=angle):
                p = palm_preview_polygon(rotated(hand(), angle),
                                         800, 800, 200)
                self.assertEqual(len(p), 4)
                self.assertTrue(all(0 <= x < 800 and 0 <= y < 800
                                    for x, y in p))

    def test_deadzone_size_changes_folded_thumb_classification(self):
        points = hand()
        wrist, (ux, uy), span = palm_geometry(points)
        # synthetic tip at side=0.7 palm spans: outside narrow (0.059),
        # inside wide (1.18). Still uses no camera or input.
        point = NormalizedPoint(
            wrist.x + span * (.5 * ux - .70 * uy),
            wrist.y + span * (.5 * uy + .70 * ux))
        self.assertTrue(0 <= point.x <= 1 and 0 <= point.y <= 1)
        points[4] = point
        self.assertFalse(thumb_inside_palm(points, 10))
        self.assertTrue(thumb_inside_palm(points, 200))

    def test_invalid_preview_values_fail_closed(self):
        for size in (9, 201, True, 80.5):
            with self.subTest(size=size), self.assertRaises(ValueError):
                palm_preview_polygon(hand(), 640, 480, size)

    def test_palm_preview_draws_only_four_local_lines(self):
        class Frame:
            shape = (720, 1280, 3)
        for size in (10, 100, 200):
            with self.subTest(size=size):
                cv = PreviewCV()
                self.assertTrue(draw_palm_deadzone(
                    cv, Frame(), hand(), size))
                self.assertEqual(len(cv.lines), 4)
                self.assertEqual(cv.circles, [])


if __name__ == "__main__":
    unittest.main()
