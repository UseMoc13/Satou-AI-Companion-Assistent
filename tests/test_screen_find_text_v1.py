"""Screen Search v1: OCR geometry and approval gates without real screen capture."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.tools.screen_find_text import (
    ScreenSearchError, TextMatch, find_matches_in_tsv,
    find_text_on_primary_screen, validate_search_term,
)

HEADER = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"


def row(line, word, left, text, *, top=20, block=1):
    return f"5\t1\t{block}\t1\t{line}\t{word}\t{left}\t{top}\t30\t14\t91\t{text}\n"


class OCRMatchTests(unittest.TestCase):
    def test_single_word_case_insensitive(self):
        tsv = HEADER + row(1, 1, 50, "AssertionError")
        matches = find_matches_in_tsv(tsv, "assertionerror")
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].box, (50, 20, 80, 34))

    def test_multi_word_phrase_combines_boxes(self):
        tsv = HEADER + row(1, 1, 10, "Permission") + row(1, 2, 70, "denied")
        matches = find_matches_in_tsv(tsv, "permission denied")
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].box, (10, 20, 100, 34))

    def test_does_not_match_across_ocr_lines(self):
        tsv = HEADER + row(1, 1, 10, "Permission") + row(2, 1, 70, "denied")
        self.assertEqual(find_matches_in_tsv(tsv, "permission denied"), [])

    def test_does_not_match_across_blocks(self):
        tsv = HEADER + row(1, 1, 10, "Permission") + row(1, 1, 70, "denied", block=2)
        self.assertEqual(find_matches_in_tsv(tsv, "permission denied"), [])

    def test_large_phrase_split_into_adjacent_tesseract_blocks(self):
        # Each word is recognised, but Tesseract assigns different blocks.
        text = HEADER
        text += "5\t1\t1\t1\t1\t1\t40\t30\t240\t68\t95\tPermission\n"
        text += "5\t1\t2\t1\t1\t1\t297\t31\t170\t66\t95\tdenied\n"
        matches = find_matches_in_tsv(text, "Permission denied")
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].box, (40, 30, 467, 98))

    def test_seven_sizes_can_match_separate_ocr_blocks(self):
        text = HEADER
        for size, top in ((10, 5), (14, 45), (20, 90), (28, 140),
                          (38, 210), (50, 300), (70, 420)):
            text += (f"5\t1\t{size}\t1\t1\t1\t20\t{top}\t{size * 5}\t{size}\t90\tPermission\n")
            text += (f"5\t1\t{size + 100}\t1\t1\t1\t{26 + size * 5}\t{top}\t{size * 4}\t{size}\t90\tdenied\n")
        matches = find_matches_in_tsv(text, "Permission denied")
        self.assertEqual(len(matches), 7)

    def test_spatial_fallback_does_not_merge_distant_columns(self):
        text = HEADER
        text += "5\t1\t1\t1\t1\t1\t10\t20\t100\t40\t90\tPermission\n"
        text += "5\t1\t2\t1\t1\t1\t400\t20\t100\t40\t90\tdenied\n"
        self.assertEqual(find_matches_in_tsv(text, "Permission denied"), [])

    def test_spatial_fallback_does_not_merge_different_rows(self):
        text = HEADER
        text += "5\t1\t1\t1\t1\t1\t10\t20\t100\t50\t90\tPermission\n"
        text += "5\t1\t2\t1\t1\t1\t116\t100\t100\t50\t90\tdenied\n"
        self.assertEqual(find_matches_in_tsv(text, "Permission denied"), [])

    def test_tesseract_literal_quotes_do_not_merge_tsv_rows(self):
        # Regression from actual Windows crop: CSV quote parsing swallowed
        # several TSV lines whenever an OCR word started with a quote.
        sample = HEADER
        for i in range(1, 8):
            sample += row(i, 1, 10, "/screen", top=i * 45, block=i)
            sample += row(i, 2, 60, "find-crop", top=i * 45, block=i)
            sample += row(i, 3, 145, '"Permission', top=i * 45, block=i)
            sample += row(i, 4, 250, 'denied”' if i % 2 else 'denied"', top=i * 45, block=i)
        matches = find_matches_in_tsv(sample, "Permission denied")
        self.assertEqual(len(matches), 7)
        self.assertEqual(len({m.box[1] for m in matches}), 7)

    def test_quoted_ocr_token_does_not_consume_following_rows(self):
        sample = HEADER
        sample += row(1, 1, 10, '"Permission', top=20)
        sample += row(1, 2, 100, 'denied"', top=20)
        sample += row(2, 1, 10, '"Permission', top=60)
        sample += row(2, 2, 100, 'denied"', top=60)
        self.assertEqual(len(find_matches_in_tsv(sample, "Permission denied")), 2)

    def test_multiple_matches_limited(self):
        tsv = HEADER + "".join(row(i, 1, 10, "error", top=20+i*15) for i in range(1, 25))
        self.assertEqual(len(find_matches_in_tsv(tsv, "error", max_matches=3)), 3)

    def test_invalid_headers_and_bad_geometry(self):
        with self.assertRaises(ScreenSearchError):
            find_matches_in_tsv("text\nhello\n", "error")
        bad = HEADER + "5\t1\t1\t1\t1\t1\twrong\t20\t10\t10\t90\terror\n"
        with self.assertRaises(ScreenSearchError):
            find_matches_in_tsv(bad, "error")

    def test_reject_invalid_query(self):
        for value in ("", "x", "a" * 101, "line\u0000break"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_search_term(value)

    def test_missing_tesseract_yields_safe_error(self):
        from satou.tools.screen_find_text import ocr_search_image
        from satou.tools.screen_ocr import LocalOCRError
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow not installed")
        with Image.new("RGB", (80, 60)) as screenshot:
            with patch("satou.tools.screen_find_text.resolve_tesseract",
                       side_effect=LocalOCRError("private path")):
                with self.assertRaises(ScreenSearchError) as error:
                    ocr_search_image(screenshot, "error")
        self.assertNotIn("private", str(error.exception))

    def test_disabled_search_never_grabs_screen(self):
        with patch("satou.tools.screen_find_text.sys.platform", "win32"):
            with self.assertRaises(ScreenSearchError):
                find_text_on_primary_screen("error", enabled=False)

    def test_non_windows_search_fails_closed(self):
        with patch("satou.tools.screen_find_text.sys.platform", "linux"):
            with self.assertRaises(ScreenSearchError):
                find_text_on_primary_screen("error", enabled=True)


class CliTests(unittest.TestCase):
    def setUp(self):
        self.ai = SimpleNamespace(settings=SimpleNamespace(
            screen_capture_enabled=True, screen_ocr_enabled=True
        ))

    def test_denied_does_not_scan(self):
        from satou.cli import handle_command
        for answer in ("", "tidak", "ya"):
            with self.subTest(answer=answer), patch("builtins.input", return_value=answer):
                with patch("satou.tools.screen_find_text.find_text_on_primary_screen") as scan:
                    self.assertTrue(handle_command('/screen find-text "Permission denied"', self.ai))
                scan.assert_not_called()

    def test_disabled_flags_do_not_prompt(self):
        from satou.cli import handle_command
        self.ai.settings.screen_ocr_enabled = False
        with patch("builtins.input", side_effect=AssertionError("No prompt")):
            with patch("satou.tools.screen_find_text.find_text_on_primary_screen") as scan:
                self.assertTrue(handle_command('/screen find-text error', self.ai))
            scan.assert_not_called()

    def test_invalid_query_does_not_prompt(self):
        from satou.cli import handle_command
        with patch("builtins.input", side_effect=AssertionError("No prompt")):
            with patch("satou.tools.screen_find_text.find_text_on_primary_screen") as scan:
                self.assertTrue(handle_command('/screen find-text "x"', self.ai))
        scan.assert_not_called()

    def test_approved_queries_once_and_return_read_only_positions(self):
        from satou.cli import handle_command
        matches = [TextMatch("example", (20, 30, 80, 45))]
        with patch("builtins.input", return_value="YA"):
            with patch("satou.tools.screen_find_text.find_text_on_primary_screen",
                       return_value=(matches, 0.5)) as scan:
                self.assertTrue(handle_command('/screen find-text "AssertionError"', self.ai))
        scan.assert_called_once_with("AssertionError", enabled=True)

    def test_search_error_caught_and_no_ai_called(self):
        from satou.cli import handle_command
        with patch("builtins.input", return_value="YA"):
            with patch("satou.tools.screen_find_text.find_text_on_primary_screen",
                       side_effect=ScreenSearchError("Offline")):
                self.assertTrue(handle_command('/screen find-text error', self.ai))


if __name__ == "__main__":
    unittest.main()
