"""G24.3: camera preview WINDOW display policy, offline synthetic QA.

NO real camera, MediaPipe, cursor/keyboard injection, Windows HWND mutations,
process names, screen pixels or cloud calls are made in this suite.
"""
from __future__ import annotations

import ctypes
import os
import unittest

from satou.control.gesture_preview_window_g243 import (
    SIZE_PIXELS, CORNERS, MODES, CHECK_INTERVAL_MS,
    PreviewWindow, _Win32WindowGuard, intersects,
    layout_candidates, valid_parent_pid,
)
from satou.control.gesture_tuning_g15 import GestureTuning, parse_capri_args
from satou.control.gesture_preview_pacing_g194 import PreviewPacer


def new_args(mode="shown", size="medium", position="top_right", topmost="0"):
    base = [
        "--capri-gesture-g20", "balanced", "100", "balanced",
        "100", "240", "0", "0", "1", "100", "100",
        "10", "1" if mode == "shown" else "0", "8", "10", "12",
        "4", "100", "cursor_move", "30", "60",
    ]
    assert len(base) == 21
    return base + [mode, size, position, topmost]


class FakeCV:
    WINDOW_NORMAL = 0

    def __init__(self):
        self.calls = []

    def namedWindow(self, title, flags):
        self.calls.append(("named", title, flags))

    def resizeWindow(self, title, width, height):
        self.calls.append(("resize", title, width, height))

    def destroyWindow(self, title):
        self.calls.append(("destroy", title))


class FakeGuard:
    def __init__(self, hide_result=True):
        self.calls = []
        self.hide_result = hide_result

    def hide(self):
        self.calls.append("hide")
        return self.hide_result

    def guard(self, position, size, topmost):
        self.calls.append((position, size, topmost))
        return topmost


class FakeNativePreviewAPI:
    def __init__(self):
        self.events = []
        self.rect = (100, 100, 440, 395)
        self.fail_next = False

    def GetWindowRect(self, hwnd, out):
        from ctypes import POINTER, cast
        from ctypes import wintypes
        rect = cast(out, POINTER(wintypes.RECT)).contents
        rect.left, rect.top, rect.right, rect.bottom = self.rect
        return 1

    def SetWindowPos(self, hwnd, insert_after, x, y, width, height, flags):
        self.events.append((
            hwnd, ctypes.c_ssize_t(insert_after.value).value, x, y, flags))
        if self.fail_next:
            self.fail_next = False
            return 0
        w = self.rect[2] - self.rect[0]
        h = self.rect[3] - self.rect[1]
        self.rect = (x, y, x + w, y + h)
        return 1


def fake_native_guard(parent_windows):
    native = _Win32WindowGuard("owned", 112233)
    native.api = FakeNativePreviewAPI()
    native._preview_hwnd = lambda: 55
    native.work_area = lambda: (0, 0, 1920, 1040)
    native.parent_windows = lambda: parent_windows
    return native


