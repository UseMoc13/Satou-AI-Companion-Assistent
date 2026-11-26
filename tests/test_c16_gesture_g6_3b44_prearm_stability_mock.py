"""G6.3B.4.4 offline-only pre-arm stabilization safety tests.

No camera, Win32, OS movement, cloud or real keyboard/mouse input.
"""
import unittest

from satou.control.gesture_prearm_stability_g6_3b44 import (
    CursorPrearmStability, MAX_PREARM_MS,
)
from satou.control.gesture_pointer_mapping_g6_2 import ScreenRect, PixelPreview
from satou.control.exclusive_modes_c16 import ExclusiveControl, ControlMode
from satou.control.gesture_finger_move_gate_g6_3b import FingerMoveGate


class FakeCursor:
    def __init__(self, xy):
        self.xy = xy
        self.moves = []
        self.f12 = False
        self.buttons = False

    def position(self):
        return self.xy

    def move(self, x, y):
        self.xy = (x, y)
        self.moves.append(self.xy)
        return True

    def f12_pressed(self):
        return self.f12

    def buttons_pressed(self):
        return self.buttons


class PrearmTests(unittest.TestCase):
    def setUp(self):
        self.guard = CursorPrearmStability(ScreenRect(0, 0, 1920, 1080))

    def test_stable_three_samples_can_be_ready_after_200ms(self):
        self.assertEqual(self.guard.observe((500, 400), 0).reason,
                         "initial_sample")
        self.assertEqual(self.guard.observe((500, 400), 100).state, "waiting")
        result = self.guard.observe((500, 400), 200)
        self.assertEqual(result.state, "ready")
        self.assertEqual(result.origin, (500, 400))

    def test_large_camera_phase_drift_restarts_stability_window(self):
        self.guard.observe((500, 400), 0)
        drift = self.guard.observe((520, 400), 100)
        self.assertEqual(drift.state, "waiting")
        self.assertEqual(drift.reason, "prearm_drift")
        self.assertEqual(self.guard.observe((520, 400), 200).state, "waiting")
        result = self.guard.observe((520, 400), 300)
        self.assertEqual(result.state, "ready")
        self.assertEqual(result.origin, (520, 400))

    def test_interleaved_phase_jumps_keep_restarting(self):
        for n, (t, x) in enumerate(((0, 500), (100, 520), (200, 540),
                                     (300, 540), (400, 540))):
            result = self.guard.observe((x, 400), t)
            if n < 4:
                self.assertEqual(result.state, "waiting")
        self.assertEqual(result.state, "ready")

    def test_small_jitter_can_settle(self):
        self.guard.observe((500, 400), 0)
        self.guard.observe((503, 402), 100)
        result = self.guard.observe((501, 400), 220)
        self.assertEqual(result.state, "ready")


    def test_small_incremental_drift_cannot_fake_stability(self):
        self.guard.observe((500, 400), 0)
        self.assertEqual(self.guard.observe((504, 400), 100).state, "waiting")
        drift = self.guard.observe((508, 400), 200)
        self.assertEqual(drift.reason, "prearm_drift")
        self.assertEqual(drift.state, "waiting")
        self.assertEqual(self.guard.observe((508, 400), 300).state, "waiting")
        self.assertEqual(self.guard.observe((508, 400), 400).state, "ready")

    def test_continuous_drift_eventually_fails_closed(self):
        self.guard.observe((500, 400), 0)
        for t in range(100, MAX_PREARM_MS, 100):
            result = self.guard.observe((500 + 7 * (t // 100), 400), t)
            self.assertEqual(result.state, "waiting")
        result = self.guard.observe((620, 400), MAX_PREARM_MS)
        self.assertEqual(result.state, "stopped")
        self.assertEqual(result.reason, "startup_unstable")
        self.assertEqual(result.origin, None)

    def test_f12_preempts_baseline(self):
        result = self.guard.observe((500, 400), 0, f12=True)
        self.assertEqual(result.reason, "emergency_f12")
        self.assertEqual(self.guard.observe((500, 400), 10).state, "stopped")

    def test_held_mouse_button_aborts(self):
        self.guard.observe((500, 400), 0)
        result = self.guard.observe((500, 400), 100, buttons_held=True)
        self.assertEqual(result.reason, "mouse_button_held")

    def test_invalid_stop_signal_rejected(self):
        result = self.guard.observe((500, 400), 0, f12=1)
        self.assertEqual(result.reason, "invalid_stop_signal")

    def test_invalid_positions_rejected(self):
        self.assertEqual(self.guard.observe((True, 400), 0).reason,
                         "invalid_cursor_position")

    def test_cursor_outside_screen_rejected(self):
        self.assertEqual(self.guard.observe((3000, 400), 0).reason,
                         "invalid_cursor_position")

    def test_nonmonotonic_timestamp_permanently_stops(self):
        self.guard.observe((500, 400), 100)
        result = self.guard.observe((500, 400), 100)
        self.assertEqual(result.reason, "nonmonotonic_timestamp")
        self.assertEqual(self.guard.observe((500, 400), 200).state, "stopped")

    def test_ready_baseline_handover_keeps_real_gate_takeover_stop(self):
        self.guard.observe((500, 400), 0)
        self.guard.observe((520, 400), 100)
        self.guard.observe((520, 400), 200)
        ready = self.guard.observe((520, 400), 300)
        self.assertEqual(ready.state, "ready")
        self.assertNotIn("520", repr(ready))
        owner = ExclusiveControl()
        owner.request(ControlMode.GESTURE)
        lease = owner.acknowledge_started(ControlMode.GESTURE)
        cursor = FakeCursor(ready.origin)
        gate = FingerMoveGate(ScreenRect(0, 0, 1920, 1080), ready.origin)
        first = gate.evaluate(PixelPreview("pointer_preview", "mapped", 900, 500),
                              320, cursor=cursor, owner=owner, lease=lease)
        self.assertEqual(first.reason, "first_open_frame")
        self.assertEqual(cursor.moves, [])
        cursor.xy = (560, 400)  # external takeover AFTER arming
        stop = gate.evaluate(PixelPreview("pointer_preview", "mapped", 940, 500),
                             340, cursor=cursor, owner=owner, lease=lease)
        self.assertEqual(stop.reason, "manual_pointer_takeover")
        self.assertEqual(cursor.moves, [])


if __name__ == "__main__":
    unittest.main()
