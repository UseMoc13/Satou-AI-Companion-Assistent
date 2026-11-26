"""G7 cooperative OS-input lock: NO webcam, mouse actions, cloud or keys."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from satou.control.desktop_input_lock_g7 import (
    DesktopInputLock, InputLockDenied, run_with_input_lock,
)


class LockTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "single.input.lock"

    def lock(self):
        return DesktopInputLock(self.path)

    def test_one_owner_and_second_denied(self):
        first, second = self.lock(), self.lock()
        self.assertTrue(first.acquire())
        self.assertFalse(second.acquire())
        self.assertFalse(second.held)
        first.release()

    def test_released_lock_can_be_reacquired(self):
        first, second = self.lock(), self.lock()
        self.assertTrue(first.acquire())
        first.release()
        self.assertTrue(second.acquire())
        second.release()

    def test_context_cleanup_on_exception(self):
        with self.assertRaisesRegex(RuntimeError, "synthetic"):
            with self.lock():
                raise RuntimeError("synthetic")
        recovered = self.lock()
        self.assertTrue(recovered.acquire())
        recovered.release()

    def test_release_idempotent(self):
        obj = self.lock()
        obj.release()
        self.assertTrue(obj.acquire())
        obj.release()
        obj.release()

    def test_reentrant_acquire_denied(self):
        obj = self.lock()
        self.assertTrue(obj.acquire())
        self.assertFalse(obj.acquire())
        self.assertTrue(obj.held)
        obj.release()

    def test_busy_context_yields_sanitized_reason(self):
        owner = self.lock()
        owner.acquire()
        with self.assertRaises(InputLockDenied) as raised:
            with self.lock():
                self.fail("should not enter")
        self.assertEqual(str(raised.exception), "desktop_input_busy_or_unavailable")
        self.assertNotIn(str(self.path), str(raised.exception))
        owner.release()

    def test_locked_path_never_deleted(self):
        owner = self.lock()
        self.assertTrue(owner.acquire())
        owner.release()
        self.assertTrue(self.path.exists())
        self.assertEqual(self.path.stat().st_size, 1)

    def test_normal_action_runs_once(self):
        events = []
        result = run_with_input_lock(lambda: events.append("ok") or "ok",
                                     lock_factory=self.lock)
        self.assertEqual(result, "ok")
        self.assertEqual(events, ["ok"])

    def test_busy_prevents_action(self):
        owner = self.lock()
        owner.acquire()
        calls = []
        with self.assertRaises(InputLockDenied):
            run_with_input_lock(lambda: calls.append("danger"),
                                lock_factory=self.lock)
        self.assertEqual(calls, [])
        owner.release()

    def test_action_exception_always_releases(self):
        def failing():
            raise LookupError("synthetic")
        with self.assertRaises(LookupError):
            run_with_input_lock(failing, lock_factory=self.lock)
        other = self.lock()
        self.assertTrue(other.acquire())
        other.release()

    def test_lock_failure_never_calls_action(self):
        bad = Path(self.tmp.name) / "missing_dir" / "lock"
        events = []
        with self.assertRaises(InputLockDenied):
            run_with_input_lock(lambda: events.append("called"),
                                lock_factory=lambda: DesktopInputLock(bad))
        self.assertEqual(events, [])

    def test_directory_is_rejected(self):
        obj = DesktopInputLock(self.tmp.name)
        self.assertFalse(obj.acquire())

    def test_interprocess_contention_and_release(self):
        owner = self.lock()
        self.assertTrue(owner.acquire())
        # subprocess uses only pure lock acquisition and a synthetic result,
        # proving contention across Python processes (not only instances).
        script = ("import sys; from satou.control.desktop_input_lock_g7 "
                  "import DesktopInputLock; lock=DesktopInputLock(sys.argv[1]); "
                  "ok=lock.acquire(); print('acquired' if ok else 'busy'); "
                  "lock.release()")
        def child():
            proc = subprocess.run(
                [sys.executable, "-c", script, str(self.path)],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, timeout=15, check=False)
            self.assertEqual(proc.returncode, 0, "child_process_failed")
            return proc.stdout.strip()
        try:
            self.assertEqual(child(), "busy")
        finally:
            owner.release()
        self.assertEqual(child(), "acquired")

    def test_no_user_coordinates_persisted(self):
        with self.lock():
            pass
        self.assertEqual(self.path.read_bytes(), b"\x00")


if __name__ == "__main__":
    unittest.main()
