"""S9 v1.9: simulated DPI / multi-monitor coordinates and privacy guards.

These run without a second monitor or Win32 APIs: all screenshot and
monitor reads are mocked. Physical multi-monitor visual testing remains pending.
"""
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from satou.tools.monitor_geometry_s9 import (
    MonitorGeometryError, MonitorRect, validate_monitor_rect,
    clipped_window_region, to_image_box, validate_captured_pixels,
)
from satou.tools.screen_find_text import TextMatch
from satou.tools.ui_accessibility import UIElement
from satou.tools.unified_screen_search import (
    UnifiedScreenSearchError, UnifiedSearchResult, unified_screen_search,
)


class GeometryUnitTests(unittest.TestCase):
    def test_negative_monitor_origin_and_offset(self):
        m = validate_monitor_rect((-1920, 0, 0, 1080))
        self.assertEqual((m.width, m.height), (1920, 1080))
        region = clipped_window_region((-1700, 200, -800, 700), m)
        self.assertEqual(region, (-1700, 200, -800, 700))
        self.assertEqual(to_image_box(region, m), (220, 200, 1120, 700))

    def test_window_clipped_across_primary_secondary_boundary(self):
        m = validate_monitor_rect((-1600, -200, 0, 700))
        region = clipped_window_region((-200, 0, 400, 800), m)
        self.assertEqual(region, (-200, 0, 0, 700))
        self.assertEqual(to_image_box(region, m), (1400, 200, 1600, 900))

    def test_dpi_size_mismatch_fails_closed(self):
        m = validate_monitor_rect((1920, 0, 4480, 1440))
        with self.assertRaises(MonitorGeometryError):
            validate_captured_pixels(
                SimpleNamespace(width=1707, height=960), m
            )
        validate_captured_pixels(
            SimpleNamespace(width=2560, height=1440), m
        )

    def test_invalid_geometry_rejected(self):
        for value in ((0, 0, 0, 100), (0, 0, 20, 20),
                      (0, 0, 9000, 9000), (0, 0, True, 1080)):
            with self.subTest(value=value), self.assertRaises(MonitorGeometryError):
                validate_monitor_rect(value)
        m = validate_monitor_rect((100, 100, 800, 600))
        with self.assertRaises(MonitorGeometryError):
            to_image_box((0, 0, 900, 400), m)
        with self.assertRaises(MonitorGeometryError):
            clipped_window_region((2000, 0, 2300, 800), m)


