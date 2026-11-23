"""Focused regression tests for S9 Screen Search: selected-crop text."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.tools.screen_find_text import (
    ScreenSearchError, TextMatch, find_text_in_selected_crop,
)


class FindCropTests(unittest.TestCase):
    def test_disabled_and_unsupported_platform_fail_before_grab(self):
        with patch("satou.tools.screen_find_text.sys.platform", "win32"):
            with self.assertRaises(ScreenSearchError):
                find_text_in_selected_crop("error", enabled=False)
        with patch("satou.tools.screen_find_text.sys.platform", "linux"):
            with self.assertRaises(ScreenSearchError):
                find_text_in_selected_crop("error", enabled=True)

    def test_cancel_does_not_call_ocr_or_preview(self):
        from PIL import Image
        with Image.new("RGB", (300, 200)) as sample:
            with patch("satou.tools.screen_find_text.sys.platform", "win32"), \
                 patch("PIL.ImageGrab.grab", return_value=sample), \
                 patch("satou.tools.screen_crop.select_crop_rectangle", return_value=None), \
                 patch("satou.tools.screen_find_text.ocr_search_image") as ocr, \
                 patch("satou.tools.screen_find_text.show_highlights") as preview:
                self.assertIsNone(find_text_in_selected_crop("error", enabled=True))
                ocr.assert_not_called()
                preview.assert_not_called()

    def test_match_coordinates_shift_into_full_screen_and_preview(self):
        from PIL import Image
        with Image.new("RGB", (300, 200)) as sample:
            with patch("satou.tools.screen_find_text.sys.platform", "win32"), \
                 patch("PIL.ImageGrab.grab", return_value=sample), \
                 patch("satou.tools.screen_crop.select_crop_rectangle",
                       return_value=(60, 40, 220, 140)), \
                 patch("satou.tools.screen_find_text.ocr_search_image",
                       side_effect=[([TextMatch("error", (10, 20, 50, 35))], 0.25),
                                    ([], 0.10), ([], 0.15)]) as ocr, \
                 patch("satou.tools.screen_find_text.show_highlights") as preview:
                hits, elapsed = find_text_in_selected_crop("error", enabled=True)
                self.assertEqual(hits[0].box, (70, 60, 110, 75))
                self.assertAlmostEqual(elapsed, 0.50)
                self.assertEqual(ocr.call_args.kwargs["psm"], 11)
                self.assertEqual(ocr.call_count, 3)
                self.assertEqual([call.kwargs["psm"] for call in ocr.call_args_list], [11, 6, 11])
                self.assertEqual(ocr.call_args.args[0].size, (320, 200))
                preview.assert_called_once_with(sample, hits)

    def test_small_text_only_detected_on_enlarged_pass(self):
        from PIL import Image
        with Image.new("RGB", (300, 200)) as sample:
            with patch("satou.tools.screen_find_text.sys.platform", "win32"), \
                 patch("PIL.ImageGrab.grab", return_value=sample), \
                 patch("satou.tools.screen_crop.select_crop_rectangle",
                       return_value=(60, 40, 220, 140)), \
                 patch("satou.tools.screen_find_text.ocr_search_image",
                       side_effect=[([], 0.2), ([], 0.1),
                                    ([TextMatch("tiny", (20, 40, 100, 70))], 0.3)]) as ocr, \
                 patch("satou.tools.screen_find_text.show_highlights") as preview:
                hits, elapsed = find_text_in_selected_crop("tiny", enabled=True)
                self.assertEqual(len(hits), 1)
                self.assertEqual(hits[0].box, (70, 60, 110, 75))
                self.assertAlmostEqual(elapsed, 0.6)
                self.assertEqual(ocr.call_count, 3)
                preview.assert_called_once_with(sample, hits)

    def test_same_text_across_two_passes_is_deduplicated(self):
        from PIL import Image
        with Image.new("RGB", (300, 200)) as sample:
            with patch("satou.tools.screen_find_text.sys.platform", "win32"), \
                 patch("PIL.ImageGrab.grab", return_value=sample), \
                 patch("satou.tools.screen_crop.select_crop_rectangle",
                       return_value=(60, 40, 220, 140)), \
                 patch("satou.tools.screen_find_text.ocr_search_image",
                       side_effect=[
                           ([TextMatch("same", (10, 20, 50, 35))], 0.2),
                           ([TextMatch("same", (10, 20, 50, 35))], 0.1),
                           ([TextMatch("same", (20, 40, 100, 70))], 0.3),
                       ]), \
                 patch("satou.tools.screen_find_text.show_highlights"):
                hits, _ = find_text_in_selected_crop("same", enabled=True)
                self.assertEqual(len(hits), 1)
                self.assertEqual(hits[0].box, (70, 60, 110, 75))

    def test_large_text_found_by_uniform_block_mode(self):
        from PIL import Image
        with Image.new("RGB", (800, 500)) as sample:
            with patch("satou.tools.screen_find_text.sys.platform", "win32"), \
                 patch("PIL.ImageGrab.grab", return_value=sample), \
                 patch("satou.tools.screen_crop.select_crop_rectangle",
                       return_value=(50, 40, 650, 350)), \
                 patch("satou.tools.screen_find_text.ocr_search_image",
                       side_effect=[
                           ([], 0.2),
                           ([TextMatch("Permission denied", (30, 50, 410, 130))], 0.3),
                           ([], 0.4),
                       ]) as ocr:
                hits, elapsed = find_text_in_selected_crop(
                    "Permission denied", enabled=True, show_preview=False
                )
                self.assertEqual(len(hits), 1)
                self.assertEqual(hits[0].box, (80, 90, 460, 170))
                self.assertAlmostEqual(elapsed, 0.9)
                self.assertEqual(
                    [call.kwargs["psm"] for call in ocr.call_args_list], [11, 6, 11]
                )

    def test_both_original_and_enlarged_text_are_returned(self):
        from PIL import Image
        with Image.new("RGB", (800, 500)) as sample:
            with patch("satou.tools.screen_find_text.sys.platform", "win32"), \
                 patch("PIL.ImageGrab.grab", return_value=sample), \
                 patch("satou.tools.screen_crop.select_crop_rectangle",
                       return_value=(50, 40, 650, 350)), \
                 patch("satou.tools.screen_find_text.ocr_search_image",
                       side_effect=[
                           ([TextMatch("large", (30, 50, 410, 130))], 0.2),
                           ([], 0.3),
                           ([TextMatch("small", (60, 400, 220, 424))], 0.4),
                       ]):
                hits, _ = find_text_in_selected_crop(
                    "Permission denied", enabled=True, show_preview=False
                )
                self.assertEqual(len(hits), 2)
                self.assertEqual(hits[0].box, (80, 90, 460, 170))
                self.assertEqual(hits[1].box, (80, 240, 160, 252))

    def test_large_crop_skips_expensive_enlargement(self):
        from PIL import Image
        with Image.new("RGB", (1700, 1500)) as sample:
            with patch("satou.tools.screen_find_text.sys.platform", "win32"), \
                 patch("PIL.ImageGrab.grab", return_value=sample), \
                 patch("satou.tools.screen_crop.select_crop_rectangle",
                       return_value=(0, 0, 1600, 1400)), \
                 patch("satou.tools.screen_find_text.ocr_search_image",
                       return_value=([], 0.2)) as ocr:
                result = find_text_in_selected_crop("tiny", enabled=True, show_preview=False)
                self.assertEqual(result, ([], 0.4))
                self.assertEqual([call.kwargs["psm"] for call in ocr.call_args_list], [11, 6])

    def test_invalid_selection_does_not_run_ocr(self):
        from PIL import Image
        with Image.new("RGB", (300, 200)) as sample:
            with patch("satou.tools.screen_find_text.sys.platform", "win32"), \
                 patch("PIL.ImageGrab.grab", return_value=sample), \
                 patch("satou.tools.screen_crop.select_crop_rectangle",
                       return_value=(10, 10, 350, 100)), \
                 patch("satou.tools.screen_find_text.ocr_search_image") as ocr:
                with self.assertRaises(ScreenSearchError):
                    find_text_in_selected_crop("error", enabled=True)
                ocr.assert_not_called()


class FindCropCliTests(unittest.TestCase):
    def setUp(self):
        self.ai = SimpleNamespace(settings=SimpleNamespace(
            screen_capture_enabled=True, screen_ocr_enabled=True,
        ))

    def test_denied_never_calls_capture(self):
        from satou.cli import handle_command
        for answer in ("", "tidak", "ya"):
            with self.subTest(answer=answer), \
                 patch("builtins.input", return_value=answer), \
                 patch("satou.tools.screen_find_text.find_text_in_selected_crop") as run:
                self.assertTrue(handle_command('/screen find-crop "Permission denied"', self.ai))
                run.assert_not_called()

    def test_disabled_never_asks_permission(self):
        from satou.cli import handle_command
        self.ai.settings.screen_ocr_enabled = False
        with patch("builtins.input", side_effect=AssertionError("approval must not be requested")), \
             patch("satou.tools.screen_find_text.find_text_in_selected_crop") as run:
            self.assertTrue(handle_command("/screen find-crop error", self.ai))
            run.assert_not_called()

    def test_approved_search_once_and_cancel_path(self):
        from satou.cli import handle_command
        with patch("builtins.input", return_value="YA"), \
             patch("satou.tools.screen_find_text.find_text_in_selected_crop",
                   return_value=None) as run:
            self.assertTrue(handle_command("/screen find-crop error", self.ai))
            run.assert_called_once_with("error", enabled=True)

    def test_approved_search_hits(self):
        from satou.cli import handle_command
        with patch("builtins.input", return_value="YA"), \
             patch("satou.tools.screen_find_text.find_text_in_selected_crop",
                   return_value=([TextMatch("denied", (40, 55, 95, 70))], 0.3)) as run:
            self.assertTrue(handle_command('/screen find-crop "Permission denied"', self.ai))
            run.assert_called_once_with("Permission denied", enabled=True)


if __name__ == "__main__":
    unittest.main()
