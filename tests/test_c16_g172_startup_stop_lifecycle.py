"""G17.2 synthetic startup + STOP tests. No real camera, OS input or cloud.

The tests reuse G14 fake OpenCV/MediaPipe/cursor fixtures and exercise the
actual G15 child runtime's stage markers, early-STOP checks and cleanup.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import threading
import unittest
from unittest.mock import patch

from satou.control.gesture_runtime_g14 import G14Result, main, run_g14
from satou.control.gesture_tuning_g15 import CONSENT, GestureTuning
import test_c16_g14_three_gesture_desktop as mock_g14
from test_c16_gesture_g6_3b_camera_cursor_bridge import Monotonic
from test_c16_g15_capri_gesture_settings import params, _OpenConsentPipe


class G172StartupStopTests(unittest.TestCase):
    def fixture(self):
        fake = mock_g14.G14MockRuntimeTests()
        fake.setUp()
        self.addCleanup(fake.doCleanups)
        return fake

    def run_fake(self, fixture, stop=None, *, import_cv2=False):
        return run_g14(
            control=fixture.owner, lease=fixture.lease,
            approved=True, speed="balanced", tuning=GestureTuning(),
            model_path=fixture.model,
            cv2_module=None if import_cv2 else fixture.cv,
            mp_module=fixture.mp,
            cursor_factory=lambda: fixture.cursor,
            clock=Monotonic(), stop_requested=stop)

    def test_stop_before_validation_never_touches_model_or_camera(self):
        fixture = self.fixture()
        stop = threading.Event()
        stop.set()
        with patch("satou.control.gesture_runtime_g14._model_ready",
                   side_effect=AssertionError("model checked")):
            output = io.StringIO()
            with redirect_stdout(output):
                result = self.run_fake(fixture, stop)
        self.assertEqual(result.reason, "operator_stop")
        self.assertEqual(fixture.cv.created, 0)
        self.assertEqual(fixture.cursor.moves, [])
        self.assertNotIn("camera_active", output.getvalue())

    def test_stop_during_local_model_check_never_loads_camera(self):
        fixture = self.fixture()
        stop = threading.Event()
        output = io.StringIO()
        with patch("satou.control.gesture_runtime_g14._model_ready",
                   side_effect=lambda path: (stop.set() or True)), \
             redirect_stdout(output):
            result = self.run_fake(fixture, stop)
        self.assertEqual(result.reason, "operator_stop")
        self.assertEqual(fixture.cv.created, 0)
        self.assertIn("phase=validating_model", output.getvalue())
        self.assertNotIn("phase=opening_camera", output.getvalue())

    def test_stop_during_dependency_import_never_opens_camera(self):
        fixture = self.fixture()
        stop = threading.Event()
        output = io.StringIO()

        def slow_cv_import(name):
            self.assertEqual(name, "cv2")
            stop.set()
            return fixture.cv

        with patch("satou.control.gesture_runtime_g14.importlib.import_module",
                   side_effect=slow_cv_import), redirect_stdout(output):
            result = self.run_fake(fixture, stop, import_cv2=True)
        self.assertEqual(result.reason, "operator_stop")
        self.assertEqual(fixture.cv.created, 0)
        self.assertIn("phase=loading_dependencies", output.getvalue())

    def test_stop_during_landmarker_load_does_not_open_camera(self):
        fixture = self.fixture()
        stop = threading.Event()
        tracker_factory = fixture.mp.tasks.vision.HandLandmarker.create_from_options

        def slow_tracker(options):
            stop.set()
            return tracker_factory(options)

        fixture.mp.tasks.vision.HandLandmarker.create_from_options = slow_tracker
        output = io.StringIO()
        with redirect_stdout(output):
            result = self.run_fake(fixture, stop)
        self.assertEqual(result.reason, "operator_stop")
        self.assertEqual(fixture.cv.created, 0)
        self.assertEqual(fixture.cursor.moves, [])
        self.assertTrue(fixture.mp.tracker.closed)
        self.assertIn("phase=initializing_landmarker", output.getvalue())
        self.assertNotIn("camera_active", output.getvalue())

    def test_stop_while_camera_open_returns_cleanup_without_arming(self):
        fixture = self.fixture()
        stop = threading.Event()
        old_open = fixture.cv.VideoCapture

        def late_stop_open(index, backend):
            capture = old_open(index, backend)
            stop.set()  # Simulate operator STOP while camera OS call runs
            return capture

        fixture.cv.VideoCapture = late_stop_open
        output = io.StringIO()
        with redirect_stdout(output):
            result = self.run_fake(fixture, stop)
        self.assertEqual(result.reason, "operator_stop")
        self.assertEqual(result.frames, 0)
        self.assertEqual(fixture.cv.created, 1)
        self.assertTrue(fixture.cv.capture.released)
        self.assertEqual(fixture.cursor.moves, [])
        self.assertIn("phase=opening_camera", output.getvalue())
        self.assertNotIn("camera_active", output.getvalue())

    def test_normal_fake_start_has_ordered_stage_messages_and_camera(self):
        fixture = self.fixture()
        output = io.StringIO()
        with redirect_stdout(output):
            result = self.run_fake(fixture, threading.Event())
        out = output.getvalue()
        stages = [
            "phase=validating_model", "phase=loading_dependencies",
            "phase=initializing_landmarker", "phase=opening_camera",
            "[C16-G15] camera_active", "phase=prearm",
        ]
        self.assertTrue(all(token in out for token in stages))
        offsets = [out.index(token) for token in stages]
        self.assertEqual(offsets, sorted(offsets))
        self.assertNotEqual(result.reason, "operator_stop")
        self.assertEqual(fixture.cv.created, 1)
        self.assertTrue(fixture.cv.capture.released)

    def test_valid_g15_consent_emits_early_stage_without_camera(self):
        output = io.StringIO()
        with patch("builtins.input", return_value=CONSENT), \
             patch("sys.stdin", _OpenConsentPipe()), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock",
                   side_effect=lambda job: job()), \
             patch("satou.control.gesture_runtime_g14._capri_preload_dependencies",
                   return_value=(object(), object())), \
             patch("satou.control.gesture_runtime_g14.run_g14",
                   return_value=G14Result("stopped", "operator_stop")), \
             redirect_stdout(output):
            self.assertEqual(main(params()), 0)
        out = output.getvalue()
        self.assertIn("phase=awaiting_consent", out)
        self.assertIn("[C16-G172] phase=consent_accepted", out.splitlines())
        self.assertIn("phase=waiting_input_lock", out)
        self.assertIn("phase=lock_acquired", out)
        self.assertNotIn("camera_active", out)

    def test_wrong_g15_consent_never_emits_accepted_or_starts_camera(self):
        output = io.StringIO()
        with patch("builtins.input", return_value="Mulai Gesture"), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock",
                   side_effect=AssertionError("lock entered")), \
             redirect_stdout(output):
            self.assertEqual(main(params()), 1)
        self.assertIn("phase=awaiting_consent", output.getvalue())
        self.assertNotIn("phase=consent_accepted", output.getvalue())
        self.assertNotIn("camera_active", output.getvalue())


if __name__ == "__main__":
    unittest.main()
