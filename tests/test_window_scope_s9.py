"""S9 v1.6 window-targeted OCR: bounded scope, screen coordinates and consent."""
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from satou.tools.ui_accessibility import UIElement
from satou.tools.screen_find_text import TextMatch
from satou.tools.window_ocr_region import (
    WindowRegionError, primary_window_region, clip_element_to_region,
)
from satou.tools.unified_screen_search import (
    UnifiedScreenSearchError, UnifiedSearchResult, unified_screen_search,
)


class GeometryTests(unittest.TestCase):
    def test_window_fully_within_primary(self):
        self.assertEqual(
            primary_window_region((120, 90, 1120, 890), 1920, 1080),
            (120, 90, 1120, 890),
        )

    def test_window_partially_offscreen_clipped(self):
        self.assertEqual(
            primary_window_region((-120, -50, 500, 450), 1920, 1080),
            (0, 0, 500, 450),
        )
        self.assertEqual(
            primary_window_region((1750, 980, 2100, 1250), 1920, 1080),
            (1750, 980, 1920, 1080),
        )

    def test_invalid_or_invisible_windows_fail_closed(self):
        for rect in ((2000, 0, 2200, 700),
                     (500, 300, 400, 350),
                     (0, 0, 20, 30),
                     (0, 0, 100, 0),
                     ("0", 20, 300, 400)):
            with self.subTest(rect=rect), self.assertRaises(WindowRegionError):
                primary_window_region(rect, 1920, 1080)

    def test_uia_boxes_clipped_to_window(self):
        region = (100, 80, 600, 500)
        inside = UIElement("button", "Save", (130, 120, 220, 160))
        outside = UIElement("button", "Save", (700, 120, 750, 160))
        partial = UIElement("button", "Save", (90, 70, 180, 110))
        self.assertEqual(clip_element_to_region(inside, region), inside)
        self.assertIsNone(clip_element_to_region(outside, region))
        self.assertEqual(
            clip_element_to_region(partial, region),
            UIElement("button", "Save", (100, 80, 180, 110)),
        )


