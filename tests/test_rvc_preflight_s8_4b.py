"""S8.4-B read-only RVC preflight tests (no RVC installed)."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts.rvc_preflight import inspect_runtime


class RvcPreflightTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.python = self.root / "python.exe"
        self.python.touch()
        self.source = self.root / "rvc"
        (self.source / "infer").mkdir(parents=True)
        self.cli = self.source / "infer" / "cli.py"
        self.cli.touch()

    def test_missing_runtime_does_not_launch(self):
        self.python.unlink()
        with patch("scripts.rvc_preflight.subprocess.run") as call:
            result = inspect_runtime(self.python, self.source)
        self.assertFalse(result["ready"])
        self.assertIn("RVC Python executable", result["missing"])
        call.assert_not_called()

    def test_official_options_recognized(self):
        message = "--model --input --output --pitch --f0-method --index-rate"
        with patch("scripts.rvc_preflight.subprocess.run",
                   return_value=SimpleNamespace(returncode=0, stdout=message)) as call:
            result = inspect_runtime(self.python, self.source)
        self.assertTrue(result["ready"])
        self.assertEqual(result["unsupported"], [])
        command = call.call_args.args[0]
        self.assertEqual(command[-1], "--help")

    def test_incompatible_cli_rejected(self):
        with patch("scripts.rvc_preflight.subprocess.run",
                   return_value=SimpleNamespace(returncode=0, stdout="--input --output")):
            result = inspect_runtime(self.python, self.source)
        self.assertFalse(result["ready"])
        self.assertIn("--f0-method", result["unsupported"])

    def test_timeout_is_reported_without_traceback(self):
        import subprocess
        with patch("scripts.rvc_preflight.subprocess.run",
                   side_effect=subprocess.TimeoutExpired("rvc", 1)):
            result = inspect_runtime(self.python, self.source)
        self.assertFalse(result["ready"])
        self.assertEqual(result["error"], "TimeoutExpired")

    def test_help_failure_is_not_silently_successful(self):
        with patch("scripts.rvc_preflight.subprocess.run",
                   return_value=SimpleNamespace(returncode=1, stdout="")):
            result = inspect_runtime(self.python, self.source)
        self.assertFalse(result["ready"])
        self.assertEqual(result["error"], "CliHelpFailed")


if __name__ == "__main__":
    unittest.main()
