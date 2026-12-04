"""G6.3B pure motion policy safety tests — no Win32, camera or cloud."""
from __future__ import annotations

import unittest

from satou.control.exclusive_modes_c16 import (
    ControlMode, ExclusiveControl,
)
from satou.control.gesture_pointer_mapping_g6_2 import PixelPreview, ScreenRect
from satou.control.gesture_finger_move_gate_g6_3b import (
    FingerMoveGate, FingerMoveResult, MAX_MOVE_STEP,
    MAX_DISTANCE_FROM_START, MAX_MOVES, MAX_SESSION_MS,
)


class FakeCursor:
    def __init__(self, xy=(500, 400)):
        self.xy = xy
        self.moves = []
        self.f12 = False
        self.pressed = False
        self.movement_succeeds = True
        self.postcheck_drift = False
        self.reads = 0

    def position(self):
        self.reads += 1
        return self.xy

    def move(self, x, y):
        self.moves.append((x, y))
        if not self.movement_succeeds:
            return False
        self.xy = (x + 50, y) if self.postcheck_drift else (x, y)
        return True

    def f12_pressed(self):
        return self.f12

    def buttons_pressed(self):
        return self.pressed


def pointer(x=1000, y=500):
    return PixelPreview("pointer_preview", "mapped", x, y)


class GateTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = FakeCursor()
        self.screen = ScreenRect(0, 0, 1920, 1080)
        self.gate = FingerMoveGate(self.screen, self.cursor.xy)

    def feed(self, evt, ts):
        return self.gate.evaluate(evt, ts, cursor=self.cursor,
                                  owner=self.owner, lease=self.lease)

    def test_first_open_frame_arms_without_moving(self):
        result = self.feed(pointer(), 100)
        self.assertEqual(result, FingerMoveResult("armed", "first_open_frame", 0))
        self.assertEqual(self.cursor.moves, [])

    def test_second_open_frame_moves_a_single_bounded_step(self):
        self.feed(pointer(), 100)
        result = self.feed(pointer(1060, 560), 200)
        self.assertEqual(result, FingerMoveResult("moved", "bounded_motion", 1))
        self.assertEqual(self.cursor.moves, [(512, 412)])

    def test_four_moves_remain_within_120px_of_start(self):
        self.feed(pointer(), 100)
        for i in range(1, 30):
            self.feed(pointer(1000+i*60, 500), 100+i*50)
        self.assertLessEqual(max(abs(x-500) for x,y in self.cursor.moves),
                             MAX_DISTANCE_FROM_START)
        self.assertTrue(all(abs(x-500) <= 120 for x,y in self.cursor.moves))

    def test_no_click_method_or_button_injection(self):
        self.assertFalse(hasattr(self.gate, "click"))
        self.assertFalse(hasattr(self.gate, "mouse_down"))
        self.feed(pointer(), 100)
        self.feed(PixelPreview("pinch_candidate", "mapped", 1100, 500), 200)
        self.assertEqual(self.cursor.moves, [])

    def test_pinch_clears_anchor_and_requires_new_open_frame(self):
        self.feed(pointer(), 100)
        self.feed(PixelPreview("pinch_candidate", "mapped", 1090, 500), 200)
        self.assertEqual(self.feed(pointer(1130, 500), 300).status, "armed")
        self.assertEqual(self.cursor.moves, [])

    def test_hold_pauses_without_move(self):
        self.feed(pointer(), 100)
        result = self.feed(PixelPreview("hold_preview", "mapped", 1200, 500), 200)
        self.assertEqual(result.reason, "hand_not_open")
        self.assertEqual(self.cursor.moves, [])

    def test_post_acquisition_tracking_loss_timeout_is_time_based(self):
        self.feed(pointer(), 100)
        # Four fast missing frames no longer close the camera.
        for t in range(200, 1400, 100):
            r = self.feed(PixelPreview("paused", "tracking_lost"), t)
            self.assertEqual(r.status, "paused")
            self.assertEqual(r.reason, "reacquiring_hand")
        last = self.feed(PixelPreview("paused", "tracking_lost"), 1400)
        self.assertEqual(last, FingerMoveResult("stopped", "tracking_lost", 0))
        self.assertEqual(self.cursor.moves, [])

    def test_startup_no_hand_first_four_frames_wait_without_moving(self):
        for ts in (100, 200, 300, 400):
            result = self.feed(PixelPreview("paused", "tracking_lost"), ts)
            self.assertEqual(result, FingerMoveResult(
                "paused", "waiting_for_hand", 0))
        self.assertFalse(self.gate.finished)
        self.assertEqual(self.cursor.moves, [])

    def test_startup_no_hand_times_out_after_3500ms(self):
        for ts in range(100, 3600, 100):
            self.assertEqual(
                self.feed(PixelPreview("paused", "tracking_lost"), ts).status,
                "paused")
        last = self.feed(PixelPreview("paused", "tracking_lost"), 3600)
        self.assertEqual(last, FingerMoveResult("stopped", "hand_not_found", 0))
        self.assertEqual(self.cursor.moves, [])

    def test_delayed_open_hand_acquires_after_many_missing_frames(self):
        for ts in range(100, 3000, 100):
            self.assertEqual(
                self.feed(PixelPreview("paused", "tracking_lost"), ts).status,
                "paused")
        self.assertEqual(self.feed(pointer(1100, 500), 3100).status, "armed")
        self.assertEqual(self.cursor.moves, [])
        self.assertEqual(self.feed(pointer(1180, 500), 3200).status, "moved")
        self.assertEqual(len(self.cursor.moves), 1)

    def test_transient_tracking_drop_rearms_without_cursor_jump(self):
        self.feed(pointer(1000, 500), 100)
        for ts in (200, 300, 400):
            self.assertEqual(
                self.feed(PixelPreview("paused", "tracking_lost"), ts).reason,
                "reacquiring_hand")
        result = self.feed(pointer(1500, 500), 500)
        self.assertEqual(result.status, "armed")
        self.assertEqual(self.cursor.moves, [])
        self.assertEqual(self.feed(pointer(1560, 500), 600).status, "moved")
        self.assertLessEqual(abs(self.cursor.moves[0][0] - 500), 12)

    def test_seen_nonopen_hand_does_not_trigger_startup_timeout(self):
        for ts in range(100, 3400, 100):
            self.feed(PixelPreview("paused", "tracking_lost"), ts)
        self.assertEqual(self.feed(
            PixelPreview("paused", "gesture_not_open"), 3400).reason,
            "hand_not_open")
        result = self.feed(PixelPreview("paused", "tracking_lost"), 3500)
        self.assertEqual(result.reason, "reacquiring_hand")
        self.assertEqual(self.cursor.moves, [])

    def test_f12_interrupts_during_startup_wait(self):
        self.feed(PixelPreview("paused", "tracking_lost"), 100)
        self.cursor.f12 = True
        self.assertEqual(self.feed(
            PixelPreview("paused", "tracking_lost"), 200).reason,
            "emergency_f12")
        self.assertEqual(self.cursor.moves, [])

    def test_manual_mouse_takeover_interrupts_during_startup_wait(self):
        self.feed(PixelPreview("paused", "tracking_lost"), 100)
        self.cursor.xy = (600, 470)
        self.assertEqual(self.feed(
            PixelPreview("paused", "tracking_lost"), 200).reason,
            "manual_pointer_takeover")
        self.assertEqual(self.cursor.xy, (600, 470))
        self.assertEqual(self.cursor.moves, [])

    def test_frame_cap_guards_even_if_clock_advances_too_slowly(self):
        from satou.control.gesture_finger_move_gate_g6_3b import MAX_FRAMES
        for ts in range(1, MAX_FRAMES + 1):
            result = self.feed(PixelPreview("paused", "tracking_lost"), ts)
            self.assertEqual(result.status, "paused")
        result = self.feed(PixelPreview("paused", "tracking_lost"),
                           MAX_FRAMES + 1)
        self.assertEqual(result.reason, "frame_limit")
        self.assertEqual(self.cursor.moves, [])

    def test_tracking_loss_resets_anchor_not_using_stale_position(self):
        self.feed(pointer(), 100)
        self.feed(PixelPreview("paused", "tracking_lost"), 200)
        self.assertEqual(self.feed(pointer(1200, 500), 300).status, "armed")
        self.assertEqual(self.cursor.moves, [])

    def test_unreliable_landmarks_pause_without_false_tracking_loss(self):
        self.feed(pointer(1000, 500), 100)
        for ts in range(200, 3000, 100):
            r = self.feed(PixelPreview("paused", "hand_unreliable"), ts)
            self.assertEqual(r.status, "paused")
            self.assertEqual(r.reason, "hand_unreliable")
        self.assertEqual(self.cursor.moves, [])
        self.assertFalse(self.gate.finished)

    def test_unreliable_at_start_keeps_cursor_off(self):
        for ts in range(100, 4000, 100):
            r = self.feed(PixelPreview("paused", "hand_unreliable"), ts)
            self.assertEqual(r.reason, "hand_unreliable")
        self.assertEqual(self.cursor.moves, [])
        self.assertFalse(self.gate.finished)

    def test_unreliable_hand_recovery_requires_fresh_open_anchor(self):
        self.feed(pointer(1000, 500), 100)
        self.feed(pointer(1040, 500), 200)
        self.feed(PixelPreview("paused", "hand_unreliable"), 300)
        self.assertEqual(self.feed(pointer(1400, 500), 400).status, "armed")
        self.assertEqual(self.cursor.moves, [(512, 400)])
        self.assertEqual(self.feed(pointer(1450, 500), 500).status, "moved")
        self.assertLessEqual(abs(self.cursor.moves[-1][0] - 500), 120)

    def test_unreliable_hand_followed_by_absent_hand_still_times_out(self):
        self.feed(PixelPreview("paused", "hand_unreliable"), 100)
        self.assertEqual(self.feed(
            PixelPreview("paused", "tracking_lost"), 200).reason,
            "reacquiring_hand")
        # Simulate a continuously sampled camera, rather than skipping
        # 1200ms in one step. G6.3B safely pauses on gaps > 700ms, so
        # the tracking-loss timer must be tested with regular frames.
        for ts in (500, 800, 1100):
            self.assertEqual(self.feed(
                PixelPreview("paused", "tracking_lost"), ts).reason,
                "reacquiring_hand")
        self.assertEqual(self.feed(
            PixelPreview("paused", "tracking_lost"), 1400).reason,
            "tracking_lost")
        self.assertEqual(self.cursor.moves, [])

    def test_f12_active_during_hand_geometry_pause(self):
        self.feed(PixelPreview("paused", "hand_unreliable"), 100)
        self.cursor.f12 = True
        self.assertEqual(self.feed(
            PixelPreview("paused", "hand_unreliable"), 200).reason,
            "emergency_f12")
        self.assertEqual(self.cursor.moves, [])

    def test_button_held_during_geometry_pause_triggers_stop(self):
        self.feed(PixelPreview("paused", "hand_unreliable"), 100)
        self.cursor.pressed = True
        self.assertEqual(self.feed(
            PixelPreview("paused", "hand_unreliable"), 200).reason,
            "mouse_button_held")
        self.assertEqual(self.cursor.moves, [])

    def test_unreliable_geometry_cannot_bypass_12_second_cap(self):
        self.feed(PixelPreview("paused", "hand_unreliable"), 100)
        self.assertEqual(self.feed(PixelPreview("paused", "hand_unreliable"),
                                   12100).reason, "session_limit")
        self.assertEqual(self.cursor.moves, [])

    def test_manual_takeover_stops_without_restoring_cursor(self):
        self.feed(pointer(), 100)
        self.cursor.xy = (650, 450)
        self.assertEqual(self.feed(pointer(1060, 500), 200).reason,
                         "manual_pointer_takeover")
        self.assertEqual(self.cursor.xy, (650, 450))
        self.assertEqual(self.cursor.moves, [])

    def test_small_manual_jitter_tolerated(self):
        self.feed(pointer(), 100)
        self.cursor.xy = (502, 401)
        self.assertEqual(self.feed(pointer(1040, 500), 200).status, "moved")

    def test_f12_stops_even_without_hand(self):
        self.cursor.f12 = True
        result = self.feed(PixelPreview("paused", "tracking_lost"), 100)
        self.assertEqual(result.reason, "emergency_f12")
        self.assertEqual(self.cursor.moves, [])

    def test_held_mouse_button_stops_before_motion(self):
        self.cursor.pressed = True
        self.assertEqual(self.feed(pointer(), 100).reason, "mouse_button_held")
        self.assertEqual(self.cursor.moves, [])

    def test_button_pressed_on_next_frame_stops(self):
        self.feed(pointer(), 100)
        self.cursor.pressed = True
        self.assertEqual(self.feed(pointer(1080,500), 200).status, "stopped")
        self.assertEqual(self.cursor.moves, [])

    def test_cursor_api_failure_sanitized(self):
        def fail():
            raise OSError("PRIVATE DEVICE")
        self.cursor.position = fail
        r = self.feed(pointer(), 100)
        self.assertEqual(r.reason, "cursor_unavailable")
        self.assertNotIn("PRIVATE", repr(r))

    def test_backend_move_failure_no_retry(self):
        self.feed(pointer(), 100)
        self.cursor.movement_succeeds = False
        r = self.feed(pointer(1080,500), 200)
        self.assertEqual(r.reason, "cursor_move_failed")
        self.assertEqual(len(self.cursor.moves), 1)

    def test_post_move_drift_stops_without_retry(self):
        self.feed(pointer(), 100)
        self.cursor.postcheck_drift = True
        r = self.feed(pointer(1080,500), 200)
        self.assertEqual(r.reason, "cursor_postcheck_failed")
        self.assertEqual(len(self.cursor.moves), 1)

    def test_lost_lease_fails_closed(self):
        self.owner.fail_closed()
        with self.assertRaises(PermissionError):
            self.feed(pointer(), 100)
        self.assertTrue(self.gate.finished)

    def test_pc_mode_cannot_drive_gate(self):
        pc = ExclusiveControl()
        pc.request(ControlMode.PC)
        lease = pc.acknowledge_started(ControlMode.PC)
        with self.assertRaises(PermissionError):
            self.gate.evaluate(pointer(), 100, cursor=self.cursor,
                               owner=pc, lease=lease)

    def test_frame_time_must_be_monotonic(self):
        self.feed(pointer(), 100)
        r = self.feed(pointer(1050,500), 100)
        self.assertEqual(r.reason, "nonmonotonic_timestamp")
        self.assertEqual(self.cursor.moves, [])

    def test_bad_timestamp_fails_closed(self):
        self.assertEqual(self.feed(pointer(), True).reason, "invalid_timestamp")

    def test_long_gap_reanchors_without_jump(self):
        self.feed(pointer(), 100)
        self.assertEqual(self.feed(pointer(1100,500), 1000).reason, "frame_gap")
        self.assertEqual(self.feed(pointer(1200,500), 1100).status, "armed")
        self.assertEqual(self.cursor.moves, [])

    def test_12_second_session_limit_stops(self):
        self.feed(pointer(), 100)
        r = self.feed(pointer(1200,500), 12100)
        self.assertEqual(r.reason, "session_limit")
        self.assertEqual(self.cursor.moves, [])

    def test_invalid_pixel_preview_rejected(self):
        self.assertEqual(self.feed({"kind": "pointer_preview"}, 100).reason,
                         "invalid_preview")

    def test_invalid_coordinate_outside_screen_rejected(self):
        self.assertEqual(self.feed(pointer(999999, 0), 100).reason,
                         "invalid_preview")

    def test_invalid_reason_not_trusted(self):
        self.assertEqual(self.feed(
            PixelPreview("pointer_preview", "PRIVATE", 1000, 500), 100).reason,
            "invalid_preview")

    def test_stop_is_permanent_even_after_open_hand(self):
        self.gate.stop()
        self.assertEqual(self.feed(pointer(), 100).reason, "session_finished")
        self.assertEqual(self.cursor.moves, [])

    def test_nonfinite_screen_values_cannot_construct_gate(self):
        with self.assertRaises(ValueError):
            FingerMoveGate(self.screen, (True, 1))

    def test_screen_with_negative_origin(self):
        screen = ScreenRect(-1920, -200, 3840, 1440)
        cursor = FakeCursor(xy=(-500, 200))
        gate = FingerMoveGate(screen, cursor.xy)
        self.assertEqual(gate.evaluate(pointer(-400,200), 100, cursor=cursor,
                          owner=self.owner,lease=self.lease).status, "armed")

    def test_step_and_session_caps_are_small(self):
        self.assertEqual(MAX_MOVE_STEP, 12)
        self.assertEqual(MAX_DISTANCE_FROM_START, 120)
        self.assertLessEqual(MAX_MOVES, 45)
        self.assertLessEqual(MAX_SESSION_MS, 12000)


if __name__ == "__main__":
    unittest.main()
