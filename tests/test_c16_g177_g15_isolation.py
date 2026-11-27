"""G17.7: G15-only STOP-listener/input-lock differential, all synthetic.

No camera, desktop input, real lock, subprocess, microphone, or cloud access.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.control.desktop_input_lock_g7 import InputLockDenied
from satou.control.gesture_g15_isolation_g177 import TOKEN, main, run_profile


class FakeTracker:
    def __init__(self, events):
        self.events = events
    def __enter__(self):
        self.events.append("tracker_enter")
        return self
    def __exit__(self, *_):
        self.events.append("tracker_closed")


def inject(events, *, fail_at=None, stop_at=None, event=None):
    def load(name):
        events.append(name)
        if event is not None and name == stop_at:
            event.set()
        if name == fail_at:
            raise ImportError("C:/private/user/model")
        if name == "cv2":
            return SimpleNamespace()
        if name != "mediapipe":
            raise AssertionError("unexpected module")
        def create(options):
            if fail_at == "tracker":
                raise RuntimeError("C:/private/tracker.dll")
            events.append("tracker_create")
            return FakeTracker(events)
        return SimpleNamespace(tasks=SimpleNamespace(
            BaseOptions=lambda **kw: kw,
            vision=SimpleNamespace(
                HandLandmarkerOptions=lambda **kw: kw,
                RunningMode=SimpleNamespace(VIDEO="video"),
                HandLandmarker=SimpleNamespace(create_from_options=create))))
    return load


class G177IsolationTests(unittest.TestCase):
    def run_fake(self, profile="both", *, valid=True, fail_at=None,
                 lock=None, listener=None, importer=None):
        events = []
        out = io.StringIO()
        with patch("builtins.input", return_value=TOKEN), redirect_stdout(out):
            result = main(
                ["--offline-g15-isolation", profile],
                importer=importer or inject(events, fail_at=fail_at),
                model_checker=lambda path: valid,
                lock_run=lock or (lambda action: action()),
                stop_thread=listener or (lambda reader, event: None))
        return result, out.getvalue(), events

    def test_wrong_argv_fails_before_consent_or_import(self):
        with patch("builtins.input", side_effect=AssertionError("stdin used")):
            self.assertEqual(main([]), 2)
            self.assertEqual(main(["--offline-g15-isolation", "unknown"]), 2)
            self.assertEqual(main(["--offline-g15-isolation", "both", "--camera"]), 2)

    def test_wrong_probe_token_is_not_g15_consent(self):
        with patch("builtins.input", return_value="IZINKAN KONTROL GESTUR DESKTOP G15"):
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["--offline-g15-isolation", "both"],
                                      importer=lambda _: self.fail("import")), 1)
        self.assertIn("phase=probe_denied", out.getvalue())

    def test_eof_denies_before_model_or_input_lock(self):
        with patch("builtins.input", side_effect=EOFError):
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["--offline-g15-isolation", "input_lock"],
                                      lock_run=lambda _: self.fail("lock")), 1)
        self.assertIn("phase=probe_denied", out.getvalue())

    def test_stop_listener_profile_creates_listener_before_cv2(self):
        events = []
        def listener(reader, stop):
            events.append("listener_created")
        out = io.StringIO()
        with patch("builtins.input", return_value=TOKEN), redirect_stdout(out):
            result = main(["--offline-g15-isolation", "stop_listener"],
                          importer=inject(events), model_checker=lambda _: True,
                          stop_thread=listener)
        self.assertEqual(result, 0)
        self.assertEqual(events[:2], ["listener_created", "cv2"])
        self.assertIn("phase=stop_listener_started", out.getvalue())
        self.assertNotIn("phase=lock_acquired", out.getvalue())

    def test_lock_profile_calls_lock_before_cv2_without_listener(self):
        events = []
        def lock(action):
            events.append("lock_enter")
            return action()
        out = io.StringIO()
        with patch("builtins.input", return_value=TOKEN), redirect_stdout(out):
            result = main(["--offline-g15-isolation", "input_lock"],
                          importer=inject(events), model_checker=lambda _: True,
                          lock_run=lock,
                          stop_thread=lambda *a: self.fail("listener"))
        self.assertEqual(result, 0)
        self.assertEqual(events[:2], ["lock_enter", "cv2"])
        self.assertIn("phase=lock_acquired", out.getvalue())
        self.assertNotIn("phase=stop_listener_started", out.getvalue())

    def test_both_profile_preserves_real_g15_order_and_closes_model(self):
        events = []
        def listener(reader, stop):
            events.append("listener_created")
        def lock(action):
            events.append("lock_enter")
            return action()
        out = io.StringIO()
        with patch("builtins.input", return_value=TOKEN), redirect_stdout(out):
            result = main(["--offline-g15-isolation", "both"],
                          importer=inject(events), model_checker=lambda _: True,
                          lock_run=lock, stop_thread=listener)
        self.assertEqual(result, 0)
        self.assertEqual(events, ["listener_created", "lock_enter", "cv2",
                                  "mediapipe", "tracker_create",
                                  "tracker_enter", "tracker_closed"])
        stages = ["stop_listener_started", "lock_acquired", "opencv_loading",
                  "opencv_ready", "mediapipe_loading", "mediapipe_ready",
                  "landmarker_closed"]
        text = out.getvalue()
        self.assertEqual([text.index(x) for x in stages],
                         sorted(text.index(x) for x in stages))

    def test_invalid_model_does_not_import_or_open_camera(self):
        code, out, events = self.run_fake(valid=False)
        self.assertEqual(code, 3)
        self.assertIn("phase=model_invalid", out)
        self.assertEqual(events, [])

    def test_denied_input_lock_fails_before_import(self):
        def deny(fn):
            raise InputLockDenied("PRIVATE_TMP_LOCK_PATH")
        code, out, events = self.run_fake(lock=deny)
        self.assertEqual(code, 4)
        self.assertEqual(events, [])
        self.assertIn("phase=lock_denied", out)
        self.assertNotIn("PRIVATE_TMP_LOCK_PATH", out)

    def test_stop_listener_already_stopped_never_imports(self):
        def listener(reader, event):
            event.set()
        code, out, events = self.run_fake(listener=listener)
        self.assertEqual(code, 5)
        self.assertEqual(events, [])
        self.assertIn("phase=stop_requested", out)

    def test_stop_during_cv2_import_skips_mediapipe(self):
        events = []
        def wrapper(name):
            events.append(name)
            if name == "cv2":
                raise ImportError("PRIVATE_PATH")
            self.fail("mediapipe should not be loaded")
        code, out, _ = self.run_fake(importer=wrapper)
        self.assertEqual(code, 1)
        self.assertEqual(events, ["cv2"])
        self.assertIn("phase=dependency_or_model_failed", out)
        self.assertNotIn("PRIVATE_PATH", out)

    def test_native_tracker_error_is_sanitized(self):
        code, out, events = self.run_fake(fail_at="tracker")
        self.assertEqual(code, 1)
        self.assertEqual(events[:2], ["cv2", "mediapipe"])
        self.assertIn("phase=dependency_or_model_failed", out)
        self.assertNotIn("C:/private", out)


if __name__ == "__main__":
    unittest.main()
