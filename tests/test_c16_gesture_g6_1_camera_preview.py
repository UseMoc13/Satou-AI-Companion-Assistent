"""G6.1 privacy and device lifecycle; ALL tests use fake camera and model."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.control.exclusive_modes_c16 import (
    ControlMode, ExclusiveControl,
)
from satou.control.gesture_camera_g6_1 import (
    CameraResult, _hand_points, _model_ready, preview_local_camera, main,
    MODEL_RELATIVE, WINDOW_TITLE,
)
from satou.control.gesture_intent_g6 import NormalizedPoint


def normalized_hand(*, pinch: bool) -> list[SimpleNamespace]:
    points = [SimpleNamespace(x=0.5, y=0.5) for _ in range(21)]
    points[9] = SimpleNamespace(x=0.5, y=0.75)
    points[4] = SimpleNamespace(x=0.5, y=0.4)
    points[8] = SimpleNamespace(x=0.52 if pinch else 0.69, y=0.4)
    return points


class DummyFrame:
    shape = (480, 640, 3)


class FakeCapture:
    def __init__(self):
        self.released = False
        self.open = True
        self.reads = 0
        self.fail_reads = False

    def isOpened(self):
        return self.open

    def read(self):
        self.reads += 1
        return (False, None) if self.fail_reads else (True, DummyFrame())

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
        self.calls = []
        self.destroyed = False
        self.frames_shown = 0
        self.close_window = False
        self.escape_on_frame = 3
        self.raise_in_imshow = False

    def VideoCapture(self, index, backend):
        self.calls.append(("camera", index, backend))
        return self.capture

    def flip(self, frame, axis):
        assert axis == 1
        return frame

    def cvtColor(self, frame, mode):
        assert mode == self.COLOR_BGR2RGB
        return frame

    def putText(self, frame, *args):
        pass

    def circle(self, frame, *args):
        pass

    def imshow(self, title, frame):
        assert title == WINDOW_TITLE
        if self.raise_in_imshow:
            raise ValueError("PRIVATE STACK")
        self.frames_shown += 1

    def waitKey(self, delay):
        return 27 if self.frames_shown >= self.escape_on_frame else -1

    def getWindowProperty(self, title, field):
        assert title == WINDOW_TITLE
        return 0 if self.close_window else 1

    def destroyWindow(self, title):
        assert title == WINDOW_TITLE
        self.destroyed = True


class FakeTracker:
    def __init__(self, frames):
        self.frames = frames
        self.timestamps = []
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.closed = True

    def detect_for_video(self, image, timestamp_ms):
        self.timestamps.append(timestamp_ms)
        if self.frames:
            return SimpleNamespace(hand_landmarks=self.frames.pop(0))
        return SimpleNamespace(hand_landmarks=[])


class FakeMP:
    ImageFormat = SimpleNamespace(SRGB=1)

    def __init__(self, hand_frames=None):
        self.tracker = FakeTracker(list(hand_frames or []))
        self.created_options = None

        def make_landmarker_options(**kwargs):
            self.created_options = kwargs
            return kwargs

        self.tasks = SimpleNamespace(
            BaseOptions=lambda **kwargs: kwargs,
            vision=SimpleNamespace(
                RunningMode=SimpleNamespace(VIDEO="VIDEO"),
                HandLandmarkerOptions=make_landmarker_options,
                HandLandmarker=SimpleNamespace(
                    create_from_options=lambda opts: self.tracker,
                ),
            ),
        )

    def Image(self, *, image_format, data):
        assert image_format == self.ImageFormat.SRGB
        return SimpleNamespace(data=data)


class AdvancingClock:
    def __init__(self, step=0.10):
        self.current = -step
        self.step = step

    def __call__(self):
        self.current += self.step
        return self.current


class CameraPreviewTests(unittest.TestCase):
    def setUp(self):
        self.control = ExclusiveControl()
        self.control.request(ControlMode.GESTURE)
        self.lease = self.control.acknowledge_started(ControlMode.GESTURE)
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.model = Path(self.temp.name) / "hand_landmarker.task"
        self.model.write_bytes(b"x" * 100_001)
        self.cv2 = FakeCV()
        self.mp = FakeMP([[normalized_hand(pinch=False)],
                          [normalized_hand(pinch=True)],
                          [normalized_hand(pinch=True)]])

    def run_case(self, *, approved=True, clock=None):
        return preview_local_camera(
            control=self.control, lease=self.lease,
            approved=approved, model_path=self.model,
            cv2_module=self.cv2, mp_module=self.mp,
            clock=clock or AdvancingClock())

    def test_default_requires_explicit_consent_before_camera(self):
        result = self.run_case(approved=False)
        self.assertEqual(result.reason, "explicit_approval_required")
        self.assertEqual(self.cv2.calls, [])

    def test_privacy_no_dependencies_loaded_without_consent(self):
        with patch("satou.control.gesture_camera_g6_1.importlib.import_module",
                   side_effect=AssertionError("import attempted")):
            result = preview_local_camera(
                control=self.control, lease=self.lease, approved=False,
                model_path=self.model)
        self.assertEqual(result.reason, "explicit_approval_required")

    def test_one_camera_preview_esc_cleanup_and_no_pc_actions(self):
        result = self.run_case()
        self.assertEqual(result.status, "stopped")
        self.assertEqual(result.reason, "user_stop")
        self.assertEqual(result.frames, 3)
        self.assertEqual(self.cv2.calls[0][1], 0)
        self.assertTrue(self.cv2.capture.released)
        self.assertTrue(self.cv2.destroyed)
        self.assertTrue(self.mp.tracker.closed)
        self.assertEqual(self.mp.created_options["num_hands"], 2)
        self.assertEqual(self.mp.created_options["running_mode"], "VIDEO")
        self.assertEqual(self.mp.tracker.timestamps, sorted(set(self.mp.tracker.timestamps)))

    def test_preview_only_never_injects_clicks(self):
        self.cv2.escape_on_frame = 4
        result = self.run_case()
        self.assertEqual(result.status, "stopped")
        self.assertTrue(all(cmd[0] == "camera" for cmd in self.cv2.calls))
        self.assertFalse(hasattr(self.cv2, "click"))
        self.assertFalse(hasattr(self.cv2, "move_mouse"))

    def test_real_bridge_counts_pinch_preview_but_no_system_click(self):
        self.mp = FakeMP([[normalized_hand(pinch=False)],
                          [normalized_hand(pinch=True)],
                          [normalized_hand(pinch=True)],
                          [normalized_hand(pinch=True)]])
        self.cv2.escape_on_frame = 4
        result = self.run_case(clock=AdvancingClock(step=0.15))
        self.assertEqual(result.reason, "user_stop")
        self.assertEqual(result.frames, 4)
        self.assertEqual(result.click_previews, 1)
        self.assertTrue(self.cv2.capture.released)
        self.assertEqual([c[0] for c in self.cv2.calls], ["camera"])

    def test_camera_open_failure_releases_capture(self):
        self.cv2.capture.open = False
        result = self.run_case()
        self.assertEqual(result, CameraResult("blocked", "camera_unavailable"))
        self.assertTrue(self.cv2.capture.released)
        self.assertFalse(self.cv2.destroyed)

    def test_three_failed_reads_stop_and_cleanup(self):
        self.cv2.capture.fail_reads = True
        result = self.run_case()
        self.assertEqual(result.reason, "camera_read_failed")
        self.assertEqual(result.frames, 0)
        self.assertEqual(self.cv2.capture.reads, 3)
        self.assertTrue(self.cv2.capture.released)

    def test_preview_window_closed_stops(self):
        self.cv2.close_window = True
        result = self.run_case()
        self.assertEqual(result.reason, "window_closed")
        self.assertEqual(result.frames, 1)
        self.assertTrue(self.cv2.capture.released)

    def test_runtime_failure_is_sanitized_and_cleanup_runs(self):
        self.cv2.raise_in_imshow = True
        result = self.run_case()
        self.assertEqual(result.reason, "preview_runtime_failed")
        self.assertTrue(self.cv2.capture.released)
        self.assertNotIn("PRIVATE", repr(result))

    def test_frame_bound_stops_without_needing_escape(self):
        self.cv2.escape_on_frame = 10
        with patch("satou.control.gesture_camera_g6_1.MAX_FRAMES", 2):
            result = self.run_case()
        self.assertEqual(result.reason, "session_limit")
        self.assertEqual(result.frames, 2)

    def test_session_time_limit_before_read(self):
        result = self.run_case(clock=AdvancingClock(step=50))
        self.assertEqual(result.reason, "session_limit")
        self.assertEqual(result.frames, 0)
        self.assertEqual(self.cv2.capture.reads, 0)

    def test_clock_backward_fails_closed(self):
        iterator = iter((10.0, 9.0))
        result = self.run_case(clock=lambda: next(iterator))
        self.assertEqual(result.reason, "clock_invalid")
        self.assertTrue(self.cv2.capture.released)

    def test_lease_revoked_before_open_prevents_camera(self):
        self.control.fail_closed()
        with self.assertRaises(PermissionError):
            self.run_case()
        self.assertEqual(self.cv2.calls, [])

    def test_active_pc_lease_cannot_open_camera(self):
        pc = ExclusiveControl()
        pc.request(ControlMode.PC)
        lease = pc.acknowledge_started(ControlMode.PC)
        with self.assertRaises(PermissionError):
            preview_local_camera(
                control=pc, lease=lease, approved=True,
                model_path=self.model, cv2_module=self.cv2, mp_module=self.mp)
        self.assertEqual(self.cv2.calls, [])

    def test_switch_rejects_future_camera_frames(self):
        class RevokingCV(FakeCV):
            def __init__(self, owner):
                super().__init__()
                self.owner = owner
            def waitKey(self, delay):
                self.owner.fail_closed()
                return -1
        self.cv2 = RevokingCV(self.control)
        result = self.run_case()
        self.assertEqual(result.reason, "lease_revoked")
        self.assertTrue(self.cv2.capture.released)

    def test_invalid_model_missing_and_no_camera(self):
        self.model.unlink()
        result = self.run_case()
        self.assertEqual(result.reason, "model_missing_or_invalid")
        self.assertEqual(self.cv2.calls, [])

    def test_model_size_rejected(self):
        self.model.write_bytes(b"x")
        self.assertFalse(_model_ready(self.model))
        self.assertEqual(self.run_case().reason, "model_missing_or_invalid")

    def test_model_symlink_rejected_if_supported(self):
        link = Path(self.temp.name) / "linked.task"
        try:
            link.symlink_to(self.model)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable")
        self.assertFalse(_model_ready(link))

    def test_wrong_model_suffix_rejected(self):
        renamed = self.model.with_suffix(".txt")
        self.model.rename(renamed)
        self.model = renamed
        self.assertEqual(self.run_case().reason, "model_missing_or_invalid")

    def test_model_dependency_import_failure_is_sanitized(self):
        with patch("satou.control.gesture_camera_g6_1.importlib.import_module",
                   side_effect=ImportError("PRIVATE PATH")):
            result = preview_local_camera(
                control=self.control, lease=self.lease, approved=True,
                model_path=self.model)
        self.assertEqual(result.reason, "dependencies_unavailable")
        self.assertEqual(self.cv2.calls, [])

    def test_malformed_landmarks_are_rejected_in_core(self):
        invalid = SimpleNamespace(hand_landmarks=[["not a point"]])
        pts = _hand_points(invalid)
        self.assertEqual(len(pts), 1)
        self.assertEqual(len(pts[0]), 1)

    def test_multiple_hands_pause_without_click(self):
        self.mp = FakeMP([[normalized_hand(pinch=False)] * 2,
                          [normalized_hand(pinch=True)]])
        self.cv2.escape_on_frame = 2
        result = self.run_case()
        self.assertEqual(result.click_previews, 0)
        self.assertEqual(result.status, "stopped")

    def test_no_hand_does_not_click(self):
        self.mp = FakeMP([[], [], []])
        result = self.run_case()
        self.assertEqual(result.click_previews, 0)

    def test_real_coordinate_validation_in_g6_remains_intact(self):
        from satou.control.gesture_intent_g6 import GestureIntentPreview
        engine = GestureIntentPreview()
        invalid = [NormalizedPoint(0.5, 0.5) for _ in range(20)]
        self.assertEqual(engine.evaluate([invalid], 1,
            control=self.control, lease=self.lease).reason, "invalid_landmarks")

    def test_bad_cli_option_never_requests_consent(self):
        with patch("builtins.input", side_effect=AssertionError("prompt")):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main([]), 2)
                self.assertEqual(main(["--camera-preview", "--mouse"]), 2)

    def test_refused_cli_consent_keeps_camera_closed(self):
        with patch("builtins.input", return_value="NO"):
            with patch("satou.control.gesture_camera_g6_1.preview_local_camera") as call:
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(["--camera-preview"]), 1)
                call.assert_not_called()

    def test_correct_cli_consent_calls_preview_once(self):
        with patch("builtins.input", return_value="AKTIFKAN KAMERA G6.1"):
            with patch("satou.control.gesture_camera_g6_1.preview_local_camera",
                       return_value=CameraResult("stopped", "user_stop", 3, 0)) as call:
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(["--camera-preview"]), 0)
                call.assert_called_once()

    def test_default_model_location_is_fixed_relative_path(self):
        self.assertEqual(MODEL_RELATIVE.as_posix(),
                         "workspace/models/hand_landmarker.task")

    def test_non_boolean_approval_not_sufficient(self):
        result = preview_local_camera(
            control=self.control, lease=self.lease,
            approved="True", model_path=self.model,
            cv2_module=self.cv2, mp_module=self.mp)
        self.assertEqual(result.reason, "explicit_approval_required")

    def test_core_module_import_has_no_device_runtime_deps(self):
        from satou.control import gesture_intent_g6
        self.assertFalse(hasattr(gesture_intent_g6, "cv2"))
        self.assertFalse(hasattr(gesture_intent_g6, "mp"))


if __name__ == "__main__":
    unittest.main()
