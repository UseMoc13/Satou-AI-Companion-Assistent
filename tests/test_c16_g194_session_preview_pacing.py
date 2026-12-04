"""G19.4 offline tests for session duration, preview pacing and cursor EMA.

NO real camera, Windows input, microphone, personal files or cloud.
"""
from __future__ import annotations

import io
from contextlib import redirect_stdout
from unittest.mock import patch
import unittest

from satou.control.exclusive_modes_c16 import ExclusiveControl, ControlMode
from satou.control.gesture_finger_states_g12 import classify_fingers
from satou.control.gesture_preview_pacing_g194 import (
    FramePerformance, PreviewPacer, preview_is_minimized,
)
from satou.control.gesture_runtime_g14 import main, run_g14
from satou.control.gesture_three_modes_g14 import (
    ThreeGestureGate, MAX_SESSION_MS,
)
from satou.control.gesture_mapping_gate_g193 import MappedGestureGate
from satou.control.gesture_tuning_g15 import (
    GestureTuning, parse_capri_args,
)
from test_c16_g14_three_gesture_desktop import TestCursor, pose
from test_c16_g193_mapping_runtime_optin import profile


def old_capri_args():
    return ["--capri-gesture-g15", "balanced", "100", "balanced",
            "100", "240", "0", "0", "1", "100", "100"]


