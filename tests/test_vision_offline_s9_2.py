"""S9.2: no real screenshots or network requests in regression tests."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.vision_offline_benchmark_s9_2 import validate_image, validate_local_url, ask_local_vision


class VisionBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "workspace"
        self.folder = self.root / "screenshots"
        self.folder.mkdir(parents=True)
        self.image = self.folder / "sample.png"
        self.image.write_bytes(b"\x89PNG\r\n\x1a\n" + b"local-test")

    def test_accepts_only_selected_workspace_png(self):
        self.assertEqual(validate_image(str(self.image), self.root), self.image.resolve())

    def test_refuses_outside_workspace_even_if_png(self):
        outside = Path(self.temp.name) / "sensitive.png"
        outside.write_bytes(self.image.read_bytes())
        with self.assertRaisesRegex(ValueError, "workspace/screenshots"):
            validate_image(str(outside), self.root)

    def test_refuses_bad_png_signature_and_empty_file(self):
        self.image.write_bytes(b"not a png")
        with self.assertRaisesRegex(ValueError, "PNG"):
            validate_image(str(self.image), self.root)
        self.image.write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "kosong"):
            validate_image(str(self.image), self.root)

    def test_refuses_oversized_png(self):
        with self.image.open("wb") as stream:
            stream.truncate(8 * 1024 * 1024 + 1)
        with self.assertRaisesRegex(ValueError, "8 MiB"):
            validate_image(str(self.image), self.root)

    def test_only_loopback_http_is_allowed(self):
        self.assertEqual(validate_local_url("http://127.0.0.1:11434"), "http://127.0.0.1:11434")
        self.assertEqual(validate_local_url("http://localhost:11434/"), "http://localhost:11434")
        for url in ["https://example.com:11434", "http://8.8.8.8:11434",
                    "http://localhost:11434/redirect", "http://user:pass@localhost:11434",
                    "http://localhost", "file:///tmp/local"]:
            with self.subTest(url=url), self.assertRaises(ValueError):
                validate_local_url(url)

    def test_refuses_invalid_model_before_network(self):
        with patch("scripts.vision_offline_benchmark_s9_2.build_opener") as opener:
            with self.assertRaises(ValueError):
                ask_local_vision(self.image, "../model", "http://127.0.0.1:11434")
        opener.assert_not_called()

    def test_rejects_invalid_vision_runtime_options_before_network(self):
        with patch("scripts.vision_offline_benchmark_s9_2.build_opener") as opener:
            with self.assertRaisesRegex(ValueError, "num_predict"):
                ask_local_vision(self.image, "gemma3:4b", "http://127.0.0.1:11434",
                                 num_predict=1000)
            with self.assertRaisesRegex(ValueError, "keep_alive"):
                ask_local_vision(self.image, "gemma3:4b", "http://127.0.0.1:11434",
                                 keep_alive="999h")
        opener.assert_not_called()

    def test_lowercase_approval_does_not_invoke_model(self):
        from scripts.vision_offline_benchmark_s9_2 import main
        with patch("scripts.vision_offline_benchmark_s9_2.Settings") as settings:
            settings.return_value.screen_capture_enabled = True
            settings.return_value.workspace = self.root
            with patch("builtins.input", return_value="ya"):
                with patch("scripts.vision_offline_benchmark_s9_2.ask_local_vision") as model:
                    self.assertEqual(main(["--image", str(self.image)]), 0)
        model.assert_not_called()

    def test_denial_does_not_invoke_model(self):
        from scripts.vision_offline_benchmark_s9_2 import main
        with patch("scripts.vision_offline_benchmark_s9_2.Settings") as settings:
            settings.return_value.screen_capture_enabled = True
            settings.return_value.workspace = self.root
            with patch("builtins.input", return_value="tidak"):
                with patch("scripts.vision_offline_benchmark_s9_2.ask_local_vision") as model:
                    self.assertEqual(main(["--image", str(self.image)]), 0)
        model.assert_not_called()

    def test_exact_approval_invokes_model_once(self):
        from scripts.vision_offline_benchmark_s9_2 import main
        with patch("scripts.vision_offline_benchmark_s9_2.Settings") as settings:
            settings.return_value.screen_capture_enabled = True
            settings.return_value.workspace = self.root
            with patch("builtins.input", return_value="YA"):
                with patch("scripts.vision_offline_benchmark_s9_2.ask_local_vision", return_value=("ok", 0.1, {})) as model:
                    self.assertEqual(main(["--image", str(self.image)]), 0)
        model.assert_called_once()


if __name__ == "__main__":
    unittest.main()
