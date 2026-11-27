"""G19.6 offline-only fresh-frame capture, concurrency and safety tests.

All cameras/frames/cursors are fakes. Never opens a webcam, sends SendInput,
reads the screen, touches user files, records audio or calls the cloud.
"""
from __future__ import annotations

from threading import Event, Lock
from unittest.mock import patch
import time
import unittest

from satou.control.gesture_latest_frame_g196 import (
    LatestFrameCapture, FreshFrame, FRAME_STALL_SECONDS,
    FRAME_STARTUP_SECONDS, FRAME_STALE_SECONDS, MAX_FAILED_READS,
)
from satou.control.gesture_preview_pacing_g194 import FramePerformance


def eventually(predicate, seconds=.8):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(.005)
    return predicate()


class FakeCamera:
    def __init__(self, *, failures=False, throws=False, blocked=None):
        self.reads = 0
        self.releases = 0
        self.failures = failures
        self.throws = throws
        self.blocked = blocked
        self.entered = Event()
        self.guard = Lock()

    def read(self):
        self.entered.set()
        if self.blocked is not None:
            self.blocked.wait(1.0)
        with self.guard:
            self.reads += 1
            n = self.reads
        if self.throws:
            raise OSError("fake capture error")
        return (False, None) if self.failures else (True, n)

    def release(self):
        self.releases += 1


