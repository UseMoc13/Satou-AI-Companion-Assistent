"""G17.3 import probe and startup stage contract (all fake/offline).

Imports from the existing G14 mock fixture MODULE, never importing a
unittest.TestCase directly into this file's discovery namespace.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
from types import SimpleNamespace
import subprocess
import threading
import unittest
from unittest.mock import patch

from satou.control.gesture_dependency_probe_g173 import main, probe_one
from satou.control.gesture_runtime_g14 import run_g14
from satou.control.gesture_tuning_g15 import GestureTuning
from test_c16_gesture_g6_3b_camera_cursor_bridge import Monotonic
import test_c16_g14_three_gesture_desktop as g14_mock


class G173ImportDiagnosticsTests(unittest.TestCase):
    def fake(self):
        fixture = g14_mock.G14MockRuntimeTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        return fixture

    def run_fake(self, fixture, stop):
        return run_g14(
            control=fixture.owner, lease=fixture.lease, approved=True,
            speed="balanced", tuning=GestureTuning(),
            model_path=fixture.model,
            cv2_module=None, mp_module=None,
            cursor_factory=lambda: fixture.cursor,
            clock=Monotonic(), stop_requested=stop)

    def test_missing_or_wrong_cli_flag_never_imports(self):
        with patch("subprocess.run", side_effect=AssertionError("spawn")):
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main([]), 2)
                self.assertEqual(main(["--offline-import-check", "--unsafe"]), 2)
        self.assertIn("camera=OFF", output.getvalue())

    def test_probe_both_allowed_modules_in_separate_isolated_children(self):
        calls = []

        def runner(args, **kwargs):
            calls.append((args, kwargs))
            return SimpleNamespace(returncode=0)

        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["--offline-import-check"], runner=runner), 0)
        self.assertEqual(len(calls), 2)
        for (args, opts), name in zip(calls, ("cv2", "mediapipe")):
            self.assertEqual(args[1:3], ["-I", "-c"])
            self.assertEqual(args[0], __import__("sys").executable)
            self.assertIn(repr(name), args[3])
            self.assertEqual(opts["timeout"], 30)
            self.assertFalse(opts["shell"])
            self.assertEqual(opts["stdin"], subprocess.DEVNULL)
            self.assertEqual(opts["stdout"], subprocess.DEVNULL)
            self.assertEqual(opts["stderr"], subprocess.DEVNULL)
        self.assertIn("result=ready", output.getvalue())

    def test_timeout_is_bounded_and_redacted(self):
        def timeout(args, **kwargs):
            raise subprocess.TimeoutExpired(args, 30, stderr=b"PRIVATE_DATA")
        self.assertEqual(probe_one("mediapipe", runner=timeout), "timeout")
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["--offline-import-check"], runner=timeout), 1)
        self.assertIn("mediapipe=timeout", output.getvalue())
        self.assertNotIn("PRIVATE_DATA", output.getvalue())

    def test_nonzero_import_exit_is_failsafe(self):
        self.assertEqual(
            probe_one("cv2", runner=lambda *a, **kw: SimpleNamespace(returncode=1)),
            "import_failed")

    def test_native_spawn_failure_does_not_expose_paths(self):
        def fail(*args, **kwargs):
            raise OSError("C:/PRIVATEPATH/secret.dll")
        self.assertEqual(probe_one("cv2", runner=fail), "launch_failed")
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["--offline-import-check"], runner=fail), 1)
        self.assertNotIn("PRIVATEPATH", output.getvalue())

    def test_non_allowlisted_import_denied_before_spawn(self):
        with patch("subprocess.run", side_effect=AssertionError("spawn")):
            for name in ("os", "subprocess", "cv2;calc", "", None, 1):
                with self.subTest(name=name):
                    self.assertEqual(probe_one(name), "invalid_module")

    def test_gesture_runtime_has_separate_cv2_and_mp_stages(self):
        fixture = self.fake()
        calls = []
        def modules(name):
            calls.append(name)
            return {"cv2": fixture.cv, "mediapipe": fixture.mp}[name]
        output = io.StringIO()
        with patch("satou.control.gesture_runtime_g14.importlib.import_module",
                   side_effect=modules), redirect_stdout(output):
            result = self.run_fake(fixture, threading.Event())
        stages = ["phase=importing_opencv", "phase=opencv_ready",
                  "phase=importing_mediapipe", "phase=mediapipe_ready",
                  "phase=initializing_landmarker"]
        text = output.getvalue()
        self.assertTrue(all(token in text for token in stages))
        self.assertEqual([text.index(token) for token in stages],
                         sorted(text.index(token) for token in stages))
        self.assertEqual(calls, ["cv2", "mediapipe"])
        self.assertNotEqual(result.reason, "operator_stop")
        self.assertEqual(fixture.cv.created, 1)
        self.assertTrue(fixture.cv.capture.released)

    def test_stop_during_cv2_import_skips_mediapipe_and_camera(self):
        fixture = self.fake()
        stop = threading.Event()
        names = []
        def modules(name):
            names.append(name)
            stop.set()
            return fixture.cv
        output = io.StringIO()
        with patch("satou.control.gesture_runtime_g14.importlib.import_module",
                   side_effect=modules), redirect_stdout(output):
            result = self.run_fake(fixture, stop)
        self.assertEqual(result.reason, "operator_stop")
        self.assertEqual(names, ["cv2"])
        self.assertEqual(fixture.cv.created, 0)
        self.assertNotIn("phase=importing_mediapipe", output.getvalue())

    def test_stop_during_mediapipe_import_skips_camera(self):
        fixture = self.fake()
        stop = threading.Event()
        names = []
        def modules(name):
            names.append(name)
            if name == "mediapipe":
                stop.set()
            return {"cv2": fixture.cv, "mediapipe": fixture.mp}[name]
        output = io.StringIO()
        with patch("satou.control.gesture_runtime_g14.importlib.import_module",
                   side_effect=modules), redirect_stdout(output):
            result = self.run_fake(fixture, stop)
        self.assertEqual(result.reason, "operator_stop")
        self.assertEqual(names, ["cv2", "mediapipe"])
        self.assertEqual(fixture.cv.created, 0)
        self.assertIn("phase=importing_mediapipe", output.getvalue())
        self.assertNotIn("phase=mediapipe_ready", output.getvalue())

    def test_failed_import_no_camera_and_no_private_exceptions_printed(self):
        fixture = self.fake()
        names = []
        def modules(name):
            names.append(name)
            if name == "mediapipe":
                raise ImportError("PRIVATE_DEPENDENCY_PATH")
            return fixture.cv
        output = io.StringIO()
        with patch("satou.control.gesture_runtime_g14.importlib.import_module",
                   side_effect=modules), redirect_stdout(output):
            result = self.run_fake(fixture, threading.Event())
        self.assertEqual(result.reason, "dependencies_unavailable")
        self.assertEqual(names, ["cv2", "mediapipe"])
        self.assertEqual(fixture.cv.created, 0)
        self.assertNotIn("PRIVATE_DEPENDENCY_PATH", output.getvalue())


if __name__ == "__main__":
    unittest.main()