class WindowRoutingTests(unittest.TestCase):
    def setUp(self):
        # All routing tests run against a deterministic pinned window,
        # never the machine's real cursor or whatever application is active.
        cursor = patch(
            "satou.tools.ui_accessibility._cursor_root_handle",
            return_value=12345,
        )
        self.cursor = cursor.start()
        self.addCleanup(cursor.stop)
        self.screen = MagicMock()
        self.screen.width = 1920
        self.screen.height = 1080
        self.screen.__enter__.return_value = self.screen
        self.crop = self.screen.crop.return_value.__enter__.return_value

    def test_window_ocr_crops_once_and_offsets_matches(self):
        with patch("satou.tools.unified_screen_search.sys.platform", "win32"), \
             patch("satou.tools.window_ocr_region.window_rect_under_cursor",
                   return_value=(500, 200, 1100, 750)), \
             patch("satou.tools.unified_screen_search.inspect_ui_under_cursor",
                   return_value=([], {"nodes": 20, "truncated": False})) as scan, \
             patch("PIL.ImageGrab.grab", return_value=self.screen) as grab, \
             patch("satou.tools.screen_find_text.ocr_search_image",
                   return_value=([TextMatch("Secret OCR excerpt",
                                             (20, 30, 100, 55))], 0.3)) as ocr, \
             patch("satou.tools.unified_screen_search.show_ui_preview") as preview:
            result = unified_screen_search(
                "Target text", ui_enabled=True, capture_enabled=True,
                ocr_enabled=True, scope="window"
            )
        self.assertEqual(result.source, "ocr")
        self.assertEqual(result.scope, "window")
        self.assertEqual(result.scan_region, (500, 200, 1100, 750))
        self.assertEqual(result.matches, [
            UIElement("ocr", "Target text", (520, 230, 600, 255))
        ])
        self.assertNotIn("Secret OCR excerpt", str(result))
        self.screen.crop.assert_called_once_with((500, 200, 1100, 750))
        self.cursor.assert_called_once_with()
        scan.assert_called_once_with(
            None, enabled=True, max_nodes=240, max_depth=7,
            max_results=240, root_handle=12345
        )

        ocr.assert_called_once_with(self.crop, "Target text", psm=11)
        grab.assert_called_once_with(all_screens=False)
        preview.assert_called_once_with(self.screen, result.matches)

    def test_combined_filters_other_window_ui_results(self):
        ui = [
            UIElement("button", "Target", (220, 180, 310, 220)),
            UIElement("text", "Target", (800, 700, 880, 740)),
        ]
        with patch("satou.tools.unified_screen_search.sys.platform", "win32"), \
             patch("satou.tools.window_ocr_region.window_rect_under_cursor",
                   return_value=(200, 150, 600, 550)), \
             patch("satou.tools.unified_screen_search.inspect_ui_under_cursor",
                   return_value=(ui, {"nodes": 80, "truncated": False})), \
             patch("PIL.ImageGrab.grab", return_value=self.screen), \
             patch("satou.tools.screen_find_text.ocr_search_image",
                   return_value=([TextMatch("Target", (240, 300, 310, 330))],
                                 0.3)):
            result = unified_screen_search(
                "Target", ui_enabled=True, capture_enabled=True,
                ocr_enabled=True, mode="combined", scope="window",
                show_preview=False
            )
        self.assertEqual([e.role for e in result.matches], ["button", "ocr"])
        self.assertEqual(result.matches[1].rectangle, (440, 450, 510, 480))

    def test_single_pinned_handle_is_shared_by_geometry_and_uia(self):
        with patch("satou.tools.unified_screen_search.sys.platform", "win32"), \
             patch("satou.tools.window_ocr_region.window_rect_under_cursor",
                   return_value=(200, 100, 700, 500)) as window, \
             patch("satou.tools.unified_screen_search.inspect_ui_under_cursor",
                   return_value=([], {"nodes": 0, "truncated": False})) as scan, \
             patch("PIL.ImageGrab.grab", return_value=self.screen), \
             patch("satou.tools.screen_find_text.ocr_search_image",
                   return_value=([], 0.01)):
            result = unified_screen_search(
                "Target", ui_enabled=True, capture_enabled=True,
                ocr_enabled=True, show_preview=False, scope="window"
            )
        self.assertEqual(result.scan_region, (200, 100, 700, 500))
        self.cursor.assert_called_once()
        self.assertEqual(window.call_count, 2)
        window.assert_any_call(root_handle=12345)
        scan.assert_called_once_with(
            None, enabled=True, max_nodes=240, max_depth=7,
            max_results=240, root_handle=12345
        )

    def test_moving_window_aborts_before_ocr_and_preview(self):
        original = (200, 100, 800, 600)
        moved = (230, 110, 830, 610)
        with patch("satou.tools.unified_screen_search.sys.platform", "win32"), \
             patch("satou.tools.window_ocr_region.window_rect_under_cursor",
                   side_effect=[original, moved]) as window, \
             patch("satou.tools.unified_screen_search.inspect_ui_under_cursor",
                   return_value=([UIElement("button", "Folder", (250, 120, 320, 160))],
                                 {"nodes": 2, "truncated": False})), \
             patch("PIL.ImageGrab.grab", return_value=self.screen) as grab, \
             patch("satou.tools.screen_find_text.ocr_search_image") as ocr, \
             patch("satou.tools.unified_screen_search.show_ui_preview") as preview:
            with self.assertRaisesRegex(
                UnifiedScreenSearchError, "berpindah atau berubah ukuran"
            ):
                unified_screen_search(
                    "Folder", ui_enabled=True, capture_enabled=True,
                    ocr_enabled=True, scope="window"
                )
        self.cursor.assert_called_once()
        self.assertEqual(window.call_count, 2)
        grab.assert_called_once()
        ocr.assert_not_called()
        preview.assert_not_called()
        self.screen.crop.assert_not_called()

    def test_target_disappears_after_capture_fails_closed(self):
        with patch("satou.tools.unified_screen_search.sys.platform", "win32"), \
             patch("satou.tools.window_ocr_region.window_rect_under_cursor",
                   side_effect=[
                       (200, 100, 800, 600), WindowRegionError("gone")
                   ]) as window, \
             patch("satou.tools.unified_screen_search.inspect_ui_under_cursor",
                   return_value=([], {"nodes": 1, "truncated": False})), \
             patch("PIL.ImageGrab.grab", return_value=self.screen), \
             patch("satou.tools.screen_find_text.ocr_search_image") as ocr:
            with self.assertRaisesRegex(UnifiedScreenSearchError,
                                        "berubah atau tidak tersedia"):
                unified_screen_search(
                    "Folder", ui_enabled=True, capture_enabled=True,
                    ocr_enabled=True, scope="window", show_preview=False
                )
        self.assertEqual(window.call_count, 2)
        ocr.assert_not_called()

    def test_stable_window_retains_existing_ocr_coordinates(self):
        with patch("satou.tools.unified_screen_search.sys.platform", "win32"), \
             patch("satou.tools.window_ocr_region.window_rect_under_cursor",
                   return_value=(120, 80, 800, 600)) as window, \
             patch("satou.tools.unified_screen_search.inspect_ui_under_cursor",
                   return_value=([], {"nodes": 3, "truncated": False})), \
             patch("PIL.ImageGrab.grab", return_value=self.screen), \
             patch("satou.tools.screen_find_text.ocr_search_image",
                   return_value=([TextMatch("Folder", (20, 30, 100, 50))], 0.1)):
            result = unified_screen_search(
                "Folder", ui_enabled=True, capture_enabled=True,
                ocr_enabled=True, scope="window", show_preview=False
            )
        self.assertEqual(result.matches[0].rectangle, (140, 110, 220, 130))
        self.assertEqual(window.call_count, 2)
        self.cursor.assert_called_once()

    def test_window_uia_hit_skips_ocr_in_default_fallback(self):
        ui = [UIElement("listitem", "Folder", (200, 180, 300, 210))]
        with patch("satou.tools.unified_screen_search.sys.platform", "win32"), \
             patch("satou.tools.window_ocr_region.window_rect_under_cursor",
                   return_value=(180, 160, 800, 600)), \
             patch("satou.tools.unified_screen_search.inspect_ui_under_cursor",
                   return_value=(ui, {"nodes": 30, "truncated": False})), \
             patch("PIL.ImageGrab.grab", return_value=self.screen), \
             patch("satou.tools.screen_find_text.ocr_search_image") as ocr:
            result = unified_screen_search(
                "Folder", ui_enabled=True, capture_enabled=True,
                ocr_enabled=True, scope="window", show_preview=False
            )
        self.assertEqual(result.source, "uia")
        self.assertEqual(result.matches, ui)
        ocr.assert_not_called()
        self.screen.crop.assert_not_called()

    def test_missing_window_bounds_prevents_screen_capture(self):
        with patch("satou.tools.unified_screen_search.sys.platform", "win32"), \
             patch("satou.tools.window_ocr_region.window_rect_under_cursor",
                   side_effect=WindowRegionError("no window")), \
             patch("satou.tools.unified_screen_search.inspect_ui_under_cursor") as scan, \
             patch("PIL.ImageGrab.grab") as grab:
            with self.assertRaises(UnifiedScreenSearchError):
                unified_screen_search(
                    "Folder", ui_enabled=True, capture_enabled=True,
                    ocr_enabled=True, scope="window"
                )
        scan.assert_not_called()
        grab.assert_not_called()

    def test_invalid_window_rect_never_calls_ocr_full_screen(self):
        with patch("satou.tools.unified_screen_search.sys.platform", "win32"), \
             patch("satou.tools.window_ocr_region.window_rect_under_cursor",
                   return_value=(2000, 100, 2600, 600)), \
             patch("satou.tools.unified_screen_search.inspect_ui_under_cursor",
                   return_value=([], {"nodes": 5, "truncated": False})), \
             patch("PIL.ImageGrab.grab", return_value=self.screen), \
             patch("satou.tools.screen_find_text.ocr_search_image") as ocr:
            with self.assertRaises(UnifiedScreenSearchError):
                unified_screen_search(
                    "Folder", ui_enabled=True, capture_enabled=True,
                    ocr_enabled=True, scope="window"
                )
        ocr.assert_not_called()

    def test_invalid_scope_rejected_before_any_access(self):
        with patch("satou.tools.unified_screen_search.inspect_ui_under_cursor") as scan:
            with self.assertRaises(UnifiedScreenSearchError):
                unified_screen_search(
                    "Save", ui_enabled=True, capture_enabled=True,
                    ocr_enabled=True, scope="global"
                )
            scan.assert_not_called()


