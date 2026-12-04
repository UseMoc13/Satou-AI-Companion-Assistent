"""G6.3B.4.1: reproduce early cursor drift without hardware or relaxing takeover safety."""
from __future__ import annotations

import unittest

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_move_gate_g6_3b import FingerMoveGate
from satou.control.gesture_pointer_mapping_g6_2 import PixelPreview, ScreenRect


class Cursor:
    def __init__(self):
        self.xy = (500, 400)
        self.moves = []
        self.f12 = False
        self.held = False

    def position(self):
        return self.xy

    def move(self, x, y):
        self.moves.append((x, y))
        self.xy = (x, y)
        return True

    def f12_pressed(self):
        return self.f12

    def buttons_pressed(self):
        return self.held


class StartupTakeoverAudit(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = Cursor()
        self.gate = FingerMoveGate(ScreenRect(0, 0, 1920, 1080),
                                   self.cursor.position())

    def feed(self, event, ms):
        return self.gate.evaluate(event, ms, cursor=self.cursor,
                                  owner=self.owner, lease=self.lease)

    def test_large_external_startup_drift_stops_without_movement(self):
        # Mimics reported first-frame stop; origin of drift is UNKNOWN.
        self.cursor.xy = (510, 400)
        result = self.feed(PixelPreview("paused", "tracking_lost"), 1)
        self.assertEqual(result.reason, "manual_pointer_takeover")
        self.assertEqual(result.status, "stopped")
        self.assertEqual(self.cursor.moves, [])

    def test_small_cursor_read_jitter_does_not_stop(self):
        self.cursor.xy = (503, 402)
        result = self.feed(PixelPreview("paused", "tracking_lost"), 1)
        self.assertEqual(result.reason, "waiting_for_hand")
        self.assertEqual(self.cursor.moves, [])

    def test_f12_preempts_startup_drift(self):
        self.cursor.xy = (600, 450)
        self.cursor.f12 = True
        result = self.feed(PixelPreview("paused", "tracking_lost"), 1)
        self.assertEqual(result.reason, "emergency_f12")
        self.assertEqual(self.cursor.moves, [])

    def test_stop_is_permanent_after_initial_drift(self):
        self.cursor.xy = (510, 400)
        self.feed(PixelPreview("paused", "tracking_lost"), 1)
        self.cursor.xy = (500, 400)
        result = self.feed(PixelPreview("pointer_preview", "mapped", 1100, 500), 100)
        self.assertEqual(result.status, "stopped")
        self.assertEqual(self.cursor.moves, [])

    def test_f12_during_valid_open_hand_movement_still_stops(self):
        first = self.feed(PixelPreview("pointer_preview", "mapped", 1000, 500), 100)
        self.assertEqual(first.reason, "first_open_frame")
        second = self.feed(PixelPreview("pointer_preview", "mapped", 1050, 500), 200)
        self.assertEqual(second.status, "moved")
        self.cursor.f12 = True
        result = self.feed(PixelPreview("pointer_preview", "mapped", 1100, 500), 300)
        self.assertEqual(result.reason, "emergency_f12")
        self.assertEqual(len(self.cursor.moves), 1)


if __name__ == "__main__":
    unittest.main()
