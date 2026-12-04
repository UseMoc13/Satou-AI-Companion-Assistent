"""Exercise idle shutdown against the real worker protocol and a fake ONNX model."""
import contextlib
import io
from pathlib import Path
import re
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.voice import supertonic_backend as backend


class SupertonicIdleTests(unittest.TestCase):
    def test_idle_reaps_worker_and_next_use_restarts_it(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder)
            (source / "py").mkdir()
            (source / "py" / "soundfile.py").write_text("", encoding="utf-8")
            (source / "py" / "helper.py").write_text(
                "def load_text_to_speech(*args, **kwargs):\n"
                "    return bytearray(b'x' * (20 * 1024 * 1024))\n"
                "def load_voice_style(*args, **kwargs):\n"
                "    return None\n", encoding="utf-8")
            worker = backend._Worker()
            self.addCleanup(worker.close)
            settings = SimpleNamespace()
            cancel = threading.Event()
            with patch.object(backend, "configuration",
                              return_value=(Path(sys.executable), source, source, "F1")):
                with worker._lock:
                    worker._start(settings, cancel, 10)
                proc = worker._proc
                self.assertIsNotNone(proc)
                now = time.monotonic()
                self.assertFalse(worker.reap_if_idle(0, idle=True, now=now + 100))
                self.assertFalse(worker.reap_if_idle(30, idle=False, now=now + 1))
                self.assertFalse(worker.reap_if_idle(30, idle=True, now=now + 29))
                self.assertIsNone(proc.poll())
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    worker.reap_if_idle(30, idle=True, now=now + 32)
                    self.assertEqual(proc.wait(timeout=10), 0)
                    if worker._reader is not None:
                        worker._reader.join(timeout=2)
                    worker.reap_if_idle(30, idle=True, now=now + 34)
                self.assertIsNone(worker._proc)
                self.assertIn("idle worker exited", output.getvalue())
                if sys.platform == "win32":
                    match = re.search(r"working_set_before_exit=([0-9.]+) MiB", output.getvalue())
                    self.assertIsNotNone(match)
                    self.assertGreaterEqual(float(match.group(1)), 20)
                with worker._lock:
                    worker._start(settings, cancel, 10)
                self.assertIsNot(worker._proc, proc)
                self.assertIsNone(worker._proc.poll())
                worker.close()


if __name__ == "__main__":
    unittest.main()
