"""C16 G24.4 preview themes: synthetic drawing, Win32 chrome and CLI.

Fake frames & DWM only. Never opens camera, video preview, Windows input,
voice, LLM, filesystem, clipboard, or the native desktop.
"""
from __future__ import annotations

import ctypes
import os
import unittest
from ctypes import wintypes
from dataclasses import fields

from satou.control.gesture_preview_themes_g244 import (
    THEMES, PALETTES, MAX_LABEL_CHARS, safe_label, render_preview,
)
from satou.control.gesture_preview_window_g243 import (
    PreviewWindow, THEME_IDS, DWM_CAPTION_PALETTES, _Win32WindowGuard,
)
from satou.control.gesture_preview_pacing_g194 import PreviewPacer
from satou.control.gesture_tuning_g15 import GestureTuning, parse_capri_args
from test_c16_g243_preview_window import new_args


class FakeFrame:
    def __init__(self, height=480, width=640):
        self.shape = (height, width, 3)


class FakeCV:
    FONT_HERSHEY_SIMPLEX = 0
    LINE_AA = 16
    INTER_AREA = 3
    INTER_LINEAR = 1
    BORDER_CONSTANT = 0
    WINDOW_NORMAL = 0

    def __init__(self):
        self.operations = []

    def resize(self, image, size, interpolation):
        self.operations.append(("resize", size, interpolation))
        return FakeFrame(size[1], size[0])

    def copyMakeBorder(self, image, top, bottom, left, right, border, value):
        self.operations.append((
            "letterbox", top, bottom, left, right, border, value))
        return FakeFrame(image.shape[0] + top + bottom,
                         image.shape[1] + left + right)

    def rectangle(self, image, start, end, color, thickness):
        self.operations.append(("rect", start, end, color, thickness))

    def line(self, image, start, end, color, thickness):
        self.operations.append(("line", start, end, color, thickness))

    def putText(self, image, label, origin, font, scale,
                color, thickness, line_type):
        self.operations.append(
            ("text", label, origin, scale, color, thickness))

    def getTextSize(self, label, font, scale, thickness):
        return ((round(len(label) * max(scale, .01) * 11), 14), 1)

    def namedWindow(self, name, flag):
        self.operations.append(("named", name, flag))

    def resizeWindow(self, name, width, height):
        self.operations.append(("window_size", name, width, height))

    def destroyWindow(self, name):
        self.operations.append(("destroy", name))


def themed(cv=None, **kwargs):
    cv = cv if cv is not None else FakeCV()
    opts = dict(
        theme="night_city", size="medium", pose="shaka",
        state="mapped_keyboard_slot_1", action="keyboard_slot_1",
        mapping_active=True, cursor_landmark=8, moves=3,
        left_clicks=1, right_clicks=2, scrolls=4,
        rate="CLICK 1/12 SCROLL 4/100",
        hint="OPEN PALM THEN REARM",
    )
    opts.update(kwargs)
    return cv, render_preview(cv, FakeFrame(), **opts)


def texts(cv):
    return [op[1] for op in cv.operations if op[0] == "text"]


class FakeCaption:
    def __init__(self, owner=True, win32_result=0):
        self.owner = owner
        self.calls = []
        self.return_code = win32_result

    def FindWindowW(self, _, title):
        return 77

    def GetWindowThreadProcessId(self, hwnd, output):
        pointer = ctypes.cast(output, ctypes.POINTER(wintypes.DWORD))
        pointer[0] = os.getpid() if self.owner else os.getpid() + 1
        return 1

    def DwmSetWindowAttribute(self, hwnd, attribute, pointer, size):
        if size != 4:
            return -1
        val = ctypes.cast(pointer, ctypes.POINTER(ctypes.c_uint32))[0]
        self.calls.append((hwnd, attribute, val))
        return self.return_code


class FakeCaptionGuard:
    def __init__(self):
        self.applied = []

    def apply_caption(self, theme):
        self.applied.append(theme)
        return True

    def hide(self):
        self.applied.append("hide")
        return True


