"""S9 v1.3: unified screen search routing, consent, and no-action regression."""
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from satou.tools.ui_accessibility import UIAccessibilityError, UIElement
from satou.tools.screen_find_text import TextMatch
from satou.tools.unified_screen_search import (
    UnifiedSearchResult, UnifiedScreenSearchError, unified_screen_search,
)


class UnifiedRoutingTests(unittest.TestCase):
    def setUp(self):
        self.screen = MagicMock()
        self.screen.width = 1920
        self.screen.height = 1080
        self.screen.__enter__.return_value = self.screen

    def test_disabled_flags_never_inspect_or_capture(self):
        with patch("satou.tools.unified_screen_search.inspect_ui_under_cursor") as scan:
            for args in (
                (False, True, True), (True, False, True), (True, True, False)
            ):
                with self.subTest(flags=args), self.assertRaises(UnifiedScreenSearchError):
                    unified_screen_search("Folder", ui_enabled=args[0],
                                          capture_enabled=args[1], ocr_enabled=args[2])
            scan.assert_not_called()

    def test_uia_match_skips_ocr_and_highlights(self):
        elements = [
            UIElement("text", "Search Satou-AI", (100, 200, 300, 230)),
            UIElement("listitem", "Satou-AI", (100, 400, 400, 440)),
        ]
        stats = {"nodes": 88, "truncated": False}
        with patch("satou.tools.unified_screen_search.sys.platform", "win32"), \
             patch("satou.tools.unified_screen_search.inspect_ui_under_cursor",
                   return_value=(elements, stats)) as scan, \
             patch("PIL.ImageGrab.grab", return_value=self.screen) as grab, \
             patch("satou.tools.screen_find_text.ocr_search_image") as ocr, \
             patch("satou.tools.unified_screen_search.show_ui_preview") as preview:
            result = unified_screen_search(
                "Satou-AI", ui_enabled=True, capture_enabled=True, ocr_enabled=True
            )
        self.assertEqual(result.source, "uia")
        self.assertEqual(result.matches[0].role, "listitem")
        self.assertEqual(len(result.matches), 2)
        self.assertGreaterEqual(result.processing_seconds, 0)
        self.assertGreaterEqual(result.uia_seconds, 0)
        self.assertGreaterEqual(result.capture_seconds, 0)
        self.assertEqual(result.ocr_seconds, 0)
        self.assertGreaterEqual(result.preview_seconds, 0)
        self.assertGreaterEqual(result.elapsed, result.processing_seconds - 0.02)
        scan.assert_called_once()
        grab.assert_called_once_with(all_screens=False)
        ocr.assert_not_called()
        preview.assert_called_once()

    def test_uia_no_match_falls_back_to_ocr_same_screenshot(self):
        stats = {"nodes": 240, "truncated": True}
        with patch("satou.tools.unified_screen_search.sys.platform", "win32"), \
             patch("satou.tools.unified_screen_search.inspect_ui_under_cursor",
                   return_value=([], stats)), \
             patch("PIL.ImageGrab.grab", return_value=self.screen) as grab, \
             patch("satou.tools.screen_find_text.ocr_search_image",
                   return_value=([TextMatch("PRIVATE nearby content",
                                             (25, 30, 90, 50))], 0.5)) as ocr, \
             patch("satou.tools.unified_screen_search.show_ui_preview") as preview:
            result = unified_screen_search(
                "Permission denied", ui_enabled=True,
                capture_enabled=True, ocr_enabled=True
            )
        self.assertEqual(result.source, "ocr")
        self.assertTrue(result.truncated)
        self.assertEqual(result.matches[0].role, "ocr")
        # The OCR excerpt must never escape into output/result text.
        self.assertEqual(result.matches[0].name, "Permission denied")
        self.assertEqual(result.ocr_seconds, 0.5)
        self.assertGreaterEqual(result.processing_seconds, 0)
        self.assertGreaterEqual(result.elapsed, result.processing_seconds - 0.02)
        self.assertNotIn("PRIVATE", str(result))
        ocr.assert_called_once_with(self.screen, "Permission denied", psm=11)
        grab.assert_called_once_with(all_screens=False)
        preview.assert_called_once()

    def test_unavailable_uia_uses_preapproved_ocr_fallback(self):
        with patch("satou.tools.unified_screen_search.sys.platform", "win32"), \
             patch("satou.tools.unified_screen_search.inspect_ui_under_cursor",
                   side_effect=UIAccessibilityError("unavailable")), \
             patch("PIL.ImageGrab.grab", return_value=self.screen), \
             patch("satou.tools.screen_find_text.ocr_search_image",
                   return_value=([], 0.2)):
            result = unified_screen_search(
                "Folder", ui_enabled=True, capture_enabled=True,
                ocr_enabled=True, show_preview=False
            )
        self.assertFalse(result.uia_available)
        self.assertEqual(result.source, "ocr")
        self.assertEqual(result.matches, [])

    def test_off_primary_ui_match_triggers_ocr(self):
        offscreen = [UIElement("listitem", "Folder", (-300, 10, -20, 70))]
        with patch("satou.tools.unified_screen_search.sys.platform", "win32"), \
             patch("satou.tools.unified_screen_search.inspect_ui_under_cursor",
                   return_value=(offscreen, {"nodes": 20, "truncated": False})), \
             patch("PIL.ImageGrab.grab", return_value=self.screen), \
             patch("satou.tools.screen_find_text.ocr_search_image",
                   return_value=([], 0.2)) as ocr:
            result = unified_screen_search(
                "Folder", ui_enabled=True, capture_enabled=True,
                ocr_enabled=True, show_preview=False
            )
        self.assertEqual(result.source, "ocr")
        ocr.assert_called_once()

    def test_preview_time_is_not_counted_as_processing_time(self):
        elements = [UIElement("button", "Save", (20, 30, 100, 60))]
        with patch("satou.tools.unified_screen_search.sys.platform", "win32"), \
             patch("satou.tools.unified_screen_search.inspect_ui_under_cursor",
                   return_value=(elements, {"nodes": 2, "truncated": False})), \
             patch("PIL.ImageGrab.grab", return_value=self.screen), \
             patch("satou.tools.unified_screen_search.show_ui_preview") as preview:
            def slow_preview(_image, _boxes):
                import time
                time.sleep(0.03)
            preview.side_effect = slow_preview
            result = unified_screen_search(
                "Save", ui_enabled=True, capture_enabled=True, ocr_enabled=True
            )
        self.assertGreaterEqual(result.preview_seconds, 0.025)
        self.assertGreater(result.elapsed, result.processing_seconds)
        self.assertGreaterEqual(result.elapsed - result.processing_seconds, 0.02)

    def test_preview_false_does_not_create_tk_window(self):
        items = [UIElement("button", "Save", (10, 10, 80, 40))]
        with patch("satou.tools.unified_screen_search.sys.platform", "win32"), \
             patch("satou.tools.unified_screen_search.inspect_ui_under_cursor",
                   return_value=(items, {"nodes": 2, "truncated": False})), \
             patch("PIL.ImageGrab.grab", return_value=self.screen), \
             patch("satou.tools.unified_screen_search.show_ui_preview") as preview:
            result = unified_screen_search(
                "Save", ui_enabled=True, capture_enabled=True,
                ocr_enabled=True, show_preview=False
            )
        self.assertEqual(result.source, "uia")
        preview.assert_not_called()


