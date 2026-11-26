"""G17.1 fail-closed cursor readback and accessible scrolling.

Fake landmarks and cursor only. Never opens camera, invokes native mouse,
starts a microphone, reads a screen or contacts a cloud provider.
"""
from __future__ import annotations

import unittest

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_states_g12 import classify_fingers
from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_three_modes_g14 import (
    ThreeGestureGate, SCROLL_DISPLACEMENT, SCROLL_AXIS_DOMINANCE,
    TAKEOVER_PX,
)
from test_c16_g14_three_gesture_desktop import TestCursor, pose


class OffsetReadbackCursor(TestCursor):
    """OS accepted the input but moved one extra pixel on the X axis."""
    def move(self, x, y):
        self.xy = (x + 1, y)
        self.moves.append((x, y))
        return True


class RefusingCursor(TestCursor):
    def __init__(self):
        super().__init__()
        self.attempts = 0

    def move(self, x, y):
        self.attempts += 1
        return False


class BadReadbackCursor(TestCursor):
    def move(self, x, y):
        self.xy = (x + TAKEOVER_PX + 3, y)
        self.moves.append((x, y))
        return True


class FailingWheelCursor(TestCursor):
    def scroll_wheel(self, direction):
        return False


class G171CursorScrollAuditTests(unittest.TestCase):
    def make(self, cursor=None):
        owner = ExclusiveControl()
        owner.request(ControlMode.GESTURE)
        lease = owner.acknowledge_started(ControlMode.GESTURE)
        cursor = cursor or TestCursor()
        gate = ThreeGestureGate(cursor.bounds(), cursor, speed="balanced")
        return owner, lease, cursor, gate

    def step(self, session, label, ts, x=0, y=0):
        owner, lease, _cursor, gate = session
        pts = pose(label)
        pts = [NormalizedPoint(p.x + x, p.y + y) for p in pts]
        return gate.tick(pts, classify_fingers(pts), ts,
                         control=owner, lease=lease)

    def scroll_ready(self, session):
        self.step(session, "NEUTRAL", 0)
        self.step(session, "NEUTRAL", 150)
        self.step(session, "DRAG", 300)
        self.step(session, "DRAG", 500)

    def test_small_os_readback_shift_is_reconciled(self):
        _, _, cursor, gate = self.make(OffsetReadbackCursor())
        self.assertIsNone(gate._move((.50, .50), 0, palm_mode=True))
        self.assertIsNone(gate._move((.506, .50), 50, palm_mode=True))
        self.assertEqual(gate.expected, cursor.position())
        self.assertEqual(gate.move_os_adjusted, 1)
        self.assertEqual(gate.move_denied, 0)
        self.assertFalse(gate.finished)

    def test_untrusted_large_readback_stops_without_retry(self):
        session = self.make(BadReadbackCursor())
        cursor, gate = session[2:]
        self.assertIsNone(gate._move((.50, .50), 0, palm_mode=True))
        self.assertEqual(gate._move((.506, .50), 50, palm_mode=True),
                         "cursor_postcheck_failed")
        self.assertEqual(gate.move_readback_mismatch, 1)
        self.assertEqual(len(cursor.moves), 1)
        self.assertEqual(gate.moves, 0)

    def test_setcursorpos_rejection_does_not_retry(self):
        session = self.make(RefusingCursor())
        cursor, gate = session[2:]
        gate._move((.50, .50), 0, palm_mode=True)
        self.assertEqual(gate._move((.506, .50), 50, palm_mode=True),
                         "cursor_move_failed")
        self.assertEqual(cursor.attempts, 1)
        self.assertEqual(gate.move_denied, 1)
        self.assertEqual(gate.moves, 0)

    def test_subthreshold_jitter_still_frozen(self):
        session = self.make()
        cursor, gate = session[2:]
        gate._move((.50, .50), 0, palm_mode=True)
        gate._move((.5005, .50), 50, palm_mode=True)
        gate._move((.4996, .50), 100, palm_mode=True)
        self.assertEqual(cursor.moves, [])
        self.assertEqual(gate.move_denied, 0)

    def test_physical_takeover_distance_still_stops(self):
        session = self.make()
        cursor, gate = session[2:]
        cursor.xy = (500 + TAKEOVER_PX + 10, 400)
        self.assertEqual(gate._input_safe(), "manual_pointer_takeover")
        self.assertEqual(gate.takeover_detected, 1)
        self.assertEqual(cursor.moves, [])

    def test_invalid_cursor_readback_is_not_a_human_takeover(self):
        session = self.make()
        cursor, gate = session[2:]
        cursor.xy = None
        self.assertEqual(gate._input_safe(), "cursor_position_unavailable")
        self.assertEqual(gate.takeover_detected, 0)

    def test_moderate_fist_movement_scrolls_without_cursor_move(self):
        session = self.make()
        cursor, gate = session[2:]
        self.assertLess(SCROLL_DISPLACEMENT, .018)
        self.scroll_ready(session)
        result = self.step(session, "DRAG", 600, y=-.016)
        self.assertEqual(result.reason, "scroll_up")
        self.assertEqual(cursor.scroll_directions, ["up"])
        self.assertEqual(cursor.moves, [])
        self.assertEqual(gate.scroll_attempted, 1)

    def test_near_diagonal_movement_has_dominant_axis(self):
        session = self.make()
        cursor, _gate = session[2:]
        self.assertLess(SCROLL_AXIS_DOMINANCE, 1.2)
        self.scroll_ready(session)
        result = self.step(session, "DRAG", 600, x=.05, y=.043)
        self.assertEqual(result.reason, "scroll_right")
        self.assertEqual(cursor.moves, [])

    def test_truly_diagonal_scroll_remains_ambiguous(self):
        session = self.make()
        cursor, gate = session[2:]
        self.scroll_ready(session)
        result = self.step(session, "DRAG", 600, x=.06, y=.06)
        self.assertEqual(result.reason, "scroll_idle")
        self.assertEqual(cursor.scroll_directions, [])
        self.assertEqual(gate.scroll_attempted, 0)

    def test_scroll_injection_failure_counts_once_and_fails_closed(self):
        session = self.make(FailingWheelCursor())
        cursor, gate = session[2:]
        self.scroll_ready(session)
        result = self.step(session, "DRAG", 600, y=-.05)
        self.assertEqual(result.reason, "scroll_injection_failed")
        self.assertTrue(gate.finished)
        self.assertEqual(gate.scroll_attempted, 1)
        self.assertEqual(gate.scroll_denied, 1)
        self.assertEqual(cursor.moves, [])

    def test_f12_overrides_cursor_motion(self):
        session = self.make()
        cursor, gate = session[2:]
        cursor.f12 = True
        result = self.step(session, "INDEX_ONLY", 0)
        self.assertEqual(result.reason, "emergency_f12")
        self.assertEqual(cursor.moves, [])
        self.assertEqual(gate.move_denied, 0)


if __name__ == "__main__":
    unittest.main()