class G196LatestFrameTests(unittest.TestCase):
    def build(self, camera=None):
        cam = camera or FakeCamera()
        worker = LatestFrameCapture(cam)
        self.addCleanup(worker.stop)
        return cam, worker

    def test_camera_is_never_started_on_construct(self):
        cam, source = self.build()
        self.assertEqual(cam.reads, 0)
        self.assertEqual(source.pending_count, 0)
        self.assertIsNone(source.take(0))
        self.assertFalse(source.failed)

    def test_one_slot_replaces_old_frames_instead_of_queueing(self):
        cam, source = self.build()
        source.start()
        self.assertTrue(eventually(lambda: source.reads >= 15))
        self.assertEqual(source.pending_count, 1)
        self.assertGreater(source.dropped, 0)
        self.assertLessEqual(source.dropped, source.reads)
        sample = source.take(0)
        self.assertIsInstance(sample, FreshFrame)
        self.assertGreaterEqual(sample.image, 15)
        self.assertLessEqual(sample.image, source.reads)
        self.assertEqual(source.pending_count, 0)

    def test_consumer_never_gets_the_same_frame_twice(self):
        _, source = self.build()
        source.start()
        self.assertTrue(eventually(lambda: source.reads >= 2))
        sample = source.take(0)
        self.assertIsNotNone(sample)
        later = source.take(0)
        if later is None:
            self.assertTrue(eventually(
                lambda: source.pending_count == 1))
            later = source.take(0)
        self.assertGreater(later.image, sample.image)

    def test_three_capture_failures_fail_closed(self):
        cam, source = self.build(FakeCamera(failures=True))
        source.start()
        self.assertTrue(eventually(lambda: source.failed))
        self.assertEqual(cam.reads, MAX_FAILED_READS)
        self.assertIsNone(source.take(0))
        self.assertTrue(source.stop())
        self.assertEqual(cam.releases, 0)

    def test_camera_exception_becomes_fixed_failed_state(self):
        cam, source = self.build(FakeCamera(throws=True))
        source.start()
        self.assertTrue(eventually(lambda: source.failed))
        self.assertEqual(cam.reads, MAX_FAILED_READS)
        self.assertTrue(source.stop())

    def test_no_native_releases_from_capture_worker(self):
        cam, source = self.build()
        source.start()
        self.assertTrue(eventually(lambda: source.reads >= 2))
        self.assertTrue(source.stop())
        self.assertEqual(cam.releases, 0)
        cam.release()  # only the owner runtime may release after join
        self.assertEqual(cam.releases, 1)

    def test_stop_with_blocked_native_read_reports_timeout(self):
        gate = Event()
        cam, source = self.build(FakeCamera(blocked=gate))
        source.start()
        self.assertTrue(cam.entered.wait(.6))  # read is blocked
        self.assertFalse(source.stop(.01))
        self.assertEqual(cam.releases, 0)
        gate.set()
        self.assertTrue(source.stop(.4))

    def test_stopped_source_cannot_restart(self):
        _, source = self.build()
        source.start()
        self.assertTrue(source.stop())
        with self.assertRaises(RuntimeError):
            source.start()
        self.assertIsNone(source.take(0))

    def test_invalid_arguments_fail_before_camera_read(self):
        with self.assertRaises(ValueError):
            LatestFrameCapture(object())
        _, source = self.build()
        for invalid in (True, -1, .5, "0.02"):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    source.take(invalid)
        self.assertEqual(source.reads, 0)

    def test_frame_age_and_stall_budget_are_bounded(self):
        self.assertLess(FRAME_STALE_SECONDS, FRAME_STALL_SECONDS)
        self.assertGreaterEqual(FRAME_STALE_SECONDS, .10)
        self.assertLessEqual(FRAME_STALL_SECONDS, 1.5)
        self.assertGreater(FRAME_STARTUP_SECONDS, FRAME_STALL_SECONDS)
        self.assertLessEqual(FRAME_STARTUP_SECONDS, 2.5)

    def test_numeric_dropped_count_never_contains_frames(self):
        metrics = FramePerformance()
        metrics.record(100, 5, 1, 12, dropped_frames=9)
        metrics.record(130, 5, 1, 11, dropped_frames=1_000_000)
        summary = metrics.status("hidden")
        self.assertIn("drops=999999", summary)
        self.assertNotIn("image", summary)
        metrics.record(160, 5, 1, 11, dropped_frames=True)
        self.assertEqual(metrics.last_ms, 130)

    def test_failed_async_reader_falls_back_only_before_gate_is_armed(self):
        import test_c16_g14_three_gesture_desktop as fake
        from satou.control.gesture_runtime_g14 import run_g14
        from satou.control.gesture_tuning_g15 import GestureTuning

        fixture = fake.G14MockRuntimeTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)

        class FaultedReader:
            attempts = 0
            def __init__(self, camera):
                self.camera = camera
            def start(self):
                FaultedReader.attempts += 1
            def take(self, timeout_s=0.02):
                return None
            @property
            def failed(self):
                return True
            def stop(self, timeout_s=.4):
                return True
            @property
            def dropped(self):
                return 0

        class StopAfter:
            def __init__(self):
                self.calls = 0
            def is_set(self):
                self.calls += 1
                return self.calls >= 60

        with patch("satou.control.gesture_runtime_g14.sys.platform", "win32"), \
             patch("satou.control.gesture_runtime_g14.GestureWindowsCursor",
                   return_value=fixture.cursor), \
             patch("satou.control.gesture_runtime_g14.LatestFrameCapture",
                   FaultedReader):
            result = run_g14(
                control=fixture.owner, lease=fixture.lease, approved=True,
                speed="balanced", tuning=GestureTuning(preview_enabled=False),
                cv2_module=fixture.cv, mp_module=fixture.mp,
                model_path=fixture.model, clock=time.monotonic,
                stop_requested=StopAfter())
        self.assertEqual(FaultedReader.attempts, 1)
        self.assertGreater(fixture.cv.capture.reads, 0)
        self.assertEqual(result.reason, "operator_stop")
        self.assertTrue(fixture.cv.capture.released)

    def test_native_worker_mock_runtime_respects_stop_and_release(self):
        # Simulate the Windows choice with only mocked OpenCV, MediaPipe,
        # gesture cursor and model. NO actual OS input or webcam.
        import test_c16_g14_three_gesture_desktop as fake
        from satou.control.gesture_runtime_g14 import run_g14
        from satou.control.gesture_tuning_g15 import GestureTuning

        fixture = fake.G14MockRuntimeTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)

        class StopAfter:
            def __init__(self):
                self.calls = 0
            def is_set(self):
                self.calls += 1
                return self.calls >= 80

        with patch("satou.control.gesture_runtime_g14.sys.platform", "win32"), \
             patch("satou.control.gesture_runtime_g14.GestureWindowsCursor",
                   return_value=fixture.cursor):
            result = run_g14(
                control=fixture.owner, lease=fixture.lease, approved=True,
                speed="balanced", tuning=GestureTuning(preview_enabled=False),
                cv2_module=fixture.cv, mp_module=fixture.mp,
                model_path=fixture.model, clock=time.monotonic,
                stop_requested=StopAfter())
        self.assertEqual(result.reason, "operator_stop")
        self.assertGreater(result.frames, 0)
        self.assertEqual(fixture.cv.windows, 0)
        self.assertTrue(fixture.cv.capture.released)
        self.assertTrue(fixture.mp.tracker.closed)


if __name__ == "__main__":
    unittest.main()
