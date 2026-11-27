"""G15 Capri gesture settings: pure local tuning, consent and fake cursor.

No real webcam, mouse, Windows inputs, user files or network access.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import threading
import unittest
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_finger_states_g12 import classify_fingers
from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_palm_deadzone_g141 import (
    classify_g14_fingers, palm_preview_polygon, thumb_inside_palm,
)
from satou.control.gesture_three_modes_g14 import ThreeGestureGate
from satou.control.gesture_runtime_g14 import (
    G14Result, main, run_g14,
)
from satou.control.gesture_tuning_g15 import (
    GestureTuning, parse_capri_args, CONSENT,
)
from test_c16_g14_three_gesture_desktop import (
    TestCursor as FakeCursor, pose,
)
from test_c16_g12_cvzone_finger_preview import hand


def params(*, speed="balanced", sense="100", smooth="balanced",
           scroll_sense="100", units="240", left="0", right="0",
           scroll="1", thumb="100"):
    return ["--capri-gesture-g15", speed, sense, smooth,
            scroll_sense, units, left, right, scroll, thumb]


class _OpenConsentPipe:
    """Pretend the .NET stdin pipe is open without an immediate STOP/EOF.

    A separate G17.8 test covers STOP buffered during native preload.
    """
    def __iter__(self):
        return self

    def __next__(self):
        threading.Event().wait(0.25)
        raise StopIteration


class G15SettingsValidationTests(unittest.TestCase):
    def test_safe_defaults_do_not_enable_physical_hold(self):
        tuning = GestureTuning()
        self.assertFalse(tuning.left_enabled)
        self.assertFalse(tuning.right_enabled)
        self.assertTrue(tuning.scroll_enabled)
        self.assertEqual(tuning.smoothing, "balanced")

    def test_exact_gui_args_parsed(self):
        tuned = parse_capri_args(params(
            speed="fast", sense="135", smooth="smooth",
            scroll_sense="120", units="360", left="1",
            right="1", scroll="0", thumb="85"))
        self.assertIsNotNone(tuned)
        self.assertEqual(tuned.speed, "fast")
        self.assertEqual(tuned.sensitivity, 135)
        self.assertEqual(tuned.scroll_units, 360)
        self.assertEqual(tuned.thumb_deadzone_percent, 85)
        self.assertTrue(tuned.left_enabled)
        self.assertTrue(tuned.right_enabled)
        self.assertFalse(tuned.scroll_enabled)

    def test_old_cli_cannot_be_parsed_as_capri_session(self):
        self.assertIsNone(parse_capri_args(["--three-gesture-balanced"]))
        self.assertIsNone(parse_capri_args(["--three-gesture-fast"]))

    def test_wrong_arg_count_rejected(self):
        self.assertIsNone(parse_capri_args(params()[:-1]))
        self.assertIsNone(parse_capri_args(params() + ["--auto"]))

    def test_bad_numeric_fields_rejected(self):
        for args in (
            params(sense="300"), params(sense="-1"),
            params(scroll_sense="0"), params(units="999"),
            params(thumb="180"), params(sense="abc"),
        ):
            with self.subTest(args=args):
                self.assertIsNone(parse_capri_args(args))

    def test_invalid_booleans_and_shell_strings_rejected(self):
        for args in (
            params(left="true"), params(scroll="2"),
            params(right="1;calc.exe"), params(speed="fast --inject"),
        ):
            with self.subTest(args=args):
                self.assertIsNone(parse_capri_args(args))

    def test_type_and_range_enforced_on_programmatic_usage(self):
        for setting in (
            dict(sensitivity=True), dict(sensitivity=151),
            dict(scroll_sensitivity=69), dict(scroll_units=241),
            dict(thumb_deadzone_percent=79),
            dict(left_enabled=1), dict(right_enabled="true"),
            dict(scroll_enabled=1), dict(smoothing="freeform"),
        ):
            with self.subTest(setting=setting), self.assertRaises(ValueError):
                GestureTuning(**setting)

    def test_scroll_sensitivity_changes_trigger_in_bounded_range(self):
        low = GestureTuning(scroll_sensitivity=70).scroll_trigger(.018)
        high = GestureTuning(scroll_sensitivity=150).scroll_trigger(.018)
        self.assertGreater(low, high)
        self.assertGreaterEqual(high, .010)
        self.assertLessEqual(low, .030)

    def test_smoothing_modes_have_ordered_alpha(self):
        smooth = GestureTuning(smoothing="smooth").smoothing_range()
        responsive = GestureTuning(smoothing="responsive").smoothing_range()
        self.assertLess(smooth[0], responsive[0])
        self.assertLess(smooth[1], responsive[1])

    def test_thumb_zone_outline_matches_classification_scale(self):
        points = hand()
        self.assertTrue(thumb_inside_palm(points, 100))
        narrow = palm_preview_polygon(points, 640, 480, 80)
        wide = palm_preview_polygon(points, 640, 480, 120)
        self.assertEqual(len(narrow), 4)
        self.assertNotEqual(narrow, wide)
        self.assertEqual(classify_g14_fingers(points).states,
                         classify_g14_fingers(points, 100).states)

    def test_invalid_thumb_zone_fail_closed(self):
        with self.assertRaises(ValueError):
            classify_g14_fingers(hand(), 300)


class G15GatedInteractionTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = FakeCursor()

    def gate_for(self, tune):
        return ThreeGestureGate(self.cursor.bounds(), self.cursor,
                                speed=tune.speed, tuning=tune)

    def step(self, gate, name, ms, dx=0.0):
        points = [NormalizedPoint(p.x+dx, p.y) for p in pose(name)]
        return gate.tick(points, classify_fingers(points), ms,
                         control=self.owner, lease=self.lease)

    def arm(self, gate):
        self.step(gate, "NEUTRAL", 0)
        self.step(gate, "NEUTRAL", 150)

    def test_disabled_left_stays_move_only(self):
        gate = self.gate_for(GestureTuning())
        self.arm(gate)
        for ts in range(200, 1700, 100):
            self.step(gate, "LEFT_CLICK", ts)
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.downs, 0)

    def test_enabled_left_issues_one_held_button(self):
        gate = self.gate_for(GestureTuning(left_enabled=True))
        self.arm(gate)
        for ts in range(200, 1700, 100):
            self.step(gate, "LEFT_CLICK", ts)
        self.assertEqual(self.cursor.downs, 1)
        self.assertTrue(self.cursor.held)
        self.step(gate, "NEUTRAL", 1800)
        self.assertFalse(self.cursor.held)
        self.assertEqual(self.cursor.ups, 1)

    def test_disabled_right_stays_move_only(self):
        gate = self.gate_for(GestureTuning())
        self.arm(gate)
        for ts in range(200, 1700, 100):
            self.step(gate, "RIGHT_CLICK", ts)
        self.assertFalse(self.cursor.right_held)
        self.assertEqual(self.cursor.right_downs, 0)

    def test_enabled_right_holds_until_release(self):
        gate = self.gate_for(GestureTuning(right_enabled=True))
        self.arm(gate)
        for ts in range(200, 1700, 100):
            self.step(gate, "RIGHT_CLICK", ts)
        self.assertEqual(self.cursor.right_downs, 1)
        self.assertTrue(self.cursor.right_held)
        self.step(gate, "NEUTRAL", 1800)
        self.assertEqual(self.cursor.right_ups, 1)

    def test_disabled_scroll_does_not_move_cursor_or_wheel(self):
        gate = self.gate_for(GestureTuning(scroll_enabled=False))
        self.arm(gate)
        self.step(gate, "DRAG", 200)
        self.step(gate, "DRAG", 500, .10)
        self.assertEqual(self.cursor.scroll_directions, [])
        self.assertEqual(self.cursor.moves, [])
        self.assertEqual(self.cursor.downs, 0)

    def test_enabled_scroll_uses_bound_sensitivity(self):
        gate = self.gate_for(GestureTuning(scroll_sensitivity=150))
        self.arm(gate)
        self.step(gate, "DRAG", 200)
        self.step(gate, "DRAG", 400, .015)
        self.assertIn("right", self.cursor.scroll_directions)
        self.assertEqual(self.cursor.moves, [])

    def test_custom_gain_and_smoothing_reach_gate(self):
        tune = GestureTuning(sensitivity=145, smoothing="smooth")
        gate = self.gate_for(tune)
        self.assertAlmostEqual(gate.gain, 2.4 * 1.45)
        self.assertEqual(
            (gate.smooth_low, gate.smooth_high), tune.smoothing_range())

    def test_tuning_speed_mismatch_rejected_before_input(self):
        with self.assertRaises(ValueError):
            ThreeGestureGate(self.cursor.bounds(), self.cursor,
                             speed="fast", tuning=GestureTuning())

    def test_native_session_unapproved_denied_without_hardware(self):
        result = run_g14(control=self.owner, lease=self.lease,
                         approved=False, tuning=GestureTuning())
        self.assertEqual(result.reason, "explicit_approval_required")

    def test_gui_stop_event_stops_before_frame_or_native_input(self):
        # Reuse existing fake camera / cursor fixture through a module alias,
        # not importing another unittest.TestCase into this test namespace.
        import test_c16_g14_three_gesture_desktop as mock
        fixture = mock.G14MockRuntimeTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        stop = threading.Event()
        stop.set()
        result = run_g14(
            control=fixture.owner, lease=fixture.lease, approved=True,
            tuning=GestureTuning(), speed="balanced",
            model_path=fixture.model, cv2_module=fixture.cv,
            mp_module=fixture.mp, cursor_factory=lambda: fixture.cursor,
            clock=mock.Monotonic(), stop_requested=stop)
        self.assertEqual(result.reason, "operator_stop")
        self.assertEqual(result.frames, 0)
        self.assertEqual(result.left_clicks + result.right_clicks +
                         result.scrolls, 0)
        # G17.2: STOP already pending before startup must not even OPEN
        # the webcam, rather than opening it just to release immediately.
        self.assertEqual(fixture.cv.created, 0)
        self.assertFalse(fixture.cv.capture.released)




class G15CliConsentTests(unittest.TestCase):
    def test_old_authorization_cannot_start_g15(self):
        with patch("builtins.input",
                   return_value="IZINKAN KONTROL GESTUR DESKTOP G14.4"), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock"
                   ) as lock, redirect_stdout(io.StringIO()):
            self.assertEqual(main(params()), 1)
        lock.assert_not_called()

    def test_invalid_config_does_not_even_prompt_for_consent(self):
        with patch("builtins.input",
                   side_effect=AssertionError("should not prompt")), \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(params(sense="nope")), 2)

    def test_manual_g15_consent_relay_enters_single_locked_session(self):
        response = G14Result("stopped", "operator_stop")
        with patch("builtins.input", return_value=CONSENT), \
             patch("sys.stdin", _OpenConsentPipe()), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock",
                   side_effect=lambda fn: fn()) as lock, \
             patch("satou.control.gesture_runtime_g14._capri_preload_dependencies",
                   return_value=(object(), object())), \
             patch("satou.control.gesture_runtime_g14.run_g14",
                   return_value=response) as live, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(params()), 0)
        self.assertEqual(lock.call_count, 1)
        tuning = live.call_args.kwargs["tuning"]
        self.assertIsInstance(tuning, GestureTuning)
        self.assertEqual(tuning.scroll_units, 240)
        self.assertIsNotNone(live.call_args.kwargs["stop_requested"])


if __name__ == "__main__":
    unittest.main()
