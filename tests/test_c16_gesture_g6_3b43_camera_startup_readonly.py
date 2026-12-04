"""No-hardware tests for G6.3B.4.3 camera-startup diagnostics."""
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from satou.control.gesture_camera_startup_drift_g6_3b43 import (
    CameraStartupSummary, inspect_startup, main,
)


class Frame:
    def __mul__(self, n):
        assert n == 0
        return "BLACK"


class Camera:
    def __init__(self, opened=True, good=True):
        self.opened = opened
        self.good = good
        self.released = False

    def isOpened(self):
        return self.opened

    def read(self):
        return (True, Frame()) if self.good else (False, None)

    def release(self):
        self.released = True


class FakeCv:
    CAP_DSHOW = 700

    def __init__(self, camera=None):
        self.camera = camera or Camera()
        self.displayed = []
        self.destroyed = False

    def VideoCapture(self, idx, backend):
        assert idx == 0 and backend == 700
        return self.camera

    def imshow(self, name, frame):
        self.displayed.append(frame)

    def waitKey(self, delay):
        return -1

    def destroyWindow(self, name):
        self.destroyed = True


class Cursor:
    def __init__(self, values):
        self.values = iter(values)

    def position(self):
        return next(self.values)


class StartupTests(unittest.TestCase):
    def run_case(self, points, camera=None):
        cv = FakeCv(camera)
        result = inspect_startup(
            approved=True, cursor_factory=lambda: Cursor(points),
            cv_module=cv, sleeper=lambda _: None)
        return result, cv

    def test_consent_denied_no_hardware(self):
        result = inspect_startup(approved=False,
                                 cursor_factory=lambda: self.fail("cursor"))
        self.assertEqual(result.reason, "consent_required")

    def test_stable_cursor_all_phases(self):
        result, cv = self.run_case([(500, 400)] * 5)
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.buckets, ("0-2px",) * 4)
        self.assertEqual(cv.displayed, ["BLACK"])
        self.assertTrue(cv.camera.released)
        self.assertTrue(cv.destroyed)

    def test_camera_open_phase_displacement_bucketed(self):
        pts = [(500, 400), (500, 400), (510, 400),
               (510, 400), (510, 400)]
        result, _ = self.run_case(pts)
        self.assertEqual(result.buckets[1], "7-15px")
        self.assertNotIn("510", str(result))

    def test_preview_phase_displacement_bucketed(self):
        pts = [(500, 400)] * 4 + [(520, 400)]
        result, _ = self.run_case(pts)
        self.assertEqual(result.buckets[3], "over-15px")

    def test_camera_unavailable_releases(self):
        result, cv = self.run_case([(500, 400)] * 3, Camera(opened=False))
        self.assertEqual(result.reason, "camera_unavailable")
        self.assertTrue(cv.camera.released)

    def test_camera_read_failure_releases(self):
        result, cv = self.run_case([(500, 400)] * 4, Camera(good=False))
        self.assertEqual(result.reason, "camera_read_failed")
        self.assertTrue(cv.camera.released)

    def test_cursor_read_error_sanitized(self):
        class BadCursor:
            def position(self):
                raise OSError("PRIVATE DISPLAY LOCATION")
        result = inspect_startup(approved=True, cursor_factory=BadCursor,
                                 cv_module=FakeCv(), sleeper=lambda _: None)
        self.assertEqual(result.reason, "diagnostic_unavailable")
        self.assertNotIn("PRIVATE", str(result))

    def test_cli_unknown_flags_do_not_open_camera(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["--invalid"]), 2)
        self.assertIn("Camera OFF", out.getvalue())

    def test_cli_refusal_no_camera(self):
        out = io.StringIO()
        with patch("builtins.input", return_value="NO"), redirect_stdout(out):
            self.assertEqual(main(["--camera-startup"]), 1)
        self.assertIn("Cancelled", out.getvalue())

    def test_cli_exact_consent_one_sanitized_run(self):
        out = io.StringIO()
        fake = CameraStartupSummary("completed", "sampled", ("0-2px",) * 4)
        with patch("builtins.input", return_value="IZINKAN KAMERA READ ONLY G6.3B.4.3"), \
             patch("satou.control.gesture_camera_startup_drift_g6_3b43.inspect_startup",
                   return_value=fake) as mock, redirect_stdout(out):
            self.assertEqual(main(["--camera-startup"]), 0)
        mock.assert_called_once_with(approved=True)
        self.assertIn("moves=0", out.getvalue())


if __name__ == "__main__":
    unittest.main()
