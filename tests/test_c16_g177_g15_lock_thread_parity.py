"""G17.7: synthetic G15 stop-listener + desktop lock parity regression.

No real hardware, OS lock, child subprocess, cloud or desktop input.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import inspect
import threading
import unittest
from unittest.mock import patch

import test_c16_g176_launch_parity as g176_fixture
from satou.control.gesture_launch_parity_g176 import main
from satou.control.desktop_input_lock_g7 import InputLockDenied


class WaitingPipe:
    """Fake redirected stdin that remains open like the .NET process pipe."""
    def __init__(self):
        self.release = threading.Event()

    def __iter__(self):
        return self

    def __next__(self):
        self.release.wait(timeout=1)
        raise StopIteration


class FakeInputLock:
    def __init__(self, observed):
        self.observed = observed

    def __enter__(self):
        self.observed.append("lock_acquired")
        return self

    def __exit__(self, exc_type, exc, tb):
        self.observed.append("lock_released")


class G177ParityTests(unittest.TestCase):
    def run_g15(self, *, importer=None, denied=False):
        events = []
        pipe = WaitingPipe()
        out = io.StringIO()
        def make_lock():
            if denied:
                class Denied:
                    def __enter__(self):
                        raise InputLockDenied("blocked")
                    def __exit__(self, *args):
                        return None
                return Denied()
            return FakeInputLock(events)
        try:
            with patch("builtins.input", return_value=g176_fixture.TOKEN), \
                 patch("sys.stdin", pipe), \
                 patch("satou.control.desktop_input_lock_g7.DesktopInputLock",
                       side_effect=make_lock), \
                 redirect_stdout(out):
                code = main(["--offline-g15-lock-parity"],
                            importer=importer or g176_fixture.modules(events))
        finally:
            pipe.release.set()
        return code, events, out.getvalue()

    def test_all_imports_and_tracker_close_under_lock(self):
        code, events, output = self.run_g15()
        self.assertEqual(code, 0)
        self.assertEqual(events[0], "lock_acquired")
        self.assertEqual(events[-1], "lock_released")
        self.assertEqual(events[1:-1], [
            "satou.control.gesture_runtime_g14", "cv2", "mediapipe",
            "tracker_create", "tracker_enter", "tracker_closed"])
        self.assertIn("phase=stop_listener_ready", output)
        self.assertIn("phase=input_lock_acquired", output)
        self.assertIn("phase=landmarker_closed", output)

    def test_input_lock_denied_does_not_import_or_touch_camera(self):
        code, events, output = self.run_g15(denied=True)
        self.assertEqual(code, 4)
        self.assertEqual(events, [])
        self.assertIn("phase=lock_denied", output)
        self.assertNotIn("phase=opencv_loading", output)

    def test_wrong_handshake_denies_before_listener_or_lock(self):
        events = []
        out = io.StringIO()
        with patch("builtins.input", return_value="IZINKAN KONTROL GESTUR DESKTOP G15"), \
             patch("satou.control.desktop_input_lock_g7.DesktopInputLock",
                   side_effect=AssertionError("lock")), redirect_stdout(out):
            result = main(["--offline-g15-lock-parity"],
                          importer=g176_fixture.modules(events))
        self.assertEqual(result, 1)
        self.assertEqual(events, [])
        self.assertNotIn("phase=stop_listener_ready", out.getvalue())

    def test_bad_flag_denied_before_lock_and_camera(self):
        out = io.StringIO()
        with patch("builtins.input", side_effect=AssertionError("input")), \
             patch("satou.control.desktop_input_lock_g7.DesktopInputLock",
                   side_effect=AssertionError("lock")), redirect_stdout(out):
            self.assertEqual(main(["--offline-g15-lock-parity", "--camera"]), 2)
        self.assertIn("camera=OFF", out.getvalue())

    def test_error_during_opencv_still_releases_lock(self):
        events = []
        code, lock_events, out = self.run_g15(
            importer=g176_fixture.modules(events, fail_module="cv2"))
        self.assertEqual(code, 1)
        self.assertEqual(lock_events, ["lock_acquired", "lock_released"])
        self.assertEqual(events, ["satou.control.gesture_runtime_g14", "cv2"])
        self.assertNotIn("PRIVATE_PATH_IN_DLL", out)

    def test_error_during_tracker_still_releases_lock(self):
        events = []
        code, lock_events, out = self.run_g15(
            importer=g176_fixture.modules(events, fail_tracker=True))
        self.assertEqual(code, 1)
        self.assertEqual(lock_events, ["lock_acquired", "lock_released"])
        self.assertIn("phase=probe_failed", out)
        self.assertNotIn("PRIVATE_PATH_IN_DLL", out)

    def test_g176_doctor_mode_remains_lock_free(self):
        events = []
        out = io.StringIO()
        with patch("builtins.input", return_value=g176_fixture.TOKEN), \
             patch("satou.control.desktop_input_lock_g7.DesktopInputLock",
                   side_effect=AssertionError("lock")), redirect_stdout(out):
            code = main(["--offline-launch-parity"],
                        importer=g176_fixture.modules(events))
        self.assertEqual(code, 0)
        self.assertNotIn("phase=input_lock_acquired", out.getvalue())

    def test_no_camera_or_windows_input_in_prober_source(self):
        source = inspect.getsource(main) + inspect.getsource(
            __import__("satou.control.gesture_launch_parity_g176",
                       fromlist=["_run_probe"])._run_probe)
        self.assertNotIn("VideoCapture(", source)
        self.assertNotIn("SendInput(", source)
        self.assertNotIn("SetCursorPos(", source)
        self.assertNotIn("getUserMedia(", source)


if __name__ == "__main__":
    unittest.main()
