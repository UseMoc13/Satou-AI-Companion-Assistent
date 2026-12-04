"""G6.3B.3 motion-quality characterization: pure mocks, no webcam/OS input.

These tests do NOT certify physical smoothness or authorize larger motion.
"""
import unittest

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_pointer_mapping_g6_2 import PixelPreview, ScreenRect
from satou.control.gesture_finger_move_gate_g6_3b import FingerMoveGate


class DummyCursor:
    def __init__(self):
        self.xy = (500, 400)
        self.moves = []
        self.f12 = False
        self.button = False

    def position(self):
        return self.xy

    def move(self, x, y):
        self.xy = (x, y)
        self.moves.append(self.xy)
        return True

    def f12_pressed(self):
        return self.f12

    def buttons_pressed(self):
        return self.button


def mapped(x, y=500):
    return PixelPreview("pointer_preview", "mapped", x, y)


class MotionQualityMockTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = DummyCursor()
        self.gate = FingerMoveGate(ScreenRect(0, 0, 1920, 1080), self.cursor.xy)

    def feed(self, event, timestamp):
        return self.gate.evaluate(event, timestamp, cursor=self.cursor,
                                  owner=self.owner, lease=self.lease)

    def test_sub_deadzone_jitter_does_not_move(self):
        self.feed(mapped(1000), 100)
        for i, x in enumerate((1001, 999, 1000, 1002, 1001), start=2):
            self.assertEqual(self.feed(mapped(x), i * 100).reason, "deadzone")
        self.assertEqual(self.cursor.moves, [])

    def test_large_noise_spike_is_step_bounded(self):
        self.feed(mapped(1000), 100)
        self.feed(mapped(1800, 1000), 200)
        self.assertEqual(len(self.cursor.moves), 1)
        self.assertLessEqual(abs(self.cursor.xy[0] - 500), 12)
        self.assertLessEqual(abs(self.cursor.xy[1] - 400), 12)

    def test_alternating_open_hand_is_bounded_not_smoothed(self):
        self.feed(mapped(1000), 100)
        for i, x in enumerate((1100, 900, 1100, 900, 1100, 900), start=2):
            self.feed(mapped(x), i * 100)
        moves = self.cursor.moves
        self.assertGreater(len(moves), 1)
        self.assertTrue(all(abs(b[0] - a[0]) <= 12 and abs(b[1] - a[1]) <= 12
                            for a, b in zip([(500, 400)] + moves[:-1], moves)))
        # Characterization only: capped steps do not imply jitter smoothing.
        self.assertTrue(all(abs(x - 500) <= 120 for x, y in moves))

    def test_unreliable_hand_discards_anchor_and_prevents_jump(self):
        self.feed(mapped(1000), 100)
        self.feed(PixelPreview("paused", "hand_unreliable"), 200)
        self.assertEqual(self.feed(mapped(1500), 300).reason, "first_open_frame")
        self.assertEqual(self.cursor.moves, [])
        self.feed(mapped(1510), 400)
        self.assertEqual(len(self.cursor.moves), 1)
        self.assertLessEqual(abs(self.cursor.xy[0] - 500), 12)

    def test_f12_after_jitter_stops_without_motion(self):
        self.feed(mapped(1000), 100)
        self.feed(mapped(1001), 200)
        self.cursor.f12 = True
        self.assertEqual(self.feed(mapped(1500), 300).reason, "emergency_f12")
        self.assertEqual(self.feed(mapped(1700), 400).status, "stopped")
        self.assertEqual(self.cursor.moves, [])

    def test_manual_cursor_takeover_after_first_move_stops(self):
        self.feed(mapped(1000), 100)
        self.feed(mapped(1100), 200)
        self.assertEqual(len(self.cursor.moves), 1)
        self.cursor.xy = (700, 600)
        self.assertEqual(self.feed(mapped(1200), 300).reason,
                         "manual_pointer_takeover")
        self.assertEqual(len(self.cursor.moves), 1)


if __name__ == "__main__":
    unittest.main()
