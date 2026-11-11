"""Screen Tools v1 tests: no real screenshots, Tk windows, or OCR processes."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from satou.tools.screen_crop import ScreenCropError, normalize_rect, capture_screen_crop


class CropGeometryTests(unittest.TestCase):
    def test_reverse_drag_normalized(self):
        self.assertEqual(normalize_rect((220, 160), (50, 20), 300, 200), (50, 20, 220, 160))

    def test_outside_drag_clamped(self):
        self.assertEqual(normalize_rect((-30, 10), (10000, 200), 400, 300),
                         (0, 10, 400, 200))

    def test_tiny_drag_rejected(self):
        with self.assertRaises(ValueError):
            normalize_rect((10, 10), (15, 30), 400, 300)

    def test_invalid_geometry_rejected(self):
        with self.assertRaises(ValueError):
            normalize_rect((0, 0), (40, 40), 0, 300)

    def test_disabled_crop_does_not_read_screen(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch("satou.tools.screen_crop.sys.platform", "win32"):
                with self.assertRaises(ScreenCropError):
                    capture_screen_crop(Path(tmp), enabled=False)

    def test_non_windows_does_not_read_screen(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch("satou.tools.screen_crop.sys.platform", "linux"):
                with self.assertRaises(ScreenCropError):
                    capture_screen_crop(Path(tmp), enabled=True)


class CropCliTests(unittest.TestCase):
    def setUp(self):
        self.ai = SimpleNamespace(settings=SimpleNamespace(
            screen_capture_enabled=True,
            screen_ocr_enabled=True,
            workspace=Path("workspace"),
        ))

    def test_disabled_before_prompt(self):
        from satou.cli import handle_command
        self.ai.settings.screen_capture_enabled = False
        with patch("builtins.input", side_effect=AssertionError("must not prompt")):
            with patch("satou.tools.screen_crop.capture_screen_crop") as capture:
                self.assertTrue(handle_command("/screen crop", self.ai))
        capture.assert_not_called()

    def test_denied_crop_never_captures(self):
        from satou.cli import handle_command
        for answer in ("", "tidak", "ya"):
            with self.subTest(answer=answer):
                with patch("builtins.input", return_value=answer):
                    with patch("satou.tools.screen_crop.capture_screen_crop") as capture:
                        self.assertTrue(handle_command("/screen crop", self.ai))
                capture.assert_not_called()

    def test_approved_crop_captures_once(self):
        from satou.cli import handle_command
        with patch("builtins.input", return_value="YA"):
            with patch("satou.tools.screen_crop.capture_screen_crop",
                       return_value=Path("workspace/screenshots/crop.png")) as capture:
                self.assertTrue(handle_command("/screen crop", self.ai))
        capture.assert_called_once_with(Path("workspace"), enabled=True)

    def test_esc_does_not_run_ocr(self):
        from satou.cli import handle_command
        with patch("builtins.input", return_value="YA"):
            with patch("satou.tools.screen_crop.capture_screen_crop", return_value=None):
                with patch("satou.tools.screen_ocr.extract_text") as extract:
                    self.assertTrue(handle_command("/screen crop-ocr", self.ai))
        extract.assert_not_called()

    def test_ocr_requires_separate_setting(self):
        from satou.cli import handle_command
        self.ai.settings.screen_ocr_enabled = False
        with patch("builtins.input", side_effect=AssertionError("must not prompt")):
            with patch("satou.tools.screen_crop.capture_screen_crop") as capture:
                self.assertTrue(handle_command("/screen crop-ocr", self.ai))
        capture.assert_not_called()

    def test_approved_crop_ocr_calls_local_runner(self):
        from satou.cli import handle_command
        sample = Path("workspace/screenshots/crop.png")
        binary = Path("C:/Program Files/Tesseract-OCR/tesseract.exe")
        with patch("builtins.input", return_value="YA"):
            with patch("satou.tools.screen_crop.capture_screen_crop", return_value=sample):
                with patch("satou.tools.screen_ocr.resolve_tesseract", return_value=binary):
                    with patch("satou.tools.screen_ocr.extract_text", return_value=("hello", 0.3)) as ocr:
                        self.assertTrue(handle_command("/screen crop-ocr", self.ai))
        ocr.assert_called_once_with(sample, binary, language="eng", psm=6)


if __name__ == "__main__":
    unittest.main()