class UnifiedCliTests(unittest.TestCase):
    def setUp(self):
        self.ai = SimpleNamespace(settings=SimpleNamespace(
            window_inspection_enabled=True, screen_capture_enabled=True,
            screen_ocr_enabled=True
        ))

    def test_denial_does_not_scan_or_capture(self):
        from satou.cli import handle_command
        for reply in ("", "ya", "tidak"):
            with self.subTest(reply=reply), \
                 patch("builtins.input", return_value=reply), \
                 patch("satou.tools.unified_screen_search.unified_screen_search") as run:
                self.assertTrue(handle_command('/screen find "Folder"', self.ai))
                run.assert_not_called()

    def test_missing_permissions_prevent_prompt(self):
        from satou.cli import handle_command
        for flag in ("window_inspection_enabled",
                     "screen_capture_enabled", "screen_ocr_enabled"):
            setattr(self.ai.settings, flag, False)
            with self.subTest(flag=flag), \
                 patch("builtins.input", side_effect=AssertionError("Unexpected prompt")), \
                 patch("satou.tools.unified_screen_search.unified_screen_search") as run:
                self.assertTrue(handle_command('/screen find "Folder"', self.ai))
                run.assert_not_called()
            setattr(self.ai.settings, flag, True)

    def test_bad_query_never_prompts(self):
        from satou.cli import handle_command
        with patch("builtins.input", side_effect=AssertionError("unexpected")):
            self.assertTrue(handle_command('/screen find x', self.ai))

    def test_approval_calls_unified_once(self):
        from satou.cli import handle_command
        result = UnifiedSearchResult(
            "uia", [UIElement("button", "Save", (1, 2, 3, 4))],
            2, False, 0.0, 0.1, True
        )
        with patch("builtins.input", return_value="YA"), \
             patch("satou.tools.unified_screen_search.unified_screen_search",
                   return_value=result) as run:
            self.assertTrue(handle_command('/screen find "Save"', self.ai))
        run.assert_called_once_with(
            "Save", ui_enabled=True, capture_enabled=True, ocr_enabled=True
        )


if __name__ == "__main__":
    unittest.main()
