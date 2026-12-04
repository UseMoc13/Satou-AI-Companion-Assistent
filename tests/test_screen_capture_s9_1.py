"""S9.1 screenshot privacy, safety and CLI approval tests (no real screen captured)."""
import io
import tempfile
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from satou.tools.screen_capture import ScreenCaptureError, capture_primary_screen


class ScreenCaptureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Path(self.temp.name) / "workspace"

    def test_off_by_default_never_imports_capture_backend(self):
        with patch("satou.tools.screen_capture.sys.platform", "win32"):
            with self.assertRaisesRegex(ScreenCaptureError, "dinonaktifkan"):
                capture_primary_screen(self.workspace, enabled=False)
        self.assertFalse(self.workspace.exists())

    def test_unsupported_os_is_rejected_before_import(self):
        with patch("satou.tools.screen_capture.sys.platform", "linux"):
            with self.assertRaisesRegex(ScreenCaptureError, "Windows"):
                capture_primary_screen(self.workspace, enabled=True)
        self.assertFalse(self.workspace.exists())

    def test_creates_local_png_only_after_explicit_call(self):
        fake_image = MagicMock()
        fake_image.save.side_effect = lambda stream, format: stream.write(b"PNG-FAKE")
        image_grab = types.ModuleType("PIL.ImageGrab")
        image_grab.grab = MagicMock(return_value=fake_image)
        pillow = types.ModuleType("PIL")
        pillow.ImageGrab = image_grab
        with patch("satou.tools.screen_capture.sys.platform", "win32"):
            with patch.dict("sys.modules", {"PIL": pillow, "PIL.ImageGrab": image_grab}):
                output = capture_primary_screen(self.workspace, enabled=True)
        self.assertEqual(output.parent, (self.workspace / "screenshots").resolve())
        self.assertEqual(output.read_bytes(), b"PNG-FAKE")
        image_grab.grab.assert_called_once_with(all_screens=False)
        fake_image.close.assert_called_once()

    def test_capture_failure_removes_partial_output(self):
        fake_image = MagicMock()
        def fail_save(stream, format):
            stream.write(b"partial")
            raise OSError("capture failed")
        fake_image.save.side_effect = fail_save
        image_grab = types.ModuleType("PIL.ImageGrab")
        image_grab.grab = MagicMock(return_value=fake_image)
        pillow = types.ModuleType("PIL")
        pillow.ImageGrab = image_grab
        with patch("satou.tools.screen_capture.sys.platform", "win32"):
            with patch.dict("sys.modules", {"PIL": pillow, "PIL.ImageGrab": image_grab}):
                with self.assertRaisesRegex(ScreenCaptureError, "Gagal"):
                    capture_primary_screen(self.workspace, enabled=True)
        self.assertEqual(list((self.workspace / "screenshots").iterdir()), [])

    def test_symlink_folder_rejected(self):
        self.workspace.mkdir(parents=True)
        other = Path(self.temp.name) / "other"
        other.mkdir()
        try:
            (self.workspace / "screenshots").symlink_to(other, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Directory symlink creation unavailable")
        with patch("satou.tools.screen_capture.sys.platform", "win32"):
            with self.assertRaisesRegex(ScreenCaptureError, "symbolic link"):
                capture_primary_screen(self.workspace, enabled=True)
        self.assertEqual(list(other.iterdir()), [])


class ScreenCliTests(unittest.TestCase):
    def test_screen_capture_disabled_does_not_prompt(self):
        from satou.cli import handle_command
        ai = SimpleNamespace(settings=SimpleNamespace(screen_capture_enabled=False))
        with patch("builtins.input", side_effect=AssertionError("should not prompt")):
            self.assertTrue(handle_command("/screen capture", ai))

    def test_denial_never_captures(self):
        from satou.cli import handle_command
        ai = SimpleNamespace(settings=SimpleNamespace(screen_capture_enabled=True))
        with patch("builtins.input", return_value="tidak"):
            with patch("satou.tools.screen_capture.capture_primary_screen") as cap:
                self.assertTrue(handle_command("/screen capture", ai))
        cap.assert_not_called()

    def test_exact_uppercase_approval_required(self):
        from satou.cli import handle_command
        ai = SimpleNamespace(settings=SimpleNamespace(screen_capture_enabled=True))
        with patch("builtins.input", return_value="ya"):
            with patch("satou.tools.screen_capture.capture_primary_screen") as cap:
                self.assertTrue(handle_command("/screen capture", ai))
        cap.assert_not_called()

    def test_approval_captures_once(self):
        from satou.cli import handle_command
        ai = SimpleNamespace(settings=SimpleNamespace(screen_capture_enabled=True, workspace=Path("workspace")))
        with patch("builtins.input", return_value="YA"):
            with patch("satou.tools.screen_capture.capture_primary_screen", return_value=Path("workspace/screenshots/example.png")) as cap:
                self.assertTrue(handle_command("/screen capture", ai))
        cap.assert_called_once_with(Path("workspace"), enabled=True)


if __name__ == "__main__":
    unittest.main()