class MultiMonitorRoutingTests(unittest.TestCase):
    def setUp(self):
        self.cursor_patch = patch(
            "satou.tools.ui_accessibility._cursor_root_handle", return_value=9876
        )
        self.cursor = self.cursor_patch.start()
        self.addCleanup(self.cursor_patch.stop)
        self.screen = MagicMock()
        self.screen.width, self.screen.height = 1920, 1080
        self.screen.__enter__.return_value = self.screen
        self.crop = self.screen.crop.return_value.__enter__.return_value

    def test_secondary_monitor_ocr_absolute_highlights(self):
        monitor = MonitorRect(-1920, 0, 0, 1080)
        with patch("satou.tools.unified_screen_search.sys.platform", "win32"), \
             patch("satou.tools.window_ocr_region.window_rect_under_cursor",
                   return_value=(-1600, 100, -800, 700)) as window, \
             patch("satou.tools.monitor_geometry_s9.monitor_for_window",
                   return_value=monitor) as monitor_api, \
             patch("satou.tools.unified_screen_search.inspect_ui_under_cursor",
                   return_value=([], {"nodes": 5, "truncated": False})), \
             patch("PIL.ImageGrab.grab", return_value=self.screen) as grab, \
             patch("satou.tools.screen_find_text.ocr_search_image",
                   return_value=([TextMatch("Private OCR content", (40, 50, 150, 80))],
                                 0.3)) as ocr, \
             patch("satou.tools.unified_screen_search.show_ui_preview") as preview:
            result = unified_screen_search(
                "Target", ui_enabled=True, capture_enabled=True, ocr_enabled=True,
                scope="window", multi_monitor=True
            )
        self.assertEqual(result.monitor_bounds, (-1920, 0, 0, 1080))
        self.assertEqual(result.scan_region, (-1600, 100, -800, 700))
        self.assertEqual(result.matches, [
            UIElement("ocr", "Target", (-1560, 150, -1450, 180))
        ])
        self.assertNotIn("Private OCR content", str(result))
        grab.assert_called_once_with(
            bbox=(-1920, 0, 0, 1080), all_screens=True
        )
        self.screen.crop.assert_called_once_with((320, 100, 1120, 700))
        ocr.assert_called_once_with(self.crop, "Target", psm=11)
        preview.assert_called_once_with(
            self.screen, result.matches, monitor_origin=(-1920, 0)
        )
        self.cursor.assert_called_once()
        self.assertEqual(window.call_count, 2)
        monitor_api.assert_called_once_with(9876)

    def test_secondary_monitor_uia_skips_ocr_in_fallback(self):
        ui = [UIElement("button", "Folder", (2100, 100, 2220, 150))]
        mon = MonitorRect(1920, 0, 4480, 1440)
        self.screen.width, self.screen.height = 2560, 1440
        with patch("satou.tools.unified_screen_search.sys.platform", "win32"), \
             patch("satou.tools.window_ocr_region.window_rect_under_cursor",
                   return_value=(2000, 50, 2800, 800)), \
             patch("satou.tools.monitor_geometry_s9.monitor_for_window",
                   return_value=mon), \
             patch("satou.tools.unified_screen_search.inspect_ui_under_cursor",
                   return_value=(ui, {"nodes": 20, "truncated": False})), \
             patch("PIL.ImageGrab.grab", return_value=self.screen), \
             patch("satou.tools.screen_find_text.ocr_search_image") as ocr, \
             patch("satou.tools.unified_screen_search.show_ui_preview") as preview:
            result = unified_screen_search(
                "Folder", ui_enabled=True, capture_enabled=True, ocr_enabled=True,
                scope="window", multi_monitor=True
            )
        self.assertEqual(result.source, "uia")
        self.assertEqual(result.matches, ui)
        ocr.assert_not_called()
        preview.assert_called_once_with(
            self.screen, ui, monitor_origin=(1920, 0)
        )

    def test_dpi_mismatch_prevents_ocr_or_preview(self):
        monitor = MonitorRect(-1920, 0, 0, 1080)
        self.screen.width, self.screen.height = 1280, 720
        with patch("satou.tools.unified_screen_search.sys.platform", "win32"), \
             patch("satou.tools.window_ocr_region.window_rect_under_cursor",
                   return_value=(-1600, 100, -800, 700)), \
             patch("satou.tools.monitor_geometry_s9.monitor_for_window",
                   return_value=monitor), \
             patch("satou.tools.unified_screen_search.inspect_ui_under_cursor",
                   return_value=([], {"nodes": 5, "truncated": False})), \
             patch("PIL.ImageGrab.grab", return_value=self.screen), \
             patch("satou.tools.screen_find_text.ocr_search_image") as ocr, \
             patch("satou.tools.unified_screen_search.show_ui_preview") as preview:
            with self.assertRaisesRegex(UnifiedScreenSearchError, "DPI"):
                unified_screen_search(
                    "Folder", ui_enabled=True, capture_enabled=True,
                    ocr_enabled=True, scope="window", multi_monitor=True
                )
        ocr.assert_not_called()
        preview.assert_not_called()

    def test_multi_monitor_requires_window_before_native_access(self):
        with patch("satou.tools.unified_screen_search.inspect_ui_under_cursor") as scan:
            with self.assertRaises(UnifiedScreenSearchError):
                unified_screen_search(
                    "Folder", ui_enabled=True, capture_enabled=True,
                    ocr_enabled=True, scope="screen", multi_monitor=True
                )
        scan.assert_not_called()

    def test_monitor_not_available_fails_without_screenshot(self):
        with patch("satou.tools.unified_screen_search.sys.platform", "win32"), \
             patch("satou.tools.window_ocr_region.window_rect_under_cursor",
                   return_value=(100, 100, 500, 500)), \
             patch("satou.tools.monitor_geometry_s9.monitor_for_window",
                   side_effect=MonitorGeometryError("not found")), \
             patch("satou.tools.unified_screen_search.inspect_ui_under_cursor") as scan, \
             patch("PIL.ImageGrab.grab") as grab:
            with self.assertRaises(UnifiedScreenSearchError):
                unified_screen_search(
                    "Folder", ui_enabled=True, capture_enabled=True,
                    ocr_enabled=True, scope="window", multi_monitor=True
                )
        scan.assert_not_called()
        grab.assert_not_called()


class MultiMonitorCliTests(unittest.TestCase):
    def setUp(self):
        self.ai = SimpleNamespace(settings=SimpleNamespace(
            window_inspection_enabled=True, screen_capture_enabled=True,
            screen_ocr_enabled=True, screen_search_mode="fallback",
            screen_search_scope="window", screen_multi_monitor_enabled=True,
        ))

    def test_approved_optin_passed_to_backend(self):
        from satou.cli import handle_command
        result = UnifiedSearchResult(
            "ocr", [], 5, False, 0.1, 0.2, True,
            scope="window", scan_region=(-1000, 30, -100, 600),
            monitor_bounds=(-1920, 0, 0, 1080)
        )
        with patch("builtins.input", return_value="YA"), \
             patch("satou.tools.unified_screen_search.unified_screen_search",
                   return_value=result) as scan:
            self.assertTrue(handle_command('/screen find "Folder"', self.ai))
        scan.assert_called_once_with(
            "Folder", ui_enabled=True, capture_enabled=True,
            ocr_enabled=True, scope="window", multi_monitor=True
        )

    def test_denial_cannot_capture(self):
        from satou.cli import handle_command
        with patch("builtins.input", return_value="tidak"), \
             patch("satou.tools.unified_screen_search.unified_screen_search") as scan:
            self.assertTrue(handle_command('/screen find "Folder"', self.ai))
        scan.assert_not_called()

    def test_optin_without_window_scope_no_prompt(self):
        from satou.cli import handle_command
        self.ai.settings.screen_search_scope = "screen"
        with patch("builtins.input", side_effect=AssertionError("Unexpected prompt")), \
             patch("satou.tools.unified_screen_search.unified_screen_search") as scan:
            self.assertTrue(handle_command('/screen find "Folder"', self.ai))
        scan.assert_not_called()


if __name__ == "__main__":
    unittest.main()
