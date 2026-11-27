"""G17.8 regression: approved native imports happen BEFORE STOP reader and
desktop input lock. Mock-only; no real camera, cursor, cloud or DLL load.
Do not mock the shared importlib.import_module: unittest.mock.patch itself
uses that global function to resolve subsequent patch targets. Inject via
the native preload helper instead.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import threading
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from satou.control.gesture_runtime_g14 import (
    _capri_preload_dependencies, G14Result, APPROVAL, main,
)
from satou.control.gesture_tuning_g15 import CONSENT, GestureTuning
from test_c16_g15_capri_gesture_settings import params


class OpenPipe:
    """Fake redirected stdin that waits for the mock test to release it."""
    def __init__(self):
        self.release = threading.Event()

    def __iter__(self):
        return self

    def __next__(self):
        self.release.wait(timeout=2)
        raise StopIteration


class G178PrelockNativeImportTests(unittest.TestCase):
    def test_real_helper_import_order_and_fixed_progress_tokens(self):
        seen = []
        cv2, mp = object(), object()
        def fake_import(name):
            seen.append(name)
            print("PRIVATE native output should not leak")
            return {"cv2": cv2, "mediapipe": mp}[name]
        output = io.StringIO()
        with redirect_stdout(output):
            loaded = _capri_preload_dependencies(GestureTuning(),
                                                   importer=fake_import)
        self.assertEqual(loaded, (cv2, mp))
        self.assertEqual(seen, ["cv2", "mediapipe"])
        self.assertNotIn("PRIVATE", output.getvalue())
        phases = ["preloading_opencv", "opencv_preloaded",
                  "preloading_mediapipe", "mediapipe_preloaded"]
        self.assertEqual([output.getvalue().index(x) for x in phases],
                         sorted(output.getvalue().index(x) for x in phases))

    def test_invalid_tuning_rejects_before_native_import(self):
        with self.assertRaises(ValueError):
            _capri_preload_dependencies(None, importer=lambda name:
                                        self.fail("native import"))

    def test_wrong_consent_does_not_touch_native_libraries_or_lock(self):
        with patch("builtins.input", return_value="Mulai Gesture"), \
             patch("satou.control.gesture_runtime_g14._capri_preload_dependencies",
                   side_effect=AssertionError("native import")), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock",
                   side_effect=AssertionError("lock")), \
             redirect_stdout(io.StringIO()):
            self.assertEqual(main(params()), 1)

    def test_real_order_is_consent_then_preload_then_lock_and_run(self):
        order = []
        cv2, mp = object(), object()
        pipe = OpenPipe()
        def imported(name):
            order.append(name)
            return {"cv2": cv2, "mediapipe": mp}[name]
        def mock_lock(callback):
            order.append("lock")
            return callback()
        def fake_runtime(**kwargs):
            order.append("run_g14")
            self.assertIs(kwargs["cv2_module"], cv2)
            self.assertIs(kwargs["mp_module"], mp)
            self.assertFalse(kwargs["stop_requested"].is_set())
            return G14Result("stopped", "operator_stop")
        try:
            with patch("builtins.input", side_effect=lambda: (
                        order.append("consent") or CONSENT)), \
                 patch("sys.stdin", pipe), \
                 patch("satou.control.gesture_runtime_g14._capri_preload_dependencies",
                       side_effect=lambda tuning: _capri_preload_dependencies(
                           tuning, importer=imported)), \
                 patch("satou.control.gesture_runtime_g14.run_with_input_lock",
                       side_effect=mock_lock), \
                 patch("satou.control.gesture_runtime_g14.run_g14",
                       side_effect=fake_runtime), redirect_stdout(io.StringIO()):
                self.assertEqual(main(params()), 0)
        finally:
            pipe.release.set()
        self.assertEqual(order, [
            "consent", "cv2", "mediapipe", "lock", "run_g14"])

    def test_stop_buffered_during_import_prevents_any_lock_or_camera(self):
        output = io.StringIO()
        imported = []
        def importer(name):
            imported.append(name)
            return SimpleNamespace()
        with patch("builtins.input", return_value=CONSENT), \
             patch("sys.stdin", io.StringIO("STOP GESTURE G15\n")), \
             patch("satou.control.gesture_runtime_g14._capri_preload_dependencies",
                   side_effect=lambda tuning: _capri_preload_dependencies(
                       tuning, importer=importer)), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock",
                   side_effect=AssertionError("must not acquire input lock")), \
             patch("satou.control.gesture_runtime_g14.run_g14",
                   side_effect=AssertionError("must not open camera")), \
             redirect_stdout(output):
            self.assertEqual(main(params()), 0)
        self.assertEqual(imported, ["cv2", "mediapipe"])
        self.assertIn("stopped: operator_stop", output.getvalue())
        self.assertNotIn("phase=waiting_input_lock", output.getvalue())

    def test_import_failure_before_lock_is_sanitized_and_denied(self):
        output = io.StringIO()
        def bad_import(name):
            if name == "mediapipe":
                raise ImportError("C:/PRIVATE/secret/local")
            return SimpleNamespace()
        with patch("builtins.input", return_value=CONSENT), \
             patch("satou.control.gesture_runtime_g14._capri_preload_dependencies",
                   side_effect=lambda tuning: _capri_preload_dependencies(
                       tuning, importer=bad_import)), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock",
                   side_effect=AssertionError("lock should never open")), \
             redirect_stdout(output):
            self.assertEqual(main(params()), 1)
        self.assertIn("dependency_preload_failed", output.getvalue())
        self.assertNotIn("PRIVATE", output.getvalue())
        self.assertIn("camera=OFF", output.getvalue())

    def test_opencv_failure_cannot_start_stop_thread_or_camera(self):
        output = io.StringIO()
        with patch("builtins.input", return_value=CONSENT), \
             patch("satou.control.gesture_runtime_g14._capri_preload_dependencies",
                   side_effect=lambda tuning: _capri_preload_dependencies(
                       tuning, importer=lambda name:
                           (_ for _ in ()).throw(
                               OSError("C:/PRIVATE/nativelib")))), \
             patch("satou.control.gesture_runtime_g14.threading.Thread",
                   side_effect=AssertionError("thread should not start")), \
             redirect_stdout(output):
            self.assertEqual(main(params()), 1)
        self.assertIn("dependency_preload_failed", output.getvalue())
        self.assertNotIn("PRIVATE", output.getvalue())

    def test_legacy_g14_cli_remains_separate_from_preload(self):
        output = io.StringIO()
        with patch("builtins.input", return_value=APPROVAL), \
             patch("satou.control.gesture_runtime_g14._capri_preload_dependencies",
                   side_effect=AssertionError("G14 must not preload")), \
             patch("satou.control.gesture_runtime_g14.run_with_input_lock",
                   side_effect=lambda cb: cb()), \
             patch("satou.control.gesture_runtime_g14.run_g14",
                   return_value=G14Result("stopped", "user_stop")) as runtime, \
             redirect_stdout(output):
            self.assertEqual(main(["--three-gesture-balanced"]), 0)
        self.assertIsNone(runtime.call_args.kwargs["cv2_module"])
        self.assertIsNone(runtime.call_args.kwargs["mp_module"])

    def test_preload_does_not_request_camera_or_windows_input(self):
        import inspect
        source = inspect.getsource(_capri_preload_dependencies)
        self.assertNotIn("VideoCapture(", source)
        self.assertNotIn("SendInput(", source)
        self.assertNotIn("SetCursorPos(", source)
        self.assertNotIn("run_with_input_lock", source)

    def test_stop_event_is_created_only_after_preload_has_finished(self):
        events = []
        original = threading.Event
        def event_factory():
            events.append("event")
            return original()
        output = io.StringIO()
        with patch("builtins.input", return_value=CONSENT), \
             patch("satou.control.gesture_runtime_g14._capri_preload_dependencies",
                   side_effect=lambda tuning: (
                       events.append("preload") or (object(), object()))), \
             patch("satou.control.gesture_runtime_g14.threading.Event",
                   side_effect=event_factory), \
             patch("sys.stdin", io.StringIO("STOP GESTURE G15\n")), \
             redirect_stdout(output):
            self.assertEqual(main(params()), 0)
        # Python Thread itself creates an Event; only the ordering matters.
        self.assertEqual(events[0], "preload")
        self.assertIn("event", events[1:])


if __name__ == "__main__":
    unittest.main()
