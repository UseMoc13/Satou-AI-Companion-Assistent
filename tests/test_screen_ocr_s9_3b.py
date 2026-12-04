"""S9.3-B offline OCR tests: synthetic PNG headers, mock subprocess, no OCR launch."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from satou.tools.screen_ocr import LocalOCRError, extract_text, resolve_tesseract
from scripts.screen_ocr_benchmark_s9_3b import main


class OCRTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.workspace = Path(self.tmp.name) / "workspace"
        self.folder = self.workspace / "screenshots"
        self.folder.mkdir(parents=True)
        self.image = self.folder / "test.png"
        self.image.write_bytes(b"\x89PNG\r\n\x1a\n" + b"synthetic-test")
        self.exe = Path(self.tmp.name) / "tesseract.exe"
        self.exe.write_bytes(b"mock-executable")

    def test_explicit_binary_path(self):
        self.assertEqual(resolve_tesseract(str(self.exe)), self.exe.resolve())

    def test_invalid_binary_fails(self):
        with self.assertRaises(LocalOCRError):
            resolve_tesseract(str(self.image))

    def test_bounded_ocr_output_and_safe_subprocess(self):
        result = SimpleNamespace(returncode=0, stdout=b" test line \r\n \r\n next line\n", stderr=b"")
        with patch("satou.tools.screen_ocr.subprocess.run", return_value=result) as run:
            text, elapsed = extract_text(self.image, self.exe, language="eng", psm=11)
        self.assertEqual(text, "test line\nnext line")
        self.assertGreaterEqual(elapsed, 0)
        kwargs = run.call_args.kwargs
        self.assertIs(kwargs["shell"], False)
        self.assertEqual(run.call_args.args[0][1:3], [str(self.image), "stdout"])

    def test_ocr_failure_does_not_show_stderr(self):
        with patch("satou.tools.screen_ocr.subprocess.run",
                   return_value=SimpleNamespace(returncode=1, stdout=b"",
                                                stderr=b"private file path")):
            with self.assertRaisesRegex(LocalOCRError, "kode 1") as context:
                extract_text(self.image, self.exe)
        self.assertNotIn("private", str(context.exception))

    def test_timeout_is_sanitized(self):
        import subprocess
        with patch("satou.tools.screen_ocr.subprocess.run",
                   side_effect=subprocess.TimeoutExpired("mock", 1)):
            with self.assertRaisesRegex(LocalOCRError, "batas waktu"):
                extract_text(self.image, self.exe)

    def test_invalid_language_psm_and_timeout_rejected(self):
        for args in ({"language": "eng;curl"}, {"psm": 99}, {"timeout": 0}):
            with self.subTest(args=args):
                with patch("satou.tools.screen_ocr.subprocess.run") as run:
                    with self.assertRaises(ValueError):
                        extract_text(self.image, self.exe, **args)
                    run.assert_not_called()

    def test_region_crop_and_scale_stays_in_memory(self):
        from io import BytesIO
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Optional Pillow not installed")
        Image.new("RGB", (240, 100), color="white").save(self.image)
        response = SimpleNamespace(returncode=0, stdout=b"test", stderr=b"")
        with patch("satou.tools.screen_ocr.subprocess.run", return_value=response) as run:
            text, elapsed = extract_text(self.image, self.exe, region="right", scale=2)
        self.assertEqual(text, "test")
        self.assertGreaterEqual(elapsed, 0)
        self.assertEqual(run.call_args.args[0][1], "stdin")
        self.assertFalse(run.call_args.kwargs["shell"])
        raw = run.call_args.kwargs["input"]
        with Image.open(BytesIO(raw)) as crop:
            self.assertEqual(crop.size, (240, 200))
        self.assertEqual(sorted(p.name for p in self.folder.iterdir()), ["test.png"])

    def test_invalid_region_and_scale_rejected_before_tesseract(self):
        with patch("satou.tools.screen_ocr.subprocess.run") as runner:
            for values in ({"region": "other"}, {"scale": 8}):
                with self.subTest(values=values), self.assertRaises(ValueError):
                    extract_text(self.image, self.exe, **values)
        runner.assert_not_called()

    def test_invalid_png_crop_returns_clean_error(self):
        with self.assertRaises(LocalOCRError):
            extract_text(self.image, self.exe, region="left", scale=2)

    def test_approved_region_forwards_options_once(self):
        with patch("scripts.screen_ocr_benchmark_s9_3b.Settings") as settings:
            settings.return_value.screen_ocr_enabled = True
            settings.return_value.workspace = self.workspace
            with patch("scripts.screen_ocr_benchmark_s9_3b.resolve_tesseract", return_value=self.exe):
                with patch("builtins.input", return_value="YA"):
                    with patch("scripts.screen_ocr_benchmark_s9_3b.extract_text",
                               return_value=("ok", 0.01)) as ocr:
                        self.assertEqual(main(["--image", str(self.image),
                                               "--region", "right", "--scale", "2"]), 0)
        self.assertEqual(ocr.call_count, 1)
        self.assertEqual(ocr.call_args.kwargs["region"], "right")
        self.assertEqual(ocr.call_args.kwargs["scale"], 2)

    def test_disabled_ocr_never_prompts(self):
        with patch("scripts.screen_ocr_benchmark_s9_3b.Settings") as settings:
            settings.return_value.screen_ocr_enabled = False
            with patch("builtins.input", side_effect=AssertionError("prompt must not run")):
                with self.assertRaises(SystemExit):
                    main(["--image", str(self.image)])

    def test_denial_does_not_run_ocr(self):
        with patch("scripts.screen_ocr_benchmark_s9_3b.Settings") as settings:
            settings.return_value.screen_ocr_enabled = True
            settings.return_value.workspace = self.workspace
            with patch("scripts.screen_ocr_benchmark_s9_3b.resolve_tesseract", return_value=self.exe):
                with patch("builtins.input", return_value="tidak"):
                    with patch("scripts.screen_ocr_benchmark_s9_3b.extract_text") as ocr:
                        self.assertEqual(main(["--image", str(self.image)]), 0)
        ocr.assert_not_called()

    def test_lowercase_approval_is_denied(self):
        with patch("scripts.screen_ocr_benchmark_s9_3b.Settings") as settings:
            settings.return_value.screen_ocr_enabled = True
            settings.return_value.workspace = self.workspace
            with patch("scripts.screen_ocr_benchmark_s9_3b.resolve_tesseract", return_value=self.exe):
                with patch("builtins.input", return_value="ya"):
                    with patch("scripts.screen_ocr_benchmark_s9_3b.extract_text") as ocr:
                        self.assertEqual(main(["--image", str(self.image)]), 0)
        ocr.assert_not_called()

    def test_approved_ocr_runs_once(self):
        with patch("scripts.screen_ocr_benchmark_s9_3b.Settings") as settings:
            settings.return_value.screen_ocr_enabled = True
            settings.return_value.workspace = self.workspace
            with patch("scripts.screen_ocr_benchmark_s9_3b.resolve_tesseract", return_value=self.exe):
                with patch("builtins.input", return_value="YA"):
                    with patch("scripts.screen_ocr_benchmark_s9_3b.extract_text",
                               return_value=("hello", 0.01)) as ocr:
                        self.assertEqual(main(["--image", str(self.image)]), 0)
        ocr.assert_called_once()

    def test_rejects_image_outside_workspace(self):
        outside = Path(self.tmp.name) / "outside.png"
        outside.write_bytes(self.image.read_bytes())
        with patch("scripts.screen_ocr_benchmark_s9_3b.Settings") as settings:
            settings.return_value.screen_ocr_enabled = True
            settings.return_value.workspace = self.workspace
            with patch("scripts.screen_ocr_benchmark_s9_3b.extract_text") as ocr:
                with self.assertRaises(SystemExit):
                    main(["--image", str(outside)])
        ocr.assert_not_called()


if __name__ == "__main__":
    unittest.main()