class G194SessionPreferencesTests(unittest.TestCase):
    def test_default_is_ten_minutes_preview_on(self):
        cfg = GestureTuning()
        self.assertEqual(cfg.session_minutes, 10)
        self.assertTrue(cfg.preview_enabled)
        self.assertEqual(MAX_SESSION_MS, 600000)

    def test_g15_legacy_cli_still_defaults_ten_minutes_preview_on(self):
        for args in (old_capri_args()[:10], old_capri_args()):
            p = parse_capri_args(args)
            self.assertIsNotNone(p)
            self.assertEqual(p.session_minutes, 10)
            self.assertTrue(p.preview_enabled)

    def test_timed_and_manual_g15_flags_are_exact(self):
        for minutes in (0, 5, 10, 15, 30, 60):
            for preview in ("0", "1"):
                with self.subTest(minutes=minutes, preview=preview):
                    config = parse_capri_args(
                        old_capri_args() + [str(minutes), preview])
                    self.assertIsNotNone(config)
                    self.assertEqual(config.session_minutes, minutes)
                    self.assertEqual(config.preview_enabled,
                                     preview == "1")

    def test_session_time_and_preview_type_guard(self):
        for change in (
            {"session_minutes": -1}, {"session_minutes": 1},
            {"session_minutes": 61}, {"session_minutes": 120},
            {"session_minutes": True}, {"preview_enabled": 1},
            {"preview_enabled": "false"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                GestureTuning(**change)

    def test_unknown_cli_flags_rejected_before_consent(self):
        for extra in (["1", "1"], ["0", "2"], ["-1", "1"],
                      ["10", "--shell"], ["999", "0"]):
            self.assertIsNone(parse_capri_args(old_capri_args() + extra))
        with patch("builtins.input",
                   side_effect=AssertionError("cannot request consent")), \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(old_capri_args() + ["10", "2"]), 2)

    def test_manual_none_gate_survives_expired_default_deadline(self):
        owner = ExclusiveControl()
        owner.request(ControlMode.GESTURE)
        lease = owner.acknowledge_started(ControlMode.GESTURE)
        cursor = TestCursor()
        gate = ThreeGestureGate(cursor.bounds(), cursor, speed="balanced",
                                session_limit_ms=None)
        hand = pose("NEUTRAL")
        shape = classify_fingers(hand)
        gate.tick(hand, shape, 0, control=owner, lease=lease)
        later = gate.tick(hand, shape, MAX_SESSION_MS + 1000,
                          control=owner, lease=lease)
        self.assertFalse(gate.finished)
        self.assertEqual(later.reason, "tracking_gap")
        self.assertTrue(gate.stop())

    def test_timed_five_minute_gate_stops_at_exact_limit(self):
        owner = ExclusiveControl()
        owner.request(ControlMode.GESTURE)
        lease = owner.acknowledge_started(ControlMode.GESTURE)
        cursor = TestCursor()
        gate = ThreeGestureGate(cursor.bounds(), cursor, speed="balanced",
                                session_limit_ms=300000)
        hand = pose("NEUTRAL")
        shape = classify_fingers(hand)
        gate.tick(hand, shape, 0, control=owner, lease=lease)
        result = gate.tick(hand, shape, 300000,
                           control=owner, lease=lease)
        self.assertTrue(gate.finished)
        self.assertEqual(result.reason, "session_limit")

    def test_manual_mapped_gate_preserves_f12_emergency_release(self):
        owner = ExclusiveControl()
        owner.request(ControlMode.GESTURE)
        lease = owner.acknowledge_started(ControlMode.GESTURE)
        cursor = TestCursor()
        gate = MappedGestureGate(cursor.bounds(), cursor, speed="balanced",
                                 tuning=GestureTuning(session_minutes=0),
                                 mapping=profile(),
                                 session_limit_ms=None)
        hand = pose("NEUTRAL")
        shape = classify_fingers(hand)
        gate.tick(hand, shape, 0, control=owner, lease=lease)
        cursor.f12 = True
        result = gate.tick(hand, shape, MAX_SESSION_MS + 1000,
                           control=owner, lease=lease)
        self.assertEqual(result.reason, "emergency_f12")
        self.assertTrue(gate.finished)


class G194PreviewPacingTests(unittest.TestCase):
    def test_preview_disabled_never_draws_or_pumps(self):
        policy = PreviewPacer(enabled=False)
        for t in range(0, 5000, 11):
            self.assertFalse(policy.should_draw(t))
            self.assertFalse(policy.should_pump(t))
            self.assertFalse(policy.should_probe(t))

    def test_preview_draw_rate_independent_of_camera_sample_rate(self):
        policy = PreviewPacer(enabled=True)
        timestamps = range(0, 1000, 10)
        drawn = [t for t in timestamps if policy.should_draw(t)]
        self.assertGreaterEqual(len(drawn), 11)
        self.assertLessEqual(len(drawn), 14)
        self.assertTrue(all(b - a >= 75 for a, b in zip(
            drawn, drawn[1:])))

    def test_minimize_skips_render_but_pumps_input_at_bounded_rate(self):
        policy = PreviewPacer()
        self.assertTrue(policy.should_draw(0))
        self.assertFalse(policy.should_draw(100, minimized=True))
        self.assertTrue(policy.should_pump(0, minimized=True))
        self.assertFalse(policy.should_pump(100, minimized=True))
        self.assertTrue(policy.should_pump(200, minimized=True))
        self.assertTrue(policy.should_draw(300))

    def test_preview_probe_is_periodic_not_per_frame(self):
        policy = PreviewPacer()
        self.assertTrue(policy.should_probe(0))
        self.assertFalse(policy.should_probe(100))
        self.assertTrue(policy.should_probe(250))

    def test_invalid_preview_pacer_arguments_rejected(self):
        for x in (True, 0, 800, 10, 30.2):
            with self.subTest(interval=x), self.assertRaises(ValueError):
                PreviewPacer(paint_interval_ms=x)
        with self.assertRaises(ValueError):
            PreviewPacer(enabled="false")

    def test_non_windows_native_probe_never_opens_other_windows(self):
        with patch("satou.control.gesture_preview_pacing_g194.sys.platform",
                   "linux"):
            self.assertFalse(preview_is_minimized("private title"))

    def test_frame_metrics_are_bounded_no_image_or_cursor_content(self):
        p = FramePerformance()
        for frame in range(1, 40):
            p.record(frame * 40, 11.4, 7.2)
        self.assertGreater(p.fps, 20)
        self.assertLess(p.fps, 30)
        summary = p.status("shown")
        self.assertIn("mode=shown", summary)
        self.assertIn("fps=25", summary)
        self.assertNotIn("private", summary)

    def test_frame_metrics_invalid_samples_do_not_poison_state(self):
        p = FramePerformance()
        p.record(-1, 1, 1)
        p.record(0, -1, 1)
        self.assertIsNone(p.last_ms)
        p.record(100, 2, 3)
        p.record(140, 2, 3)
        self.assertEqual(p.last_ms, 140)
        self.assertIn("mode=hidden", p.status("untrusted"))


class G194FrameAwareSmoothingTests(unittest.TestCase):
    def test_sparse_frames_increase_alpha_not_move_jitter(self):
        slow_cursor, fast_cursor = TestCursor(), TestCursor()
        slow = ThreeGestureGate(slow_cursor.bounds(), slow_cursor,
                                speed="balanced", tuning=GestureTuning())
        fast = ThreeGestureGate(fast_cursor.bounds(), fast_cursor,
                                speed="balanced", tuning=GestureTuning())
        slow._move((.5, .5), 0, palm_mode=True)
        fast._move((.5, .5), 0, palm_mode=True)
        self.assertIsNone(slow._move((.52, .5), 33, palm_mode=True))
        self.assertIsNone(fast._move((.52, .5), 100, palm_mode=True))
        self.assertGreater(fast_cursor.xy[0], slow_cursor.xy[0])
        self.assertEqual(fast_cursor.xy[1], slow_cursor.xy[1])
        self.assertFalse(slow.finished)
        self.assertFalse(fast.finished)

    def test_smoothing_integrator_resets_when_pose_changes(self):
        cursor = TestCursor()
        gate = ThreeGestureGate(cursor.bounds(), cursor,
                                speed="balanced", tuning=GestureTuning())
        gate._move((.5, .5), 0)
        gate._move((.53, .5), 90)
        self.assertIsNotNone(gate.last_motion_sample_ts)
        gate._reset_motion()
        self.assertIsNone(gate.last_motion_sample_ts)

    def test_preview_hidden_mock_runtime_keeps_input_loop_separate(self):
        import test_c16_g14_three_gesture_desktop as fake
        from test_c16_gesture_g6_3b_camera_cursor_bridge import Monotonic
        fixture = fake.G14MockRuntimeTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        class StopSoon:
            def __init__(self):
                self.count = 0
            def is_set(self):
                self.count += 1
                return self.count >= 75
        stopping = StopSoon()
        result = run_g14(
            control=fixture.owner, lease=fixture.lease, approved=True,
            speed="balanced", tuning=GestureTuning(preview_enabled=False),
            cv2_module=fixture.cv, mp_module=fixture.mp,
            cursor_factory=lambda: fixture.cursor, clock=Monotonic(),
            model_path=fixture.model, stop_requested=stopping)
        self.assertEqual(result.reason, "operator_stop")
        self.assertEqual(fixture.cv.windows, 0)
        self.assertTrue(fixture.cv.capture.released)


if __name__ == "__main__":
    unittest.main()
