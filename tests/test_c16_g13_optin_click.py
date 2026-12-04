"""G13 one-shot left click: FAKE cursor + FAKE webcam ONLY.

No real Win32, camera, input injection, file capture or cloud. Validate
the exact G13 consent and that legacy G11 stays move-only.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import (
    ControlMode, ExclusiveControl,
)
from satou.control.gesture_click_gate_g13 import (
    PinchClickGate, MAX_SESSION_CLICKS,
)
from satou.control.gesture_finger_move_gate_g6_3b import (
    FingerMoveGate, EXTENDED_F12_LIMITS,
)
from satou.control.gesture_intent_g6 import GesturePreview
from satou.control.gesture_pointer_mapping_g6_2 import PixelPreview
from satou.control.gesture_finger_cursor_g6_3b import (
    APPROVAL, EXTENDED_APPROVAL, CLICK_APPROVAL,
    FingerSessionResult, FingerWindowsCursor, main, run_finger_session,
)
from test_c16_gesture_g6_3b_camera_cursor_bridge import (
    FakeMP, FakeCursor, Monotonic, hand,
)
from test_c16_g12_cvzone_finger_preview import PreviewCV


class ClickCursor(FakeCursor):
    def __init__(self):
        super().__init__()
        self.left_clicks = 0
        self.fail_click = False
        self.at_click = []

    def click_left(self):
        if self.fail_click:
            return False
        self.left_clicks += 1
        self.at_click.append(self.xy)
        return True


class PurePinchClickTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.cursor = ClickCursor()
        self.motion = FingerMoveGate(
            self.cursor.bounds(), self.cursor.position(),
            limits=EXTENDED_F12_LIMITS)
        self.clicker = PinchClickGate()

    def step(self, timestamp, event):
        # Motion always checks lease / physical input first.
        self.motion.evaluate(
            PixelPreview("paused", "gesture_not_open"), timestamp,
            cursor=self.cursor, owner=self.owner, lease=self.lease)
        return self.clicker.observe(
            event, timestamp, cursor=self.cursor, motion=self.motion,
            control=self.owner, lease=self.lease)

    def seed_move(self):
        self.motion.evaluate(
            PixelPreview("pointer_preview", "mapped", 800, 500), 10,
            cursor=self.cursor, owner=self.owner, lease=self.lease)
        self.motion.evaluate(
            PixelPreview("pointer_preview", "mapped", 820, 500), 50,
            cursor=self.cursor, owner=self.owner, lease=self.lease)
        self.assertGreater(self.motion.moves, 0)

    def ready(self, start=100):
        self.step(start, GesturePreview("move_preview", "open"))
        return self.step(start+400, GesturePreview("move_preview", "open"))

    def pinch(self, start=600, duration=550):
        self.step(start, GesturePreview("hold_preview", "pinch_start"))
        self.step(start+250, GesturePreview("hold_preview", "pinch_pending"))
        return self.step(
            start+duration, GesturePreview("click_preview", "pinch_confirmed"))

    def test_one_steady_pinch_generates_exactly_one_click(self):
        self.seed_move()
        self.assertEqual(self.ready().state, "armed")
        outcome = self.pinch()
        self.assertEqual(outcome.state, "clicked")
        self.assertEqual(self.cursor.left_clicks, 1)
        self.assertEqual(self.clicker.clicks, 1)
        self.assertEqual(self.cursor.at_click[0], self.motion.expected)

    def test_pinch_without_prior_open_dwell_never_clicks(self):
        self.seed_move()
        self.step(100, GesturePreview("move_preview", "open"))
        self.assertNotEqual(self.pinch(start=120).state, "clicked")
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_prearm_dwell_alone_never_clicks(self):
        self.seed_move()
        self.ready()
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_short_pinch_is_rejected(self):
        self.seed_move()
        self.ready()
        self.assertNotEqual(self.pinch(duration=300).state, "clicked")
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_pinch_requires_actual_prior_cursor_move(self):
        self.ready()
        self.assertEqual(self.pinch().reason, "click_evidence_rejected")
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_release_required_before_second_click(self):
        self.seed_move()
        self.ready()
        self.pinch()
        self.assertEqual(
            self.step(1200, GesturePreview("click_preview",
                                           "pinch_confirmed")).state,
            "paused")
        self.assertEqual(self.cursor.left_clicks, 1)

    def test_cooldown_rejects_fast_second_pinch(self):
        self.seed_move()
        self.ready()
        self.pinch()
        self.ready(start=1250)
        self.assertEqual(self.pinch(start=1800).reason,
                         "click_evidence_rejected")
        self.assertEqual(self.cursor.left_clicks, 1)

    def test_new_open_dwell_after_cooldown_allows_second_click(self):
        self.seed_move()
        self.ready()
        self.pinch()
        # Maintain continuous observations; a >500ms frame gap correctly
        # disarms the click gate and cannot count as stable open dwell.
        self.ready(start=1500)
        self.assertEqual(self.pinch(start=2200).state, "clicked")
        self.assertEqual(self.cursor.left_clicks, 2)

    def test_f12_stops_before_click(self):
        self.seed_move()
        self.ready()
        self.cursor.f12 = True
        self.assertEqual(self.pinch().state, "stopped")
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_physical_mouse_button_stops_before_click(self):
        self.seed_move()
        self.ready()
        self.cursor.button_down = True
        self.assertEqual(self.pinch().state, "stopped")
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_manual_pointer_takeover_stops_before_click(self):
        self.seed_move()
        self.ready()
        self.cursor.xy = (900, 800)
        self.assertEqual(self.pinch().state, "stopped")
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_tracking_loss_requires_new_full_open_dwell(self):
        self.seed_move()
        self.ready()
        self.step(550, GesturePreview("paused", "no_hand"))
        self.assertNotEqual(self.pinch().state, "clicked")
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_long_tracking_gap_resets_state(self):
        self.seed_move()
        self.ready()
        self.step(1100, GesturePreview("hold_preview", "pinch_start"))
        self.assertEqual(self.cursor.left_clicks, 0)
        self.assertFalse(self.clicker.armed)

    def test_max_five_clicks_never_six(self):
        self.seed_move()
        self.clicker.clicks = MAX_SESSION_CLICKS
        self.assertEqual(self.ready().reason, "click_cap_reached")
        self.assertEqual(self.pinch().reason, "click_cap_reached")
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_backend_failure_stops_no_retries(self):
        self.seed_move()
        self.ready()
        self.cursor.fail_click = True
        self.assertEqual(self.pinch().reason, "left_click_failed")
        self.assertEqual(self.cursor.left_clicks, 0)
        self.assertTrue(self.clicker.finished)

    def test_lease_revoke_fails_closed(self):
        self.seed_move()
        self.ready()
        self.owner.fail_closed()
        with self.assertRaises(PermissionError):
            self.step(600, GesturePreview("hold_preview", "pinch_start"))
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_click_preview_alone_without_gate_is_not_action(self):
        self.assertEqual(self.cursor.left_clicks, 0)
        self.assertEqual(self.clicker.clicks, 0)


class G13CameraBridgeTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.model = Path(tmp.name) / "hand_landmarker.task"
        self.model.write_bytes(b"x" * 100001)
        self.cursor = ClickCursor()
        self.cv = PreviewCV()
        self.cv.escape_at = 27
        self.mp = FakeMP(
            [[hand(0.67 + .015 * (i % 8))] for i in range(10)]
            + [[hand(pinch=True)] for _ in range(12)]
            + [[hand(0.80)] for _ in range(12)])

    def run_session(self, click_enabled=True):
        return run_finger_session(
            control=self.owner, lease=self.lease, approved=True,
            model_path=self.model, cv2_module=self.cv, mp_module=self.mp,
            cursor_factory=lambda: self.cursor, clock=Monotonic(step=.1),
            prearm_enabled=True, smooth_enabled=True,
            extended_enabled=True, finger_overlay_enabled=True,
            click_enabled=click_enabled)

    def test_optin_click_emits_once_with_live_mock_camera(self):
        result = self.run_session()
        self.assertEqual(result.reason, "user_stop")
        self.assertGreater(result.moves, 0)
        self.assertEqual(result.clicks, 1)
        self.assertEqual(self.cursor.left_clicks, 1)
        self.assertTrue(self.cv.capture.released)

    def test_legacy_g11_mode_keeps_all_physical_clicks_off(self):
        result = self.run_session(click_enabled=False)
        self.assertEqual(result.clicks, 0)
        self.assertEqual(self.cursor.left_clicks, 0)

    def test_click_mode_without_g11_prearm_denied_before_camera(self):
        result = run_finger_session(
            control=self.owner, lease=self.lease, approved=True,
            model_path=self.model, cv2_module=self.cv, mp_module=self.mp,
            prearm_enabled=False, smooth_enabled=True,
            extended_enabled=True, finger_overlay_enabled=True,
            click_enabled=True)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.cv.created, 0)

    def test_click_mode_without_overlay_denied_before_camera(self):
        result = run_finger_session(
            control=self.owner, lease=self.lease, approved=True,
            model_path=self.model, cv2_module=self.cv, mp_module=self.mp,
            prearm_enabled=True, smooth_enabled=True,
            extended_enabled=True, finger_overlay_enabled=False,
            click_enabled=True)
        self.assertEqual(result.reason, "invalid_click_mode")
        self.assertEqual(self.cv.created, 0)

    def test_nonbool_click_mode_denied_before_camera(self):
        result = run_finger_session(
            control=self.owner, lease=self.lease, approved=True,
            model_path=self.model, cv2_module=self.cv, mp_module=self.mp,
            prearm_enabled=True, smooth_enabled=True,
            extended_enabled=True, finger_overlay_enabled=True,
            click_enabled="yes")
        self.assertEqual(result.reason, "invalid_click_mode")
        self.assertEqual(self.cv.created, 0)


class G13CliTests(unittest.TestCase):
    FLAG = ["--finger-move-prearm-smooth-status-f12-click-g13"]

    def test_g13_requires_new_exact_consent(self):
        for legacy in (APPROVAL, EXTENDED_APPROVAL, "no"):
            with self.subTest(answer=legacy), \
                 patch("builtins.input", return_value=legacy), \
                 patch("satou.control.gesture_finger_cursor_g6_3b.run_with_input_lock") as lock, \
                 redirect_stdout(io.StringIO()):
                self.assertEqual(main(self.FLAG), 1)
            lock.assert_not_called()

    def test_explicit_g13_consent_enables_isolated_click(self):
        observed = FingerSessionResult("stopped", "emergency_f12",
                                       clicks=1)
        with patch("builtins.input", return_value=CLICK_APPROVAL), \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_with_input_lock",
                   side_effect=lambda fn: fn()) as lock, \
             patch("satou.control.gesture_finger_cursor_g6_3b.run_finger_session",
                   return_value=observed) as runner, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(self.FLAG), 0)
        self.assertEqual(lock.call_count, 1)
        self.assertIs(runner.call_args.kwargs["click_enabled"], True)
        self.assertIs(runner.call_args.kwargs["finger_overlay_enabled"], True)
        self.assertIs(runner.call_args.kwargs["extended_enabled"], True)

    def test_unknown_click_option_does_not_prompt(self):
        with patch("builtins.input",
                   side_effect=AssertionError("no prompt")), \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(self.FLAG + ["--drag"]), 2)


class SyntheticWin32SendInputTests(unittest.TestCase):
    """Exercise the native call packing with a Python stub (NOT OS user32)."""

    class FakeSendInput:
        def __init__(self, returns):
            self.returns = list(returns)
            self.calls = []

        def __call__(self, n, events, size):
            flags = ([events[i].mi.dwFlags for i in range(n)]
                     if n == 2 else [])
            self.calls.append((n, flags, size))
            return self.returns.pop(0)

    def cursor(self, fake):
        class API:
            pass
        api = API()
        api.SendInput = fake
        cursor = object.__new__(FingerWindowsCursor)
        cursor._api = api
        return cursor

    def test_win32_packet_has_exact_one_down_one_up(self):
        sender = self.FakeSendInput([2])
        self.assertTrue(self.cursor(sender).click_left())
        self.assertEqual(len(sender.calls), 1)
        self.assertEqual(sender.calls[0][0:2], (2, [0x0002, 0x0004]))
        self.assertGreater(sender.calls[0][2], 0)

    def test_partial_injection_attempts_release_only(self):
        sender = self.FakeSendInput([1, 1])
        self.assertFalse(self.cursor(sender).click_left())
        self.assertEqual([call[0] for call in sender.calls], [2, 1])

    def test_no_injected_click_on_zero_delivery(self):
        sender = self.FakeSendInput([0, 1])
        self.assertFalse(self.cursor(sender).click_left())
        self.assertEqual([call[0] for call in sender.calls], [2, 1])


if __name__ == "__main__":
    unittest.main()