class G243PreviewWindowTests(unittest.TestCase):
    def test_four_sizes_exact(self):
        self.assertEqual(SIZE_PIXELS, {
            "tiny": (240, 180), "small": (320, 240),
            "medium": (480, 360), "large": (640, 480),
        })

    def test_four_screen_corners_exact(self):
        self.assertEqual(set(CORNERS), {
            "top_left", "top_right", "bottom_left", "bottom_right"})

    def test_three_modes_exact(self):
        self.assertEqual(MODES, ("shown", "hidden", "off"))

    def test_valid_parent_pid(self):
        self.assertEqual(valid_parent_pid("1234"), 1234)
        self.assertEqual(valid_parent_pid("1"), 1)

    def test_invalid_parent_pid_rejected(self):
        for value in (None, "", "0", "cmd", "-1", "22;stop",
                      " 23", "99999999999999999999", 123, "2147483648"):
            self.assertIsNone(valid_parent_pid(value))

    def test_intersects_overlap(self):
        self.assertTrue(intersects((0, 0, 100, 100),
                                   (80, 80, 160, 160)))

    def test_intersects_touching_edges_not_overlap(self):
        self.assertFalse(intersects((0, 0, 100, 100),
                                    (100, 10, 140, 50)))

    def test_invalid_parent_geometry_is_collision(self):
        self.assertTrue(intersects((0, 0, 100, 100), None))

    def test_top_right_position_inside_work_area(self):
        area = (0, 0, 1920, 1040)
        x, y, safe = layout_candidates(
            area, SIZE_PIXELS["medium"], "top_right")
        self.assertTrue(safe)
        self.assertGreaterEqual(x, area[0])
        self.assertLess(x + SIZE_PIXELS["medium"][0], area[2])
        self.assertEqual(y, 18)

    def test_all_requested_corners_distinct(self):
        points = set()
        for corner in CORNERS:
            x, y, safe = layout_candidates(
                (0, 0, 1920, 1040), (320, 240), corner)
            self.assertTrue(safe)
            points.add((x, y))
        self.assertEqual(len(points), 4)

    def test_capri_overlap_switches_to_safe_corner(self):
        area = (0, 0, 1920, 1040)
        first = layout_candidates(area, (320, 240), "top_right")
        x, y, safe = layout_candidates(
            area, (320, 240), "top_right",
            occupied=((1500, 0, 1920, 550),))
        self.assertTrue(safe)
        self.assertNotEqual((x, y), first[:2])

    def test_fully_occupied_screen_disables_topmost(self):
        x, y, safe = layout_candidates(
            (0, 0, 1920, 1040), (320, 240), "top_right",
            occupied=((0, 0, 1920, 1040),))
        self.assertFalse(safe)
        self.assertGreaterEqual(x, 0)
        self.assertGreaterEqual(y, 0)

    def test_invalid_screen_size_fails_closed(self):
        self.assertIsNone(layout_candidates(
            (0, 0, 300, 200), (480, 360), "top_left"))

    def test_invalid_corner_fails_closed(self):
        self.assertIsNone(layout_candidates(
            (0, 0, 1920, 1080), (320, 240), "center"))

    def test_invalid_work_area_fails_closed(self):
        self.assertIsNone(layout_candidates(
            (0, 0, 1920), (320, 240), "top_left"))

    def test_negative_origin_virtual_screen(self):
        x, y, safe = layout_candidates(
            (-1920, 0, 0, 1030), (320, 240), "top_left")
        self.assertTrue(safe)
        self.assertLess(x, 0)
        self.assertGreaterEqual(y, 0)

    def test_mode_off_never_creates_preview_hwnd(self):
        cv = FakeCV()
        view = PreviewWindow("owned", mode="off")
        self.assertFalse(view.prepare(cv))
        self.assertFalse(view.created)
        self.assertEqual(cv.calls, [])

    def test_show_creates_normal_resizable_window(self):
        cv = FakeCV()
        view = PreviewWindow("owned", size="small")
        self.assertTrue(view.prepare(cv))
        self.assertEqual(cv.calls, [
            ("named", "owned", cv.WINDOW_NORMAL),
            ("resize", "owned", 320, 240),
        ])

    def test_prepare_only_once(self):
        cv = FakeCV()
        view = PreviewWindow("owned", size="tiny")
        self.assertTrue(view.prepare(cv))
        self.assertTrue(view.prepare(cv))
        self.assertEqual(len(cv.calls), 2)

    def test_hide_calls_own_window_sw_hide(self):
        cv = FakeCV()
        view = PreviewWindow("owned", mode="hidden")
        guard = FakeGuard()
        view.guard = guard
        self.assertTrue(view.prepare(cv))
        self.assertEqual(guard.calls, ["hide"])
        self.assertEqual(cv.calls[:2],
                         [("named", "owned", 0),
                          ("resize", "owned", 480, 360)])

    def test_hide_failure_destoys_preview_and_never_retries(self):
        cv = FakeCV()
        view = PreviewWindow("owned", mode="hidden")
        guard = FakeGuard(hide_result=False)
        view.guard = guard
        self.assertFalse(view.prepare(cv))
        self.assertTrue(view.failed)
        self.assertFalse(view.prepare(cv))
        self.assertEqual(guard.calls, ["hide"])
        self.assertEqual(cv.calls[-1], ("destroy", "owned"))

    def test_hidden_mode_avoids_painting_and_pump(self):
        view = PreviewWindow("owned", mode="hidden")
        self.assertEqual(view.mode, "hidden")
        p = PreviewPacer(enabled=view.mode == "shown")
        self.assertFalse(p.should_draw(0))
        self.assertFalse(p.should_pump(0))
        self.assertFalse(p.should_probe(0))

    def test_off_mode_avoids_painting_and_pump(self):
        view = PreviewWindow("owned", mode="off")
        p = PreviewPacer(enabled=view.mode == "shown")
        self.assertFalse(p.should_draw(0))
        self.assertFalse(p.should_pump(0))

    def test_shown_mode_keeps_normal_pacing(self):
        view = PreviewWindow("owned", mode="shown")
        p = PreviewPacer(enabled=view.mode == "shown")
        self.assertTrue(p.should_draw(0))
        self.assertTrue(p.should_pump(0))

    def test_topmost_guard_is_bounded_1500ms(self):
        cv = FakeCV()
        view = PreviewWindow("owned", mode="shown", topmost=True)
        guard = FakeGuard()
        view.guard = guard
        self.assertTrue(view.prepare(cv))
        view.ensure_layout(0)
        view.ensure_layout(300)
        view.ensure_layout(1499)
        view.ensure_layout(1500)
        self.assertEqual(guard.calls, [
            ("top_right", (480, 360), True),
            ("top_right", (480, 360), True),
        ])
        self.assertEqual(CHECK_INTERVAL_MS, 1500)

    def test_hidden_window_does_not_activate_topmost(self):
        cv = FakeCV()
        view = PreviewWindow("owned", mode="hidden", topmost=True)
        guard = FakeGuard()
        view.guard = guard
        self.assertTrue(view.prepare(cv))
        view.ensure_layout(0)
        self.assertEqual(guard.calls, ["hide"])

    def test_off_does_not_activate_topmost(self):
        view = PreviewWindow("owned", mode="off", topmost=True)
        guard = FakeGuard()
        view.guard = guard
        view.ensure_layout(0)
        self.assertEqual(guard.calls, [])

    def test_invalid_preview_modes_rejected(self):
        for kwargs in (
            {"mode": "hidden;window"},
            {"size": "fullscreen"},
            {"position": "center"},
            {"topmost": "true"},
        ):
            with self.assertRaises(ValueError):
                PreviewWindow("owned", **kwargs)

    def test_full_new_cli_arg_grammar(self):
        p = parse_capri_args(
            new_args("hidden", "tiny", "bottom_left", "1"))
        self.assertIsNotNone(p)
        self.assertEqual(p.preview_mode, "hidden")
        self.assertEqual(p.preview_size, "tiny")
        self.assertEqual(p.preview_position, "bottom_left")
        self.assertTrue(p.preview_topmost)
        self.assertFalse(p.preview_enabled)

    def test_new_cli_shown_and_off_modes(self):
        self.assertEqual(parse_capri_args(
            new_args("shown")).preview_mode, "shown")
        self.assertEqual(parse_capri_args(
            new_args("off")).preview_mode, "off")

    def test_bad_new_cli_values_rejected(self):
        for args in (
            new_args("other"), new_args(size="giant"),
            new_args(position="floating"),
            new_args(topmost="sudo"),
        ):
            self.assertIsNone(parse_capri_args(args))

    def test_old_cli_preview_off_remains_hidden_metrics(self):
        base = new_args()[:21]
        base[12] = "0"
        old = parse_capri_args(base)
        self.assertIsNotNone(old)
        self.assertEqual(old.preview_mode, "off")
        self.assertFalse(old.preview_enabled)

    def test_direct_bad_tuning_cannot_open_preview(self):
        for kwargs in (
            {"preview_mode": "undocumented"},
            {"preview_size": "123"},
            {"preview_position": "screen_center"},
            {"preview_topmost": 1},
        ):
            with self.assertRaises(ValueError):
                GestureTuning(**kwargs)

    def test_same_title_foreign_hwnd_is_never_targeted(self):
        native = _Win32WindowGuard("owned", None)
        class ForeignWindow:
            def FindWindowW(self, _, title):
                return 55
            def GetWindowThreadProcessId(self, hwnd, out):
                from ctypes import wintypes
                ctypes.cast(out, ctypes.POINTER(wintypes.DWORD))[0] = (
                    os.getpid() + 1)
                return 1
        native.api = ForeignWindow()
        self.assertIsNone(native._preview_hwnd())

    def test_own_process_hwnd_is_allowed_for_local_preview(self):
        native = _Win32WindowGuard("owned", None)
        class OwnedWindow:
            def FindWindowW(self, _, title):
                return 55
            def GetWindowThreadProcessId(self, hwnd, out):
                from ctypes import wintypes
                ctypes.cast(out, ctypes.POINTER(wintypes.DWORD))[0] = (
                    os.getpid())
                return 1
        native.api = OwnedWindow()
        self.assertEqual(native._preview_hwnd(), 55)

    def test_native_topmost_only_our_preview_hwnd(self):
        native = fake_native_guard([(0, 0, 250, 250)])
        self.assertTrue(native.guard(
            "top_right", (320, 240), True))
        self.assertEqual(len(native.api.events), 1)
        self.assertEqual(native.api.events[0][0], 55)
        self.assertEqual(native.api.events[0][1], -1)
        self.assertTrue(native.api.events[0][4] & 0x0010)

    def test_native_never_promotes_when_capri_not_inspectable(self):
        native = fake_native_guard(None)
        self.assertFalse(native.guard(
            "top_right", (320, 240), True))
        self.assertEqual(native.api.events[0][1], -2)

    def test_native_avoids_capri_rect_before_topmost(self):
        native = fake_native_guard([(1500, 0, 1920, 600)])
        self.assertTrue(native.guard(
            "top_right", (320, 240), True))
        self.assertLess(native.api.events[0][2], 1500)

    def test_native_all_corners_blocked_demotes(self):
        native = fake_native_guard([(0, 0, 1920, 1040)])
        self.assertFalse(native.guard(
            "top_right", (320, 240), True))
        self.assertEqual(native.api.events[0][1], -2)
        self.assertEqual(native.api.events[1][0], 55)
        self.assertEqual(native.api.events[1][1], 1)  # HWND_BOTTOM

    def test_native_disabled_topmost_stays_normal(self):
        native = fake_native_guard([])
        self.assertFalse(native.guard(
            "top_right", (320, 240), False))
        self.assertEqual(native.api.events[0][1], -2)

    def test_native_no_repeated_window_movement_after_layout(self):
        native = fake_native_guard([])
        self.assertTrue(native.guard(
            "top_right", (320, 240), True))
        self.assertTrue(native.guard(
            "top_right", (320, 240), True))
        self.assertEqual(len(native.api.events), 1)

    def test_native_failed_move_does_not_claim_topmost(self):
        native = fake_native_guard([])
        native.api.fail_next = True
        self.assertFalse(native.guard(
            "top_right", (320, 240), True))
        self.assertEqual(len(native.api.events), 1)

    def test_invalid_new_flag_count_rejected(self):
        self.assertIsNone(parse_capri_args(new_args()[:-1]))
        self.assertIsNone(parse_capri_args(new_args() + ["extra"]))


if __name__ == "__main__":
    unittest.main()
