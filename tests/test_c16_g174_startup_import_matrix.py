"""G17.4 no-device import matrix contract. All subprocesses mocked."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.control.gesture_startup_matrix_g174 import (
    MODES, TIMEOUT_SECONDS, last_stage, main, probe_mode,
)


def ok_output():
    return (b"__G174_STAGE_starting\n__G174_STAGE_opencv_loading\n"
            b"__G174_STAGE_opencv_ready\n__G174_STAGE_mediapipe_loading\n"
            b"__G174_STAGE_mediapipe_ready\n")


class G174ImportMatrixTests(unittest.TestCase):
    def test_wrong_flag_does_not_launch_any_child(self):
        with patch("subprocess.run", side_effect=AssertionError("spawn")):
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main([]), 2)
                self.assertEqual(main(["--offline-matrix", "--camera"]), 2)
        self.assertIn("camera=OFF", output.getvalue())

    def test_three_fixed_profiles_are_checked_in_order(self):
        calls = []
        def fake(cmd, **kwargs):
            calls.append((cmd, kwargs))
            return SimpleNamespace(returncode=0, stdout=ok_output())
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--offline-matrix"], runner=fake), 0)
        self.assertEqual(len(calls), 3)
        self.assertEqual(MODES, ("isolated_pair", "normal_pair", "runtime_pair"))
        self.assertEqual([x[0][-1] for x in calls], list(MODES))
        self.assertIn("-I", calls[0][0])
        self.assertNotIn("-I", calls[1][0])
        self.assertNotIn("-I", calls[2][0])
        self.assertTrue(all(x[1]["timeout"] == TIMEOUT_SECONDS for x in calls))

    def test_shellless_and_discard_private_stderr_and_stdin(self):
        calls = []
        def fake(cmd, **kwargs):
            calls.append((cmd, kwargs))
            return SimpleNamespace(returncode=0, stdout=ok_output())
        with redirect_stdout(io.StringIO()):
            main(["--offline-matrix"], runner=fake)
        for cmd, options in calls:
            self.assertEqual(cmd[0], __import__("sys").executable)
            self.assertEqual(cmd[-3:-1], ["-c", cmd[-2]])
            self.assertEqual(options["stdin"], subprocess.DEVNULL)
            self.assertEqual(options["stderr"], subprocess.DEVNULL)
            self.assertEqual(options["stdout"], subprocess.PIPE)
            self.assertFalse(options["shell"])
            self.assertFalse(options["check"])

    def test_bounded_timeout_reports_only_fixed_stage(self):
        def timeout(cmd, **kwargs):
            raise subprocess.TimeoutExpired(
                cmd, TIMEOUT_SECONDS,
                output=b"private path\n__G174_STAGE_mediapipe_loading\n")
        status, stage = probe_mode("runtime_pair", runner=timeout)
        self.assertEqual((status, stage), ("timeout", "mediapipe_loading"))
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["--offline-matrix"], runner=timeout), 1)
        self.assertNotIn("private path", output.getvalue())

    def test_malformed_stage_never_emitted_back_to_user(self):
        raw = b"C:/private/file\n__G174_STAGE_opencv_ready hacked\n"
        self.assertEqual(last_stage(raw), "unknown")
        self.assertEqual(last_stage("__G174_STAGE_opencv_ready\n"), "opencv_ready")
        self.assertEqual(last_stage(None), "unknown")
        self.assertEqual(last_stage(123), "unknown")
        self.assertEqual(last_stage("__G174_STAGE_secret"), "unknown")

    def test_nonzero_child_exit_reports_stage_and_failure(self):
        result = probe_mode("normal_pair",
                            runner=lambda *args, **kwargs:
                            SimpleNamespace(returncode=1, stdout=
                                            b"__G174_STAGE_opencv_loading\n"))
        self.assertEqual(result, ("import_failed", "opencv_loading"))

    def test_exit_zero_without_all_imports_is_not_success(self):
        result = probe_mode("isolated_pair",
                            runner=lambda *args, **kwargs:
                            SimpleNamespace(returncode=0, stdout=
                                            b"__G174_STAGE_opencv_ready\n"))
        self.assertEqual(result, ("import_failed", "opencv_ready"))

    def test_non_allowlisted_mode_never_launches(self):
        with patch("subprocess.run", side_effect=AssertionError("spawn")):
            for name in ("cv2", "mediapipe", "../", "", None, 3):
                with self.subTest(name=name):
                    self.assertEqual(probe_mode(name),
                                     ("invalid_mode", "unknown"))

    def test_spawn_error_returns_sanitized_result(self):
        def bad(cmd, **kwargs):
            raise OSError("C:/private/user/path")
        self.assertEqual(probe_mode("normal_pair", runner=bad),
                         ("launch_failed", "unknown"))
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["--offline-matrix"], runner=bad), 1)
        self.assertNotIn("C:/private", output.getvalue())


if __name__ == "__main__":
    unittest.main()