class WindowCliTests(unittest.TestCase):
    def setUp(self):
        self.ai = SimpleNamespace(settings=SimpleNamespace(
            window_inspection_enabled=True, screen_capture_enabled=True,
            screen_ocr_enabled=True, screen_search_mode="combined",
            screen_search_scope="window"
        ))

    def test_window_scope_approved_once(self):
        from satou.cli import handle_command
        result = UnifiedSearchResult(
            "hybrid", [], 15, False, 0.2, 0.3, True,
            scope="window", scan_region=(100, 100, 800, 600)
        )
        with patch("builtins.input", return_value="YA"), \
             patch("satou.tools.unified_screen_search.unified_screen_search",
                   return_value=result) as scan:
            self.assertTrue(handle_command('/screen find "Folder"', self.ai))
        scan.assert_called_once_with(
            "Folder", ui_enabled=True, capture_enabled=True,
            ocr_enabled=True, mode="combined", scope="window"
        )

    def test_window_scope_denial_never_scans(self):
        from satou.cli import handle_command
        with patch("builtins.input", return_value="tidak"), \
             patch("satou.tools.unified_screen_search.unified_screen_search") as scan:
            self.assertTrue(handle_command('/screen find "Folder"', self.ai))
        scan.assert_not_called()

    def test_bad_scope_does_not_prompt(self):
        from satou.cli import handle_command
        self.ai.settings.screen_search_scope = "unsafe"
        with patch("builtins.input", side_effect=AssertionError("unexpected")):
            self.assertTrue(handle_command('/screen find "Folder"', self.ai))


if __name__ == "__main__":
    unittest.main()
