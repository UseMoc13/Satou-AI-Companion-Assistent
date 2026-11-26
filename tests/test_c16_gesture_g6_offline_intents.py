"""C16 Gesture G6: no camera, mouse, keyboard, network or MediaPipe imports."""
import math
import unittest

from satou.control.exclusive_modes_c16 import (
    ControlLease, ControlMode, ExclusiveControl,
)
from satou.control.gesture_intent_g6 import (
    GestureConfig, GestureIntentPreview, NormalizedPoint,
)


def hand(*, pinched=False, tiny=False, index_x=None):
    points = [NormalizedPoint(0.5, 0.5) for _ in range(21)]
    points[9] = NormalizedPoint(0.5, 0.53 if tiny else 0.75)
    points[4] = NormalizedPoint(0.50, 0.4)
    points[8] = NormalizedPoint(index_x if index_x is not None else
                                (0.52 if pinched else 0.69), 0.4)
    return points


class GestureG6OfflineTests(unittest.TestCase):
    def setUp(self):
        self.manager = ExclusiveControl()
        self.manager.request(ControlMode.GESTURE)
        self.lease = self.manager.acknowledge_started(ControlMode.GESTURE)
        self.engine = GestureIntentPreview()

    def eval(self, frame, t):
        return self.engine.evaluate(frame, t, control=self.manager,
                                    lease=self.lease)

    def test_explicit_control_lease_required(self):
        off = ExclusiveControl()
        with self.assertRaises(PermissionError):
            self.engine.evaluate([hand()], 1, control=off, lease=self.lease)

    def test_pc_lease_cannot_grant_gesture(self):
        pc = ExclusiveControl()
        pc.request(ControlMode.PC)
        grant = pc.acknowledge_started(ControlMode.PC)
        with self.assertRaises(PermissionError):
            self.engine.evaluate([hand()], 1, control=pc, lease=grant)

    def test_forged_control_mode_rejected(self):
        fake = ControlLease(ControlMode.PC, self.lease.generation)
        with self.assertRaises(PermissionError):
            self.engine.evaluate([hand()], 1, control=self.manager, lease=fake)

    def test_open_hand_only_previews_motion(self):
        out = self.eval([hand()], 100)
        self.assertEqual(out.kind, "move_preview")
        self.assertEqual(out.reason, "open")
        self.assertAlmostEqual(out.x, 0.69)
        self.assertAlmostEqual(out.y, 0.4)

    def test_first_frame_pinched_is_not_armed(self):
        out = self.eval([hand(pinched=True)], 100)
        self.assertEqual(out.kind, "move_preview")
        self.assertEqual(out.reason, "not_armed")

    def test_pinch_requires_sustained_hold(self):
        self.eval([hand()], 100)
        self.assertEqual(self.eval([hand(pinched=True)], 200).kind, "hold_preview")
        self.assertEqual(self.eval([hand(pinched=True)], 400).reason, "pinch_pending")
        self.assertEqual(self.eval([hand(pinched=True)], 450).kind, "click_preview")

    def test_one_click_per_pinch_even_after_long_hold(self):
        self.eval([hand()], 100)
        self.eval([hand(pinched=True)], 200)
        self.eval([hand(pinched=True)], 450)
        for t in (550, 660, 880, 1000):
            self.assertNotEqual(self.eval([hand(pinched=True)], t).kind,
                                "click_preview")

    def test_release_required_for_second_click(self):
        self.eval([hand()], 100)
        self.eval([hand(pinched=True)], 200)
        self.assertEqual(self.eval([hand(pinched=True)], 450).kind,
                         "click_preview")
        self.assertEqual(self.eval([hand()], 650).reason, "open")
        self.assertEqual(self.eval([hand(pinched=True)], 700).reason, "pinch_start")
        self.assertEqual(self.eval([hand(pinched=True)], 980).reason, "cooldown")
        self.assertEqual(self.eval([hand(pinched=True)], 1150).kind,
                         "click_preview")

    def test_midband_hysteresis_does_not_rearm(self):
        self.eval([hand()], 100)
        self.eval([hand(pinched=True)], 200)
        self.eval([hand(pinched=True)], 450)
        midway = hand(index_x=0.60)
        self.assertEqual(self.eval([midway], 550).reason, "hysteresis")
        self.assertEqual(self.eval([hand(pinched=True)], 600).reason,
                         "not_armed")

    def test_no_hand_clears_pending_click(self):
        self.eval([hand()], 100)
        self.eval([hand(pinched=True)], 200)
        self.assertEqual(self.eval([], 300).reason, "no_hand")
        self.assertEqual(self.eval([hand(pinched=True)], 400).reason,
                         "not_armed")

    def test_multiple_hands_suspends_gesture(self):
        self.eval([hand()], 100)
        self.assertEqual(self.eval([hand(), hand()], 200).reason,
                         "ambiguous_hands")
        self.assertEqual(self.eval([hand(pinched=True)], 300).reason,
                         "not_armed")

    def test_invalid_landmarks_fail_closed(self):
        for invalid in (hand()[:-1], ["x"] * 21,
                        tuple(hand()[:-1]) + (NormalizedPoint(-1, 0),),
                        tuple(hand()[:-1]) + (NormalizedPoint(math.nan, 0),),
                        tuple(hand()[:-1]) + (NormalizedPoint(True, 0),)):
            self.engine.reset()
            with self.subTest(kind=type(invalid).__name__):
                self.assertEqual(self.eval([invalid], 100).reason,
                                 "invalid_landmarks")

    def test_invalid_hand_container_fail_closed(self):
        self.assertEqual(self.eval("PRIVATE", 100).reason, "invalid_hands")

    def test_too_small_palm_blocks_input(self):
        self.assertEqual(self.eval([hand(tiny=True)], 100).reason,
                         "hand_too_small")

    def test_timestamps_must_be_monotonic(self):
        self.eval([hand()], 100)
        self.assertEqual(self.eval([hand()], 100).reason,
                         "nonmonotonic_timestamp")
        self.assertEqual(self.eval([hand(pinched=True)], 101).reason,
                         "not_armed")

    def test_invalid_time_clears_armed_state(self):
        self.eval([hand()], 100)
        self.assertEqual(self.eval([hand()], -1).reason, "invalid_timestamp")
        self.assertEqual(self.eval([hand(pinched=True)], 101).reason,
                         "not_armed")

    def test_boolean_timestamp_rejected(self):
        self.assertEqual(self.eval([hand()], True).reason, "invalid_timestamp")

    def test_camera_frame_gap_cancels_pinch(self):
        self.eval([hand()], 100)
        self.eval([hand(pinched=True)], 200)
        self.assertEqual(self.eval([hand(pinched=True)], 1200).reason,
                         "tracking_gap")
        self.assertEqual(self.eval([hand(pinched=True)], 1300).reason,
                         "not_armed")

    def test_deadzone_blocks_micro_jitter(self):
        self.eval([hand()], 100)
        r = self.eval([hand(index_x=0.695)], 200)
        self.assertAlmostEqual(r.x, 0.69)

    def test_large_movement_is_smoothed(self):
        self.eval([hand()], 100)
        r = self.eval([hand(index_x=0.89)], 200)
        self.assertGreater(r.x, 0.69)
        self.assertLess(r.x, 0.89)

    def test_switch_to_pc_revokes_gesture(self):
        self.eval([hand()], 100)
        self.manager.request(ControlMode.PC)
        with self.assertRaises(PermissionError):
            self.eval([hand()], 200)
        self.assertIsNone(self.engine._last_xy)

    def test_fail_closed_revokes_and_resets(self):
        self.eval([hand()], 100)
        self.manager.fail_closed()
        with self.assertRaises(PermissionError):
            self.eval([hand()], 200)
        self.assertIsNone(self.engine._pinch_since)

    def test_config_values_are_constrained(self):
        for config in (
            {"pinch_close_ratio": 0.5, "pinch_release_ratio": 0.4},
            {"smoothing_alpha": 0},
            {"smoothing_alpha": True},
            {"deadzone": -1},
            {"hold_ms": 0},
            {"cooldown_ms": 3.2},
            {"max_frame_gap_ms": -8},
            {"min_palm_span": float("nan")},
        ):
            with self.subTest(config=config), self.assertRaises(ValueError):
                GestureConfig(**config)

    def test_manual_reset_rearms_only_after_open(self):
        self.eval([hand()], 100)
        self.engine.reset()
        self.assertEqual(self.eval([hand(pinched=True)], 200).reason,
                         "not_armed")
        self.assertEqual(self.eval([hand()], 300).reason, "open")

    def test_invalid_frame_does_not_echo_user_coordinates(self):
        out = self.eval([[NormalizedPoint(-2, -2)] * 21], 100)
        self.assertEqual(out.reason, "invalid_landmarks")
        self.assertNotIn("-2", repr(out))

    def test_no_native_io_imports_in_core(self):
        # The pure core must not import hardware, automation or cloud packages.
        from satou.control import gesture_intent_g6
        self.assertNotIn("cv2", vars(gesture_intent_g6))
        self.assertNotIn("mediapipe", vars(gesture_intent_g6))
        self.assertFalse(hasattr(self.engine, "click"))
        self.assertFalse(hasattr(self.engine, "move_mouse"))


if __name__ == "__main__":
    unittest.main()