class G244ThemeTests(unittest.TestCase):
    def test_exact_three_themes(self):
        self.assertEqual(THEMES, ("night_city", "modern_black", "night_city_dock"))
        self.assertEqual(THEMES, THEME_IDS)

    def test_two_distinct_panels(self):
        self.assertNotEqual(
            PALETTES["night_city"]["panel"],
            PALETTES["modern_black"]["panel"])

    def test_two_distinct_accent_colors(self):
        self.assertNotEqual(
            PALETTES["night_city"]["accent"],
            PALETTES["modern_black"]["accent"])

    def test_modern_black_has_greyscale_palette(self):
        for key, color in PALETTES["modern_black"].items():
            if key == "live":
                continue  # muted single status tint
            self.assertEqual(len(set(color)), 1)

    def test_all_bgr_components_bounded(self):
        for palette in PALETTES.values():
            for color in palette.values():
                self.assertEqual(len(color), 3)
                self.assertTrue(all(type(x) is int and 0 <= x <= 255
                                    for x in color))

    def test_frame_output_is_new_and_sized_medium(self):
        cv = FakeCV()
        src = FakeFrame()
        result = render_preview(
            cv, src, theme="night_city", size="medium",
            pose="open_palm", state="paused", action="pause_release",
            mapping_active=True)
        self.assertIsNot(result, src)
        self.assertEqual(result.shape, (360, 480, 3))

    def test_all_four_sizes_have_real_rendered_canvas(self):
        for size, expected in (
            ("tiny", (180, 240, 3)),
            ("small", (240, 320, 3)),
            ("medium", (360, 480, 3)),
            ("large", (480, 640, 3)),
        ):
            with self.subTest(size=size):
                cv, image = themed(size=size)
                self.assertEqual(image.shape, expected)
                self.assertTrue(any(op[0] == "resize"
                                    for op in cv.operations))

    def test_sixteen_nine_camera_is_letterboxed(self):
        cv = FakeCV()
        image = render_preview(
            cv, FakeFrame(720, 1280), theme="modern_black",
            size="medium", pose="open_palm", state="paused",
            action="release", mapping_active=False)
        self.assertEqual(image.shape, (360, 480, 3))
        self.assertTrue(any(op[0] == "letterbox"
                            for op in cv.operations))

    def test_four_three_camera_needs_no_letterbox(self):
        cv, _ = themed(cv=FakeCV(), size="medium")
        self.assertFalse(any(op[0] == "letterbox"
                             for op in cv.operations))

    def test_night_city_has_distinct_corner_brackets(self):
        cv, _ = themed(theme="night_city")
        self.assertGreaterEqual(
            sum(op[0] == "line" for op in cv.operations), 10)

    def test_dock_theme_has_segmented_edges(self):
        cv, _ = themed(theme="night_city_dock", size="medium")
        self.assertGreaterEqual(
            sum(op[0] == "rect" for op in cv.operations), 11)
        self.assertGreaterEqual(
            sum(op[0] == "line" for op in cv.operations), 10)
        self.assertTrue(any("NIGHT CITY DOCK" in t for t in texts(cv)))

    def test_dock_theme_works_at_all_sizes(self):
        for size in ("tiny", "small", "medium", "large"):
            with self.subTest(size=size):
                cv, frame = themed(theme="night_city_dock", size=size)
                self.assertEqual(frame.shape[:2],
                                 {"tiny": (180, 240), "small": (240, 320),
                                  "medium": (360, 480),
                                  "large": (480, 640)}[size])
                self.assertTrue(any("F12" in t for t in texts(cv)))

    def test_modern_black_uses_minimal_lines(self):
        cv, _ = themed(theme="modern_black")
        self.assertLessEqual(
            sum(op[0] == "line" for op in cv.operations), 3)

    def test_night_city_title_is_rendered(self):
        cv, _ = themed(theme="night_city")
        self.assertTrue(any("NIGHT CITY" in t for t in texts(cv)))

    def test_modern_black_title_is_rendered(self):
        cv, _ = themed(theme="modern_black")
        self.assertTrue(any("MODERN BLACK" in t for t in texts(cv)))

    def test_f12_stop_hint_always_visible(self):
        for theme in THEMES:
            for size in ("tiny", "medium"):
                cv, _ = themed(theme=theme, size=size)
                self.assertTrue(any("F12" in t for t in texts(cv)))

    def test_pose_and_action_are_rendered(self):
        cv, _ = themed()
        self.assertTrue(any("SHAKA" in t for t in texts(cv)))
        self.assertTrue(any("KEYBOARD" in t for t in texts(cv)))

    def test_status_and_cursor_counts_are_rendered(self):
        cv, _ = themed()
        self.assertTrue(any("STATE" in t for t in texts(cv)))
        self.assertTrue(any("CURSOR L8" in t for t in texts(cv)))

    def test_large_screen_has_room_for_rate_and_hint(self):
        cv, _ = themed(size="large")
        labels = " ".join(texts(cv))
        self.assertIn("REARM", labels)
        self.assertIn("CLICK", labels)

    def test_tiny_display_is_deliberately_minimal(self):
        cv_small, _ = themed(size="tiny")
        cv_big, _ = themed(size="large")
        self.assertLess(len(texts(cv_small)), len(texts(cv_big)))

    def test_show_only_bounded_labels(self):
        cv, _ = themed(pose="x" * 200, state="x" * 200,
                       action="x" * 200)
        self.assertTrue(all(len(t) <= MAX_LABEL_CHARS + 22
                            for t in texts(cv)))

    def test_safe_label_rejects_html_and_nonascii(self):
        self.assertEqual(safe_label("<script>💜 hello"), "script hello")

    def test_safe_label_rejects_nontext_data(self):
        for value in (None, 123, [], {}, True):
            self.assertEqual(safe_label(value), "-")

    def test_safe_label_length_limit(self):
        self.assertEqual(len(safe_label("A" * 1000)), MAX_LABEL_CHARS)

    def test_unsupported_theme_fails_closed(self):
        for invalid in ("rainbow", "../file", "", "NIGHT_CITY", None, 1):
            with self.assertRaises(ValueError):
                themed(theme=invalid)

    def test_unsupported_size_fails_closed(self):
        for invalid in ("fullscreen", "zero", None, 0):
            with self.assertRaises(ValueError):
                themed(size=invalid)

    def test_nonbool_mapping_flag_fails_closed(self):
        with self.assertRaises(ValueError):
            themed(mapping_active=1)

    def test_invalid_frame_shape_fails_closed(self):
        cv = FakeCV()
        with self.assertRaises(ValueError):
            render_preview(
                cv, FakeFrame(0, 640),
                theme="night_city", size="small",
                pose="none", state="paused", action="none",
                mapping_active=False)

    def test_hide_and_off_never_schedule_paint(self):
        for mode in ("hidden", "off"):
            pacer = PreviewPacer(enabled=mode == "shown")
            self.assertFalse(pacer.should_draw(0))
            self.assertFalse(pacer.should_pump(0))

    def test_show_preview_pacing_still_scheduled(self):
        pacer = PreviewPacer(enabled=True)
        self.assertTrue(pacer.should_draw(0))

    def test_legacy_theme_default_is_night_city(self):
        self.assertEqual(GestureTuning().preview_theme, "night_city")
        self.assertEqual(PreviewWindow("owned").theme, "night_city")
        tuning_fields = [item.name for item in fields(GestureTuning)]
        self.assertEqual(tuning_fields[-1], "preview_theme")
        self.assertEqual(tuning_fields.index("cursor_landmark"), 16)

    def test_legacy_25_args_keep_default_theme(self):
        old = parse_capri_args(new_args())
        self.assertIsNotNone(old)
        self.assertEqual(old.preview_theme, "night_city")

    def test_new_26_args_accept_modern_black(self):
        args = new_args("shown", "tiny", "bottom_left", "1")
        args.append("modern_black")
        parsed = parse_capri_args(args)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.preview_theme, "modern_black")
        self.assertEqual(parsed.preview_size, "tiny")
        self.assertTrue(parsed.preview_topmost)

    def test_new_26_args_accept_night_city(self):
        parsed = parse_capri_args(new_args() + ["night_city"])
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.preview_theme, "night_city")

    def test_new_26_args_reject_arbitrary_theme(self):
        for theme in ("exe", "admin", "C:/files", "", "Black"):
            self.assertIsNone(parse_capri_args(new_args() + [theme]))

    def test_new_26_args_reject_invalid_topmost(self):
        args = new_args(topmost="sudo") + ["modern_black"]
        self.assertIsNone(parse_capri_args(args))

    def test_rate_windows_survive_new_format(self):
        args = new_args() + ["modern_black"]
        args[19] = "10"  # drag rate period
        args[20] = "15"  # scroll rate period
        p = parse_capri_args(args)
        self.assertIsNotNone(p)
        self.assertEqual(p.drag_rate_window_seconds, 10)
        self.assertEqual(p.scroll_rate_window_seconds, 15)

    def test_rate_windows_survive_g243_format(self):
        args = new_args()
        args[19] = "20"
        args[20] = "30"
        p = parse_capri_args(args)
        self.assertIsNotNone(p)
        self.assertEqual(p.drag_rate_window_seconds, 20)
        self.assertEqual(p.scroll_rate_window_seconds, 30)

    def test_preview_window_accepts_both_themes(self):
        for name in THEMES:
            view = PreviewWindow("owned", theme=name)
            self.assertEqual(view.theme, name)

    def test_preview_window_rejects_untrusted_theme(self):
        for theme in ("", "cmd", 0, None):
            with self.assertRaises(ValueError):
                PreviewWindow("owned", theme=theme)

    def test_dock_caption_palette_differs_from_old_themes(self):
        self.assertNotEqual(
            DWM_CAPTION_PALETTES["night_city_dock"],
            DWM_CAPTION_PALETTES["night_city"])
        self.assertNotEqual(
            DWM_CAPTION_PALETTES["night_city_dock"],
            DWM_CAPTION_PALETTES["modern_black"])

    def test_caption_palettes_are_distinct(self):
        self.assertNotEqual(
            DWM_CAPTION_PALETTES["night_city"],
            DWM_CAPTION_PALETTES["modern_black"])

    def test_dwm_dark_caption_only_for_own_window(self):
        fake = FakeCaption(owner=True)
        guard = _Win32WindowGuard("owned", None)
        guard.api = fake
        guard.dwm = fake.DwmSetWindowAttribute
        self.assertTrue(guard.apply_caption("night_city"))
        self.assertEqual(
            sorted(attr for _, attr, _ in fake.calls), [20, 34, 35, 36])
        self.assertTrue(all(hwnd == 77 for hwnd, _, _ in fake.calls))

    def test_dwm_never_modifies_same_title_foreign_window(self):
        fake = FakeCaption(owner=False)
        guard = _Win32WindowGuard("owned", None)
        guard.api = fake
        guard.dwm = fake.DwmSetWindowAttribute
        self.assertFalse(guard.apply_caption("modern_black"))
        self.assertEqual(fake.calls, [])

    def test_dwm_unsupported_does_not_cancel_preview(self):
        fake = FakeCaption(owner=True, win32_result=-1)
        guard = _Win32WindowGuard("owned", None)
        guard.api = fake
        guard.dwm = fake.DwmSetWindowAttribute
        self.assertFalse(guard.apply_caption("night_city"))

    def test_dwm_absent_does_not_fail(self):
        guard = _Win32WindowGuard("owned", None)
        guard.dwm = None
        self.assertFalse(guard.apply_caption("night_city"))

    def test_prepare_shown_applies_caption_once(self):
        cv = FakeCV()
        view = PreviewWindow("owned", theme="modern_black")
        guard = FakeCaptionGuard()
        view.guard = guard
        self.assertTrue(view.prepare(cv))
        self.assertTrue(view.prepare(cv))
        self.assertEqual(guard.applied, ["modern_black"])

    def test_prepare_hidden_skips_caption(self):
        cv = FakeCV()
        view = PreviewWindow("owned", mode="hidden",
                             theme="night_city")
        guard = FakeCaptionGuard()
        view.guard = guard
        self.assertTrue(view.prepare(cv))
        self.assertEqual(guard.applied, ["hide"])

    def test_prepare_off_creates_no_window_or_caption(self):
        cv = FakeCV()
        view = PreviewWindow("owned", mode="off",
                             theme="modern_black")
        guard = FakeCaptionGuard()
        view.guard = guard
        self.assertFalse(view.prepare(cv))
        self.assertEqual(cv.operations, [])
        self.assertEqual(guard.applied, [])


if __name__ == "__main__":
    unittest.main()
