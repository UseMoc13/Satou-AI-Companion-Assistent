"""C16 G6.3B integration mocks: NO real camera, cursor or cloud."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import ControlMode, ExclusiveControl
from satou.control.gesture_pointer_mapping_g6_2 import ScreenRect
from satou.control.gesture_finger_cursor_g6_3b import (
    APPROVAL, FingerSessionResult, run_finger_session, main, WINDOW_TITLE,
)


def hand(x=0.69, pinch=False):
    pts = [SimpleNamespace(x=0.5, y=0.5) for _ in range(21)]
    pts[9] = SimpleNamespace(x=0.5, y=0.75)
    pts[4] = SimpleNamespace(x=0.5, y=0.4)
    pts[8] = SimpleNamespace(x=(0.52 if pinch else x), y=0.4)
    return pts


def small_palm_hand(x=0.69):
    """21 visible landmarks but insufficient normalized wrist-MCP separation."""
    points = hand(x)
    points[9] = SimpleNamespace(x=0.5, y=0.51)
    return points


class FakeFrame:
    shape = (480, 640, 3)


class FakeCapture:
    def __init__(self):
        self.released = False
        self.reads = 0
        self.is_open = True
        self.fail = False

    def isOpened(self):
        return self.is_open

    def read(self):
        self.reads += 1
        return (False, None) if self.fail else (True, FakeFrame())

    def release(self):
        self.released = True


class FakeCV:
    CAP_DSHOW = 700
    CAP_ANY = 0
    COLOR_BGR2RGB = 4
    FONT_HERSHEY_SIMPLEX = 1
    WND_PROP_VISIBLE = 3

    def __init__(self):
        self.capture = FakeCapture()
        self.windows = 0
        self.closed = False
        self.escape_at = 4
        self.window_closed = False
        self.preview_raises = False
        self.created = 0

    def VideoCapture(self, index, backend):
        self.created += 1
        assert index == 0
        return self.capture

    def flip(self, frame, axis):
        assert axis == 1
        return frame

    def cvtColor(self, frame, mode):
        assert mode == self.COLOR_BGR2RGB
        return frame

    def putText(self, frame, *args):
        pass

    def line(self, frame, start, end, color, thickness):
        pass  # G12.3 mock preview only; never alters real camera input.

    def circle(self, frame, center, radius, color, thickness):
        pass  # G12.3 mock preview only; never alters Windows cursor.

    def imshow(self, title, frame):
        assert title == WINDOW_TITLE
        if self.preview_raises:
            raise RuntimeError("PRIVATE CAPTURE ERROR")
        self.windows += 1

    def waitKey(self, delay):
        return 27 if self.windows >= self.escape_at else -1

    def getWindowProperty(self, title, field):
        return 0 if self.window_closed else 1

    def destroyWindow(self, title):
        assert title == WINDOW_TITLE
        self.closed = True


class FakeTracker:
    def __init__(self, hands):
        self.frames = list(hands)
        self.closed = False
        self.timestamps = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.closed = True

    def detect_for_video(self, pic, ts):
        self.timestamps.append(ts)
        nxt = self.frames.pop(0) if self.frames else []
        return SimpleNamespace(hand_landmarks=nxt)


class FakeMP:
    ImageFormat = SimpleNamespace(SRGB=1)

    def __init__(self, hand_frames):
        self.tracker = FakeTracker(hand_frames)
        self.options = None

        def opts(**kw):
            self.options = kw
            return kw
        self.tasks = SimpleNamespace(
            BaseOptions=lambda **kw: kw,
            vision=SimpleNamespace(
                HandLandmarkerOptions=opts,
                RunningMode=SimpleNamespace(VIDEO="VIDEO"),
                HandLandmarker=SimpleNamespace(
                    create_from_options=lambda options: self.tracker,
                ),
            ),
        )

    def Image(self, *, image_format, data):
        assert image_format == 1
        return SimpleNamespace(data=data)


class FakeCursor:
    def __init__(self):
        self.rect = ScreenRect(0, 0, 1920, 1080)
        self.xy = (500, 400)
        self.moves = []
        self.f12 = False
        self.button_down = False
        self.manual_takeover_after = None
        self.read_count = 0

    def bounds(self):
        return self.rect

    def position(self):
        self.read_count += 1
        if self.manual_takeover_after == self.read_count:
            self.xy = (700, 600)
        return self.xy

    def f12_pressed(self):
        return self.f12

    def buttons_pressed(self):
        return self.button_down

    def move(self, x, y):
        self.moves.append((x, y))
        self.xy = (x, y)
        return True


class Monotonic:
    def __init__(self, step=0.10):
        self.value = -step
        self.step = step

    def __call__(self):
        self.value += self.step
        return self.value


class FingerCameraBridgeTests(unittest.TestCase):
    def setUp(self):
        self.owner = ExclusiveControl()
        self.owner.request(ControlMode.GESTURE)
        self.lease = self.owner.acknowledge_started(ControlMode.GESTURE)
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.model = Path(self.temp.name) / "hand_landmarker.task"
        self.model.write_bytes(b"x" * 100001)
        self.cv = FakeCV()
        self.mp = FakeMP([[hand(0.68)], [hand(0.78)],
                          [hand(0.89)], [hand(0.95)]])
        self.cursor = FakeCursor()

    def run_bridge(self, approved=True, clock=None):
        return run_finger_session(
            control=self.owner, lease=self.lease,
            approved=approved, model_path=self.model,
            cv2_module=self.cv, mp_module=self.mp,
            cursor_factory=lambda: self.cursor,
            clock=clock or Monotonic())

    def test_declined_approval_does_not_open_camera_or_cursor(self):
        out = self.run_bridge(approved=False)
        self.assertEqual(out.reason, "explicit_approval_required")
        self.assertEqual(self.cv.created, 0)
        self.assertEqual(self.cursor.moves, [])

    def test_valid_open_hand_frames_move_only_bounded_pixels(self):
        result = self.run_bridge()
        self.assertEqual(result.reason, "user_stop")
        self.assertGreater(result.moves, 0)
        self.assertEqual(result.moves, len(self.cursor.moves))
        self.assertTrue(all(abs(x-500) <= 120 and abs(y-400) <= 120
                            for x,y in self.cursor.moves))
        self.assertTrue(self.cv.capture.released)
        self.assertTrue(self.mp.tracker.closed)
        self.assertTrue(self.cv.closed)
        self.assertEqual(self.mp.options["running_mode"], "VIDEO")
        self.assertEqual(self.mp.options["num_hands"], 2)

    def test_first_open_frame_does_not_teleport_cursor(self):
        self.cv.escape_at = 1
        result = self.run_bridge()
        self.assertEqual(result.moves, 0)
        self.assertEqual(self.cursor.xy, (500,400))

    def test_pinch_motion_does_not_inject_cursor_or_click(self):
        self.mp = FakeMP([[hand(0.69)], [hand(pinch=True)],
                          [hand(pinch=True)], [hand(pinch=True)]])
        result = self.run_bridge()
        self.assertEqual(result.moves, 0)
        self.assertEqual(self.cursor.moves, [])

    def test_no_hand_first_four_frames_does_not_close_preview(self):
        self.mp = FakeMP([[], [], [], []])
        self.cv.escape_at = 4
        result = self.run_bridge()
        self.assertEqual(result.reason, "user_stop")
        self.assertEqual(result.frames, 4)
        self.assertEqual(result.moves, 0)
        self.assertTrue(self.cv.capture.released)

    def test_no_hand_eventually_times_out_after_startup_grace(self):
        self.mp = FakeMP([[]] * 60)
        self.cv.escape_at = 999
        result = self.run_bridge()
        self.assertEqual(result.reason, "hand_not_found")
        self.assertGreaterEqual(result.frames, 35)
        self.assertEqual(result.moves, 0)
        self.assertEqual(result.detected_hand_frames, 0)
        self.assertEqual(result.open_hand_frames, 0)
        self.assertTrue(self.cv.capture.released)

    def test_hand_can_arrive_after_six_empty_camera_frames_and_move(self):
        self.mp = FakeMP([[]] * 6 + [
            [hand(0.68)], [hand(0.78)], [hand(0.89)], [hand(0.95)]])
        self.cv.escape_at = 10
        result = self.run_bridge()
        self.assertEqual(result.reason, "user_stop")
        self.assertEqual(result.frames, 10)
        self.assertGreater(result.moves, 0)
        self.assertEqual(result.detected_hand_frames, 4)
        self.assertEqual(result.open_hand_frames, 4)
        self.assertTrue(self.cv.capture.released)

    def test_reacquisition_before_timeout_resets_anchor_without_jumping(self):
        self.mp = FakeMP([
            [hand(0.69)], [], [], [], [], [hand(0.69)], [hand(0.82)]])
        self.cv.escape_at = 7
        result = self.run_bridge()
        self.assertEqual(result.reason, "user_stop")
        self.assertEqual(result.frames, 7)
        self.assertEqual(result.detected_hand_frames, 3)
        self.assertEqual(result.moves, 1)
        self.assertTrue(all(abs(x - 500) <= 120
                            for x, y in self.cursor.moves))

    def test_post_acquisition_tracking_loss_times_out_after_recovery_grace(self):
        self.mp = FakeMP([[hand(0.69)]] + [[]] * 25)
        self.cv.escape_at = 999
        result = self.run_bridge()
        self.assertEqual(result.reason, "tracking_lost")
        self.assertGreaterEqual(result.frames, 12)
        self.assertEqual(result.detected_hand_frames, 1)
        self.assertEqual(result.moves, 0)
        self.assertTrue(self.cv.capture.released)

    def test_f12_stops_even_while_waiting_for_first_hand(self):
        self.mp = FakeMP([[]] * 40)
        self.cv.escape_at = 999
        self.cv.waitKey = lambda ms: (setattr(self.cursor, "f12", True) or -1)
        result = self.run_bridge()
        self.assertEqual(result.reason, "emergency_f12")
        self.assertEqual(result.frames, 1)
        self.assertEqual(result.moves, 0)
        self.assertTrue(self.cv.capture.released)

    def test_mouse_takeover_during_initial_acquisition_stops_safely(self):
        self.mp = FakeMP([[]] * 40)
        self.cv.escape_at = 999
        self.cursor.manual_takeover_after = 3
        result = self.run_bridge()
        self.assertEqual(result.reason, "manual_pointer_takeover")
        self.assertEqual(result.moves, 0)
        self.assertTrue(self.cv.capture.released)

    def test_small_palm_geometry_is_not_misclassified_as_tracking_loss(self):
        self.mp = FakeMP([[small_palm_hand()]] * 20)
        self.cv.escape_at = 20
        result = self.run_bridge()
        self.assertEqual(result.reason, "user_stop")
        self.assertEqual(result.frames, 20)
        self.assertEqual(result.detected_hand_frames, 20)
        self.assertEqual(result.unreliable_hand_frames, 20)
        self.assertEqual(result.open_hand_frames, 0)
        self.assertEqual(result.no_hand_frames, 0)
        self.assertEqual(result.moves, 0)
        self.assertTrue(self.cv.capture.released)

    def test_recovery_from_small_palm_never_teleports_cursor(self):
        # Keep the recovered fingertip *inside* the calibrated active
        # camera range (0.12..0.88). Previously .88 and .90 both
        # mapped to the same right screen edge, so no movement was valid.
        self.mp = FakeMP([[hand(0.69)]] * 2
                         + [[small_palm_hand()]] * 17
                         + [[hand(0.68)], [hand(0.78)]])
        self.cv.escape_at = 21
        result = self.run_bridge()
        self.assertEqual(result.reason, "user_stop")
        self.assertEqual(result.frames, 21)
        self.assertEqual(result.unreliable_hand_frames, 17)
        self.assertEqual(result.open_hand_frames, 4)
        self.assertEqual(result.moves, 1)
        self.assertLessEqual(abs(self.cursor.moves[0][0] - 500), 12)

    def test_recovered_hand_at_clipped_screen_edge_stays_stationary(self):
        # No artificial movement should be injected when two distinct
        # camera points both map to the same clipped desktop edge.
        self.mp = FakeMP([[hand(0.69)]] * 2
                         + [[small_palm_hand()]] * 17
                         + [[hand(0.88)], [hand(0.90)]])
        self.cv.escape_at = 21
        result = self.run_bridge()
        self.assertEqual(result.reason, "user_stop")
        self.assertEqual(result.unreliable_hand_frames, 17)
        self.assertEqual(result.open_hand_frames, 4)
        self.assertEqual(result.moves, 0)
        self.assertEqual(self.cursor.moves, [])
        self.assertTrue(self.cv.capture.released)

    def test_true_no_hand_still_has_bounded_timeout_and_counter(self):
        self.mp = FakeMP([[]] * 60)
        self.cv.escape_at = 999
        result = self.run_bridge()
        self.assertEqual(result.reason, "hand_not_found")
        self.assertEqual(result.moves, 0)
        self.assertEqual(result.detected_hand_frames, 0)
        self.assertEqual(result.unreliable_hand_frames, 0)
        self.assertGreater(result.no_hand_frames, 30)

    def test_unreliable_hand_then_true_loss_keeps_reacquisition_stop(self):
        self.mp = FakeMP([[small_palm_hand()]]
                         + [[]] * 30)
        self.cv.escape_at = 999
        result = self.run_bridge()
        self.assertEqual(result.reason, "tracking_lost")
        self.assertEqual(result.unreliable_hand_frames, 1)
        self.assertGreater(result.no_hand_frames, 10)
        self.assertEqual(result.moves, 0)

    def test_F12_stops_when_hand_visible_but_geometry_unreliable(self):
        self.mp = FakeMP([[small_palm_hand()]] * 40)
        self.cv.escape_at = 999
        self.cv.waitKey = lambda ms: (setattr(self.cursor, "f12", True) or -1)
        result = self.run_bridge()
        self.assertEqual(result.reason, "emergency_f12")
        self.assertEqual(result.moves, 0)
        self.assertTrue(self.cv.capture.released)

    def test_non_open_pinch_stays_stationary_and_no_false_loss(self):
        self.mp = FakeMP([[hand(pinch=True)]] * 22)
        self.cv.escape_at = 22
        result = self.run_bridge()
        self.assertEqual(result.reason, "user_stop")
        self.assertEqual(result.frames, 22)
        self.assertEqual(result.unreliable_hand_frames, 0)
        self.assertEqual(result.moves, 0)

    def test_f12_before_camera_capture_stops_and_releases(self):
        self.cursor.f12 = True
        result = self.run_bridge()
        self.assertEqual(result.reason, "emergency_f12")
        self.assertEqual(self.cv.capture.reads, 0)
        self.assertTrue(self.cv.capture.released)

    def test_mouse_button_held_stops_before_camera_read(self):
        self.cursor.button_down = True
        result = self.run_bridge()
        self.assertEqual(result.reason, "mouse_button_held")
        self.assertEqual(self.cursor.moves, [])

    def test_manual_takeover_aborts_early(self):
        self.cursor.manual_takeover_after = 3
        result = self.run_bridge()
        self.assertEqual(result.reason, "manual_pointer_takeover")
        self.assertEqual(self.cursor.moves, [])
        self.assertEqual(self.cursor.xy, (700,600))

    def test_invalid_camera_open_releases_device(self):
        self.cv.capture.is_open = False
        result = self.run_bridge()
        self.assertEqual(result.reason, "camera_unavailable")
        self.assertTrue(self.cv.capture.released)

    def test_camera_read_failure_three_times(self):
        self.cv.capture.fail = True
        result = self.run_bridge()
        self.assertEqual(result.reason, "camera_read_failed")
        self.assertEqual(self.cv.capture.reads, 3)
        self.assertTrue(self.cv.capture.released)

    def test_missing_model_denied_before_camera(self):
        self.model.unlink()
        result = self.run_bridge()
        self.assertEqual(result.reason, "model_missing_or_invalid")
        self.assertEqual(self.cv.created, 0)

    def test_runtime_error_sanitized_and_releases(self):
        self.cv.preview_raises = True
        result = self.run_bridge()
        self.assertEqual(result.reason, "session_runtime_failed")
        self.assertTrue(self.cv.capture.released)
        self.assertNotIn("PRIVATE", repr(result))

    def test_window_close_stops_capture(self):
        self.cv.window_closed = True
        result = self.run_bridge()
        self.assertEqual(result.reason, "window_closed")
        self.assertTrue(self.cv.capture.released)

    def test_400_frame_cap_stops_even_when_video_clock_is_fast(self):
        self.mp = FakeMP([[]] * 401)
        self.cv.escape_at = 999
        result = self.run_bridge(clock=Monotonic(step=0.001))
        self.assertEqual(result.reason, "frame_limit")
        self.assertEqual(result.frames, 400)
        self.assertEqual(result.detected_hand_frames, 0)
        self.assertEqual(result.moves, 0)
        self.assertTrue(self.cv.capture.released)

    def test_session_time_cap_enforced(self):
        result = self.run_bridge(clock=Monotonic(step=20))
        self.assertEqual(result.reason, "session_limit")
        self.assertEqual(result.frames, 0)
        self.assertEqual(self.cursor.moves, [])

    def test_pc_mode_denied_before_camera(self):
        pc = ExclusiveControl()
        pc.request(ControlMode.PC)
        l = pc.acknowledge_started(ControlMode.PC)
        with self.assertRaises(PermissionError):
            run_finger_session(control=pc, lease=l, approved=True,
                               model_path=self.model, cv2_module=self.cv,
                               mp_module=self.mp, cursor_factory=lambda: self.cursor)
        self.assertEqual(self.cv.created, 0)

    def test_cli_unknown_args_never_request_consent(self):
        with patch("builtins.input", side_effect=AssertionError("prompt")):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main([]), 2)
                self.assertEqual(main(["--finger-move", "--click"]), 2)

    def test_cli_refused_consent_cannot_access_device(self):
        with patch("builtins.input", return_value=" IZINKAN KAMERA DAN KURSOR G6.3B"):
            with patch("satou.control.gesture_finger_cursor_g6_3b.run_finger_session") as f:
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(["--finger-move"]), 1)
                f.assert_not_called()

    def test_cli_exact_consent_invokes_one_session(self):
        with patch("builtins.input", return_value=APPROVAL):
            with patch("satou.control.gesture_finger_cursor_g6_3b.run_finger_session",
                       return_value=FingerSessionResult("stopped","user_stop", 4, 2)) as f:
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(["--finger-move"]), 0)
                self.assertEqual(f.call_count, 1)
                self.assertIs(f.call_args.kwargs["approved"], True)

    def test_no_click_in_backend_or_runner(self):
        from satou.control import gesture_finger_cursor_g6_3b as runner
        self.assertFalse(hasattr(runner, "mouse_down"))
        self.assertFalse(hasattr(runner, "click"))
        self.assertFalse(hasattr(runner, "SendInput"))
        self.assertFalse(hasattr(runner, "pyautogui"))


if __name__ == "__main__":
    unittest.main()
