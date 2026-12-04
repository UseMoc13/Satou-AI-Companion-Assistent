"""G17.6 managed-child launch parity fake-only regression tests.

Never starts a real camera, OS input, microphone, LLM or subprocess.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.control.gesture_launch_parity_g176 import main

TOKEN = "AUDIT STARTUP G176"


class FakeTracker:
    def __init__(self, events):
        self.events = events

    def __enter__(self):
        self.events.append("tracker_enter")
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.events.append("tracker_closed")


def modules(events, *, model_valid=True, fail_module=None,
            fail_tracker=False):
    runtime = SimpleNamespace(
        MODEL_RELATIVE=Path("workspace/models/hand_landmarker.task"),
        _model_ready=lambda path: model_valid)
    def create_tracker(opts):
        if fail_tracker:
            raise RuntimeError("PRIVATE_PATH_IN_DLL")
        events.append("tracker_create")
        return FakeTracker(events)
    vision = SimpleNamespace(
        RunningMode=SimpleNamespace(VIDEO="video"),
        HandLandmarkerOptions=lambda **kw: kw,
        HandLandmarker=SimpleNamespace(create_from_options=create_tracker))
    mp = SimpleNamespace(tasks=SimpleNamespace(
        BaseOptions=lambda **kw: kw, vision=vision))

    def load(name):
        events.append(name)
        if name == fail_module:
            raise ImportError("PRIVATE_PATH_IN_DLL")
        return {
            "satou.control.gesture_runtime_g14": runtime,
            "cv2": SimpleNamespace(),
            "mediapipe": mp,
        }[name]
    return load


class G176LaunchParityTests(unittest.TestCase):
    def test_wrong_cli_flag_never_imports_or_requests_input(self):
        with patch("builtins.input", side_effect=AssertionError("input")):
            self.assertEqual(main([]), 2)
            self.assertEqual(main(["--offline-launch-parity", "--camera"]), 2)

    def test_missing_token_refuses_all_imports(self):
        events = []
        with patch("builtins.input", return_value="IZINKAN KONTROL GESTUR DESKTOP G15"):
            out = io.StringIO()
            with redirect_stdout(out):
                result = main(["--offline-launch-parity"],
                              importer=modules(events))
        self.assertEqual(result, 1)
        self.assertEqual(events, [])
        self.assertIn("phase=probe_denied", out.getvalue())
        self.assertNotIn("phase=opencv_loading", out.getvalue())

    def test_eof_refuses_all_imports(self):
        events = []
        with patch("builtins.input", side_effect=EOFError):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--offline-launch-parity"],
                                      importer=modules(events)), 1)
        self.assertEqual(events, [])

    def test_valid_token_import_order_and_model_lifecycle(self):
        events = []
        with patch("builtins.input", return_value=TOKEN):
            out = io.StringIO()
            with redirect_stdout(out):
                result = main(["--offline-launch-parity"],
                              importer=modules(events))
        self.assertEqual(result, 0)
        self.assertEqual(events, [
            "satou.control.gesture_runtime_g14", "cv2", "mediapipe",
            "tracker_create", "tracker_enter", "tracker_closed"])
        words = out.getvalue()
        stages = ["phase=probe_ack", "phase=runtime_ready", "phase=model_valid",
                  "phase=opencv_ready", "phase=mediapipe_ready",
                  "phase=landmarker_initializing", "phase=landmarker_closed"]
        self.assertEqual([words.index(x) for x in stages],
                         sorted(words.index(x) for x in stages))

    def test_invalid_model_never_imports_opencv(self):
        events = []
        with patch("builtins.input", return_value=TOKEN):
            out = io.StringIO()
            with redirect_stdout(out):
                result = main(["--offline-launch-parity"],
                              importer=modules(events, model_valid=False))
        self.assertEqual(result, 3)
        self.assertEqual(events, ["satou.control.gesture_runtime_g14"])
        self.assertIn("phase=model_invalid", out.getvalue())

    def test_failed_opencv_import_does_not_continue(self):
        events = []
        with patch("builtins.input", return_value=TOKEN):
            out = io.StringIO()
            with redirect_stdout(out):
                result = main(["--offline-launch-parity"],
                              importer=modules(events, fail_module="cv2"))
        self.assertEqual(result, 1)
        self.assertEqual(events, ["satou.control.gesture_runtime_g14", "cv2"])
        self.assertIn("phase=probe_failed", out.getvalue())
        self.assertNotIn("PRIVATE_PATH_IN_DLL", out.getvalue())

    def test_failed_mediapipe_import_does_not_open_tracker(self):
        events = []
        with patch("builtins.input", return_value=TOKEN):
            out = io.StringIO()
            with redirect_stdout(out):
                result = main(["--offline-launch-parity"],
                              importer=modules(events, fail_module="mediapipe"))
        self.assertEqual(result, 1)
        self.assertNotIn("tracker_create", events)
        self.assertNotIn("PRIVATE_PATH_IN_DLL", out.getvalue())

    def test_failed_landmarker_is_sanitized(self):
        events = []
        with patch("builtins.input", return_value=TOKEN):
            out = io.StringIO()
            with redirect_stdout(out):
                result = main(["--offline-launch-parity"],
                              importer=modules(events, fail_tracker=True))
        self.assertEqual(result, 1)
        self.assertIn("phase=landmarker_initializing", out.getvalue())
        self.assertIn("phase=probe_failed", out.getvalue())
        self.assertNotIn("PRIVATE_PATH_IN_DLL", out.getvalue())

    def test_environment_fingerprint_never_prints_values(self):
        events = []
        with patch("builtins.input", return_value=TOKEN), \
             patch.dict("os.environ", {
                 "PYTHONPATH": "C:/secret/user/location",
                 "OMP_NUM_THREADS": "SECRET_VALUE",
             }, clear=True):
            out = io.StringIO()
            with redirect_stdout(out):
                result = main(["--offline-launch-parity"],
                              importer=modules(events))
        self.assertEqual(result, 0)
        self.assertIn("[C16-G176] env_flags=10001000", out.getvalue())
        self.assertNotIn("secret", out.getvalue().lower())
        self.assertNotIn("SECRET_VALUE", out.getvalue())

    def test_g15_approval_is_not_doctor_token(self):
        events = []
        with patch("builtins.input", return_value="Mulai Gesture"):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--offline-launch-parity"],
                                      importer=modules(events)), 1)
        self.assertEqual(events, [])


if __name__ == "__main__":
    unittest.main()
