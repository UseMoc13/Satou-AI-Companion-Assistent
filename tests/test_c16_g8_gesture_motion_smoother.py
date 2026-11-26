"""G8 pure adaptive smoother QA (no webcam, Win32 or OS input)."""
import unittest

from satou.control.gesture_motion_smoother_g8 import (
    AdaptiveCursorSmoother, SmoothingConfig,
)
from satou.control.gesture_pointer_mapping_g6_2 import PixelPreview, ScreenRect
from satou.control.exclusive_modes_c16 import ExclusiveControl, ControlMode
from satou.control.gesture_finger_move_gate_g6_3b import FingerMoveGate


class Cursor:
    def __init__(self):
        self.xy = (500, 400)
        self.moves = []
        self.f12 = False

    def position(self):
        return self.xy

    def move(self, x, y):
        self.xy = (x, y)
        self.moves.append((x, y))
        return True

    def f12_pressed(self):
        return self.f12

    def buttons_pressed(self):
        return False


class SmootherTests(unittest.TestCase):
    def setUp(self):
        self.screen = ScreenRect(0, 0, 1920, 1080)
        self.smoother = AdaptiveCursorSmoother(self.screen)

    def mapped(self, x, y=500):
        return PixelPreview("pointer_preview", "mapped", x, y)

    def test_first_frame_exact_reanchor(self):
        self.assertEqual(self.smoother.apply(self.mapped(900), 100),
                         self.mapped(900))

    def test_constant_input_remains_constant(self):
        points = [self.smoother.apply(self.mapped(900), t)
                  for t in (0, 33, 66, 99, 132)]
        self.assertTrue(all(p.x == 900 for p in points))

    def test_jitter_is_attenuated(self):
        out = [self.smoother.apply(self.mapped(x), t).x
               for t, x in ((0, 900), (33, 904),
                            (66, 896), (99, 904), (132, 896))]
        self.assertLess(max(out) - min(out), 8)

    def test_fast_motion_is_not_frozen(self):
        self.smoother.apply(self.mapped(600), 0)
        out = self.smoother.apply(self.mapped(1100), 33)
        self.assertGreater(out.x, 600)
        self.assertLessEqual(out.x, 1100)

    def test_filter_never_overshoots_constant_direction(self):
        inputs = (500, 550, 600, 650, 700)
        output = [self.smoother.apply(self.mapped(x), i * 30).x
                  for i, x in enumerate(inputs)]
        self.assertEqual(output, sorted(output))
        for x, actual in zip(inputs, output):
            self.assertLessEqual(actual, x)
            self.assertGreaterEqual(actual, inputs[0])

    def test_nonopen_hand_resets_history(self):
        self.smoother.apply(self.mapped(900), 0)
        self.smoother.apply(self.mapped(1100), 33)
        pause = PixelPreview("paused", "gesture_not_open")
        self.assertEqual(self.smoother.apply(pause, 66), pause)
        self.assertEqual(self.smoother.apply(self.mapped(700), 99).x, 700)

    def test_missing_hand_resets_history(self):
        self.smoother.apply(self.mapped(900), 0)
        self.smoother.apply(PixelPreview("paused", "tracking_lost"), 33)
        self.assertEqual(self.smoother.apply(self.mapped(1000), 66).x, 1000)

    def test_long_frame_gap_reanchors(self):
        self.smoother.apply(self.mapped(900), 0)
        self.assertEqual(self.smoother.apply(self.mapped(1200), 800).x, 1200)

    def test_duplicate_timestamp_denied(self):
        self.smoother.apply(self.mapped(900), 200)
        self.assertEqual(self.smoother.apply(self.mapped(950), 200).kind,
                         "blocked")

    def test_boolean_timestamp_denied(self):
        self.assertEqual(self.smoother.apply(self.mapped(900), True).kind,
                         "blocked")

    def test_invalid_preview_denied(self):
        self.assertEqual(self.smoother.apply(None, 0).kind, "blocked")

    def test_outside_screen_denied(self):
        self.assertEqual(self.smoother.apply(self.mapped(-1), 0).kind,
                         "blocked")

    def test_boolean_coordinate_denied(self):
        self.assertEqual(self.smoother.apply(self.mapped(True), 0).kind,
                         "blocked")

    def test_invalid_config_denied(self):
        for kwargs in ({"speed_gain": float("nan")},
                       {"min_cutoff_hz": -1},
                       {"derivative_cutoff_hz": float("inf")},
                       {"speed_gain": True}):
            with self.assertRaises(ValueError):
                SmoothingConfig(**kwargs)

    def test_negative_monitor_origin_clamped(self):
        filt = AdaptiveCursorSmoother(ScreenRect(-1920, -200, 1920, 1200))
        first = filt.apply(PixelPreview("pointer_preview", "mapped",
                                       -1919, -199), 0)
        second = filt.apply(PixelPreview("pointer_preview", "mapped",
                                        -1600, 800), 20)
        for p in (first, second):
            self.assertTrue(-1920 <= p.x < 0)
            self.assertTrue(-200 <= p.y < 1000)

    def test_smoother_cannot_bypass_motion_gate_caps(self):
        owner = ExclusiveControl()
        owner.request(ControlMode.GESTURE)
        lease = owner.acknowledge_started(ControlMode.GESTURE)
        cursor = Cursor()
        gate = FingerMoveGate(self.screen, cursor.xy)
        self.assertEqual(gate.evaluate(
            self.smoother.apply(self.mapped(600), 0), 1,
            cursor=cursor, owner=owner, lease=lease).status, "armed")
        outcome = gate.evaluate(
            self.smoother.apply(self.mapped(1800), 33), 34,
            cursor=cursor, owner=owner, lease=lease)
        self.assertEqual(outcome.status, "moved")
        self.assertLessEqual(abs(cursor.xy[0] - 500), 12)
        cursor.f12 = True
        stopped = gate.evaluate(
            self.smoother.apply(self.mapped(1850), 66), 67,
            cursor=cursor, owner=owner, lease=lease)
        self.assertEqual(stopped.reason, "emergency_f12")
        self.assertEqual(len(cursor.moves), 1)

    def test_filter_has_no_native_output_method(self):
        self.assertFalse(hasattr(self.smoother, "move"))
        self.assertFalse(hasattr(self.smoother, "click"))
        self.assertFalse(hasattr(self.smoother, "send_input"))


if __name__ == "__main__":
    unittest.main()
