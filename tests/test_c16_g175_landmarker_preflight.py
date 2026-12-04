"""G17.5 preflight contract tests: subprocesses are all mocked here."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.control.gesture_landmarker_preflight_g175 import (
    MAX_SECONDS, last_stage, main, probe,
)


def success():
    return (b"__G175_STAGE_starting\n__G175_STAGE_runtime_ready\n"
            b"__G175_STAGE_model_valid\n__G175_STAGE_opencv_ready\n"
            b"__G175_STAGE_mediapipe_ready\n"
            b"__G175_STAGE_landmarker_initializing\n"
            b"__G175_STAGE_landmarker_ready\n"
            b"__G175_STAGE_landmarker_closed\n")


class G175LandmarkerPreflightTests(unittest.TestCase):
    def test_no_flag_or_extra_flag_does_not_spawn(self):
        with patch("subprocess.run", side_effect=AssertionError("spawn")):
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main([]), 2)
                self.assertEqual(main(["--offline-landmarker", "--camera"]), 2)
            self.assertIn("camera=OFF", out.getvalue())

    def test_fixed_python_interpreter_no_shell_and_bounded_timeout(self):
        calls = []
        def fake(cmd, **kwargs):
            calls.append((cmd, kwargs))
            return SimpleNamespace(returncode=0, stdout=success())
        self.assertEqual(probe(runner=fake), ("ready", "landmarker_closed"))
        self.assertEqual(len(calls), 1)
        cmd, args = calls[0]
        self.assertEqual(cmd[0], __import__("sys").executable)
        self.assertEqual(cmd[1:3], ["-u", "-c"])
        self.assertNotIn("-I", cmd)
        self.assertEqual(args["timeout"], MAX_SECONDS)
        self.assertEqual(MAX_SECONDS, 60)
        self.assertFalse(args["shell"])
        self.assertFalse(args["check"])
        self.assertEqual(args["stdin"], subprocess.DEVNULL)
        self.assertEqual(args["stderr"], subprocess.DEVNULL)
        self.assertEqual(args["stdout"], subprocess.PIPE)

    def test_fixed_child_is_model_only_not_camera_or_mouse(self):
        cmd = []
        def fake(argv, **kwargs):
            cmd.extend(argv)
            return SimpleNamespace(returncode=0, stdout=success())
        probe(runner=fake)
        source = cmd[3]
        self.assertIn('create_from_options(options)', source)
        self.assertIn('model_asset_path=str(model)', source)
        self.assertIn('running_mode=mp.tasks.vision.RunningMode.VIDEO', source)
        self.assertNotIn("VideoCapture", source)
        self.assertNotIn("SendInput", source)
        self.assertNotIn("SetCursorPos", source)
        self.assertNotIn("read()", source)

    def test_exact_stage_whitelist_strips_private_output(self):
        self.assertEqual(last_stage(b"file=C:/private\n"
                                    b"__G175_STAGE_landmarker_initializing\n"),
                         "landmarker_initializing")
        self.assertEqual(last_stage(
            "__G175_STAGE_landmarker_closed injected\n"), "unknown")
        self.assertEqual(last_stage("__G175_STAGE_secret\n"), "unknown")
        self.assertEqual(last_stage(None), "unknown")
        self.assertEqual(last_stage(314), "unknown")

    def test_timeout_sanitizes_even_with_private_exception_output(self):
        def delayed(cmd, **kwargs):
            raise subprocess.TimeoutExpired(cmd, MAX_SECONDS,
                                            output=b"PRIVATE\n"
                                                   b"__G175_STAGE_landmarker_initializing\n")
        self.assertEqual(probe(runner=delayed),
                         ("timeout", "landmarker_initializing"))
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["--offline-landmarker"], runner=delayed), 1)
        self.assertNotIn("PRIVATE", out.getvalue())
        self.assertIn("result=timeout", out.getvalue())

    def test_missing_model_reports_fixed_stage(self):
        model_missing = (b"__G175_STAGE_starting\n"
                         b"__G175_STAGE_model_invalid\n")
        self.assertEqual(probe(runner=lambda *a, **kw:
                               SimpleNamespace(returncode=3,
                                               stdout=model_missing)),
                         ("model_invalid", "model_invalid"))

    def test_nonzero_exit_not_mistaken_for_success(self):
        self.assertEqual(probe(runner=lambda *a, **kw:
                               SimpleNamespace(returncode=1,
                                               stdout=b"__G175_STAGE_mediapipe_ready\n")),
                         ("load_failed", "mediapipe_ready"))

    def test_returncode_zero_requires_tracker_closed(self):
        self.assertEqual(probe(runner=lambda *a, **kw:
                               SimpleNamespace(returncode=0,
                                               stdout=b"__G175_STAGE_landmarker_ready\n")),
                         ("load_failed", "landmarker_ready"))

    def test_os_error_is_redacted_and_does_not_leak_user_path(self):
        def bad(*args, **kwargs):
            raise OSError("C:/Users/private_data")
        self.assertEqual(probe(runner=bad), ("launch_failed", "unknown"))
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["--offline-landmarker"], runner=bad), 1)
        self.assertNotIn("private_data", out.getvalue())


if __name__ == "__main__":
    unittest.main()
