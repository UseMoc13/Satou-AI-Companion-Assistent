"""C16-G19.5.1: deterministic offline cursor stability regression.

Pure ThreeGestureGate + fake cursor only. Never opens camera or sends OS input.
"""
from __future__ import annotations

import unittest

from satou.control.gesture_three_modes_g14 import ThreeGestureGate
from satou.control.gesture_tuning_g15 import GestureTuning
from test_c16_g14_three_gesture_desktop import TestCursor


class MicroJitterStabilityTests(unittest.TestCase):
    def make(self, tuning=None):
        cursor = TestCursor()
        gate = ThreeGestureGate(cursor.bounds(), cursor, speed="balanced",
                                tuning=tuning)
        return cursor, gate

    def test_initial_offset_alternating_palm_wobble_does_not_move(self):
        # Historical G14.2 failure: first cursor-only frame starts at -.001.
        # Every subsequent frame can alternate over a 0.002 span at 100ms.
        cursor, gate = self.make()
        self.assertIsNone(gate._move((.499, .5), 0, palm_mode=True))
        for i in range(1, 61):
            x = .501 if i % 2 else .499
            self.assertIsNone(gate._move((x, .5), 100*i,
                                         palm_mode=True))
        self.assertEqual(cursor.moves, [])
        self.assertEqual(gate.expected, (500, 400))

    def test_extended_low_frame_rate_wobble_no_progressive_drift(self):
        # 3 synthetic minutes: bounded O(1) filter state must not amplify
        # stationary jitter after many minutes. No camera or real delays.
        cursor, gate = self.make()
        gate._move((.499, .5), 0, palm_mode=True)
        for i in range(1, 1801):
            x = .501 if i % 2 else .499
            self.assertIsNone(gate._move((x, .5), i*100,
                                         palm_mode=True))
        self.assertEqual(gate.moves, 0)
        self.assertEqual(cursor.xy, (500, 400))
        self.assertEqual(gate.last_motion_sample_ts, 180000)

    def test_genuine_subpixel_motion_still_accumulates(self):
        cursor, gate = self.make()
        gate._move((.5, .5), 0, palm_mode=True)
        for i in range(1, 21):
            self.assertIsNone(gate._move((.5 + i*.00085, .5),
                                         50*i, palm_mode=True))
        self.assertGreater(gate.moves, 0)
        self.assertGreater(cursor.xy[0], 500)
        self.assertEqual(cursor.xy[1], 400)

    def test_large_motion_still_compensates_for_sparse_frames(self):
        slow_cursor, slow = self.make(GestureTuning())
        fast_cursor, fast = self.make(GestureTuning())
        slow._move((.5, .5), 0, palm_mode=True)
        fast._move((.5, .5), 0, palm_mode=True)
        self.assertIsNone(slow._move((.52, .5), 33, palm_mode=True))
        self.assertIsNone(fast._move((.52, .5), 100, palm_mode=True))
        self.assertGreater(fast_cursor.xy[0], slow_cursor.xy[0])
        self.assertFalse(slow.finished)
        self.assertFalse(fast.finished)


if __name__ == "__main__":
    unittest.main()
