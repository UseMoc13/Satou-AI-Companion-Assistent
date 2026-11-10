"""S6e.1 safe console capture tests (offline, no microphone/LLM)."""
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from scripts.record_voice_profile import run_recording, _write_console_line


class RecorderTests(unittest.TestCase):
    def test_merged_stderr_keeps_warning_as_plain_output(self):
        child = MagicMock()
        child.stdout = io.StringIO("[Satou] Siap\nRequestsDependencyWarning: incompatible\n")
        child.wait.return_value = 0
        child.poll.return_value = 0
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "recording.log"
            display = io.StringIO()
            with patch("scripts.record_voice_profile.subprocess.Popen", return_value=child) as popen, \
                 patch("sys.stdout", display):
                status = run_recording(target)
            self.assertEqual(status, 0)
            self.assertTrue(child.stdout.closed)
            self.assertEqual(display.getvalue(), target.read_text(encoding="utf-8"))
            self.assertIn("RequestsDependencyWarning:", display.getvalue())
            self.assertEqual(popen.call_args.kwargs["stderr"], __import__("subprocess").STDOUT)
            self.assertIsNone(popen.call_args.kwargs["stdin"])
            self.assertEqual(popen.call_args.kwargs["encoding"], "utf-8")
            self.assertEqual(popen.call_args.kwargs["env"]["PYTHONIOENCODING"], "utf-8:backslashreplace")

    def test_unicode_output_is_preserved_in_raw_log(self):
        child = MagicMock()
        response = "Satou [stream] > Halo 😊 ภาษาไทย 中文\n"
        child.stdout = io.StringIO(response)
        child.wait.return_value = 0
        child.poll.return_value = 0
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "unicode.log"
            with patch("scripts.record_voice_profile.subprocess.Popen", return_value=child), \
                 patch("sys.stdout", io.StringIO()):
                self.assertEqual(run_recording(target), 0)
            self.assertEqual(target.read_text(encoding="utf-8"), response)

    def test_console_fallback_does_not_abort_voice_output(self):
        stream = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict", write_through=True)
        with patch("sys.stdout", stream):
            _write_console_line("Halo 😊 中文\n")
        self.assertIn(b"\\\\U0001f60a", stream.buffer.getvalue())
        self.assertIn(b"\\\\u4e2d", stream.buffer.getvalue())

    def test_existing_private_log_never_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "recording.log"
            target.write_text("PRIVATE ORIGINAL", encoding="utf-8")
            with patch("scripts.record_voice_profile.subprocess.Popen") as popen:
                with self.assertRaises(FileExistsError):
                    run_recording(target)
            popen.assert_not_called()
            self.assertEqual(target.read_text(encoding="utf-8"), "PRIVATE ORIGINAL")


if __name__ == "__main__":
    unittest.main()
