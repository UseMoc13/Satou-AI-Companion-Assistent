"""G24.5a offline UI chrome tests: no actual HWND, camera or mouse I/O."""
import os
import ctypes
from ctypes import wintypes
import unittest

from satou.control.gesture_preview_hover_g245a import (
    BUTTONS, PreviewHoverChrome, control_rects, hit_button,
)
from satou.control.gesture_preview_window_g243 import (
    PreviewWindow, _Win32WindowGuard,
)


class FakeFrame:
    shape = (180, 240, 3)


class FakeCV:
    WINDOW_NORMAL = 0
    FONT_HERSHEY_SIMPLEX = 0
    LINE_AA = 16

    def __init__(self):
        self.calls = []
        self.mouse_callback = None

    def namedWindow(self, *args):
        self.calls.append(("named",) + args)

    def resizeWindow(self, *args):
        self.calls.append(("resize",) + args)

    def setMouseCallback(self, title, callback):
        self.mouse_callback = callback
        self.calls.append(("mouse_callback", title))

    def rectangle(self, frame, *args):
        self.calls.append(("rect",) + args)

    def putText(self, frame, label, *args):
        self.calls.append(("text", label))

    def destroyWindow(self, title):
        self.calls.append(("destroy", title))


class FakeOwnedGuard:
    def __init__(self, style_ok=True):
        self.style_ok = style_ok
        self.commands = []
        self.drag = []
        self.over = False
        self.maximized = False

    def apply_caption(self, theme):
        return True

    def hide_native_caption(self):
        self.commands.append("borderless_attempt")
        return self.style_ok

    def restore_native_caption(self):
        self.commands.append("restore_caption")
        return True

    def cursor_over(self):
        return self.over

    def window_command(self, action):
        self.commands.append(action)
        return True

    def start_drag(self):
        self.drag.append("start")

    def update_drag(self):
        self.drag.append("move")

    def stop_drag(self):
        self.drag.append("end")

    def is_maximized(self):
        return self.maximized

    def hide(self):
        self.commands.append("hide")
        return True

    def guard(self, *args):
        return False


class FakeStyleAPI:
    def __init__(self, style=0x00C40000, fail_frame=False):
        self.style = style
        self.owner = True
        self.events = []
        self.fail_frame = fail_frame

    def GetWindowLongW(self, hwnd, index):
        self.events.append(("get", hwnd, index))
        return self.style

    def SetWindowLongW(self, hwnd, index, style):
        old = self.style
        self.style = style
        self.events.append(("style", hwnd, index, style))
        return old

    def SetWindowPos(self, hwnd, after, x, y, width, height, flags):
        self.events.append(("pos", hwnd, flags))
        return 0 if self.fail_frame else 1

    def ShowWindow(self, hwnd, mode):
        self.events.append(("show", hwnd, mode))

    def IsZoomed(self, hwnd):
        return bool(self.style & 0x10000000)

    def IsIconic(self, hwnd):
        return False

    def GetCursorPos(self, point):
        p = ctypes.cast(point, ctypes.POINTER(wintypes.POINT)).contents
        p.x, p.y = 20, 20
        return 1

    def GetWindowRect(self, hwnd, pointer):
        rect = ctypes.cast(pointer, ctypes.POINTER(wintypes.RECT)).contents
        rect.left, rect.top, rect.right, rect.bottom = 0, 0, 300, 300
        return 1


class HoverControlTests(unittest.TestCase):
    def view(self, mode="shown", style_ok=True):
        view = PreviewWindow("owned", mode=mode, theme="night_city_dock")
        view.guard = FakeOwnedGuard(style_ok)
        cv = FakeCV()
        self.assertEqual(view.prepare(cv), True)
        return view, cv

    def test_three_exact_actions(self):
        self.assertEqual(BUTTONS, ("minimize", "maximize", "close"))

    def test_three_distinct_hitboxes(self):
        rects = control_rects(240, 180)
        self.assertEqual(set(rects), set(BUTTONS))
        self.assertEqual(len(set(rects.values())), 3)

    def test_small_frames_not_interactive(self):
        self.assertEqual(control_rects(20, 20), {})
        self.assertEqual(control_rects(179, 120), {})

    def test_hitboxes_fit_tiny_and_large(self):
        for width, height in ((240, 180), (640, 480)):
            for x1, y1, x2, y2 in control_rects(
                    width, height).values():
                self.assertGreaterEqual(x1, 0)
                self.assertGreaterEqual(y1, 0)
                self.assertLessEqual(x2, width)
                self.assertLessEqual(y2, height)

    def test_hitboxes_do_not_overlap(self):
        rects = list(control_rects(320, 240).values())
        for i, a in enumerate(rects):
            for b in rects[i + 1:]:
                self.assertLessEqual(a[2], b[0])

    def test_hit_test_all_buttons(self):
        for name, (x1, y1, _, _) in control_rects(
                240, 180).items():
            self.assertEqual(hit_button(240, 180, x1 + 2, y1 + 2),
                             name)

    def test_outside_button_not_action(self):
        self.assertIsNone(hit_button(240, 180, 15, 12))
        self.assertIsNone(hit_button(240, 180, -1, -1))

    def test_noninteger_mouse_inputs_inert(self):
        self.assertIsNone(hit_button(240, 180, 4.5, 5))
        self.assertIsNone(hit_button("240", 180, 5, 5))

    def test_mouse_before_first_frame_inert(self):
        chrome = PreviewHoverChrome()
        chrome.on_mouse(1, 220, 10)
        chrome.on_mouse(4, 220, 10)
        self.assertIsNone(chrome.take_action())

    def test_hover_records_mouse_location(self):
        chrome = PreviewHoverChrome()
        self.assertTrue(chrome.update_dimensions(FakeFrame()))
        chrome.on_mouse(0, 20, 50)
        self.assertTrue(chrome.hover)
        self.assertEqual(chrome.mouse, (20, 50))

    def test_press_and_release_same_button(self):
        chrome = PreviewHoverChrome()
        chrome.update_dimensions(FakeFrame())
        x1, y1, _, _ = control_rects(240, 180)["close"]
        chrome.on_mouse(1, x1 + 2, y1 + 2)
        chrome.on_mouse(4, x1 + 2, y1 + 2)
        self.assertEqual(chrome.take_action(), "close")

    def test_release_elsewhere_never_triggers(self):
        chrome = PreviewHoverChrome()
        chrome.update_dimensions(FakeFrame())
        x1, y1, _, _ = control_rects(240, 180)["close"]
        chrome.on_mouse(1, x1 + 2, y1 + 2)
        chrome.on_mouse(4, 3, 5)
        self.assertIsNone(chrome.take_action())

    def test_mouse_move_never_clicks(self):
        chrome = PreviewHoverChrome()
        chrome.update_dimensions(FakeFrame())
        chrome.on_mouse(0, 221, 12)
        self.assertIsNone(chrome.take_action())

    def test_intent_is_consumed_once(self):
        chrome = PreviewHoverChrome()
        chrome.update_dimensions(FakeFrame())
        x, y, _, _ = control_rects(240, 180)["minimize"]
        chrome.on_mouse(1, x + 2, y + 2)
        chrome.on_mouse(4, x + 2, y + 2)
        self.assertEqual(chrome.take_action(), "minimize")
        self.assertIsNone(chrome.take_action())

    def test_no_hover_does_not_paint(self):
        chrome, cv, frame = PreviewHoverChrome(), FakeCV(), FakeFrame()
        chrome.draw(cv, frame, pointer_over=False)
        self.assertEqual(cv.calls, [])
        # G24.5a1: first frame may paint before mouse enters the window.
        # Geometry MUST exist for later native callback clicks, even
        # though no control pixels are drawn until cursor hover.
        self.assertEqual((chrome.width, chrome.height), (240, 180))
        x, y, _, _ = control_rects(240, 180)["close"]
        chrome.on_mouse(1, x + 2, y + 2)
        chrome.on_mouse(4, x + 2, y + 2)
        self.assertEqual(chrome.take_action(), "close")

    def test_hover_draws_three_buttons_and_f12(self):
        chrome, cv, frame = PreviewHoverChrome(), FakeCV(), FakeFrame()
        self.assertIs(chrome.draw(cv, frame, pointer_over=True), frame)
        self.assertEqual(sum(c[0] == "rect" for c in cv.calls), 6)
        self.assertIn(("text", "F12 STOP"), cv.calls)

    def test_preview_uses_borderless_when_native_and_callback_available(self):
        view, cv = self.view()
        self.assertTrue(view._chrome_enabled)
        self.assertIsNotNone(cv.mouse_callback)
        self.assertIn("borderless_attempt", view.guard.commands)

    def test_failed_style_keeps_native_caption(self):
        view, cv = self.view(style_ok=False)
        self.assertFalse(view._chrome_enabled)
        self.assertIsNone(view._chrome)
        self.assertFalse(view.apply_hover_action())

    def test_hover_paint_only_when_inside_owned_window(self):
        view, cv = self.view()
        view.guard.over = False
        view.draw_hover_controls(cv, FakeFrame())
        self.assertFalse(any(c[0] == "rect" for c in cv.calls))
        view.guard.over = True
        view.draw_hover_controls(cv, FakeFrame())
        self.assertTrue(any(c[0] == "rect" for c in cv.calls))

    def test_minimize_dispatch_only_after_mouseup(self):
        view, cv = self.view()
        view.draw_hover_controls(cv, FakeFrame())
        x, y, _, _ = control_rects(240, 180)["minimize"]
        cv.mouse_callback(1, x + 1, y + 1, 0, None)
        self.assertFalse(view.apply_hover_action())
        cv.mouse_callback(4, x + 1, y + 1, 0, None)
        self.assertFalse(view.apply_hover_action())
        self.assertIn("minimize", view.guard.commands)

    def test_maximize_dispatch_only_owned(self):
        view, cv = self.view()
        view.draw_hover_controls(cv, FakeFrame())
        x, y, _, _ = control_rects(240, 180)["maximize"]
        cv.mouse_callback(1, x + 1, y + 1, 0, None)
        cv.mouse_callback(4, x + 1, y + 1, 0, None)
        self.assertFalse(view.apply_hover_action())
        self.assertIn("maximize", view.guard.commands)

    def test_close_only_requests_normal_owner_loop_stop(self):
        view, cv = self.view()
        view.draw_hover_controls(cv, FakeFrame())
        x, y, _, _ = control_rects(240, 180)["close"]
        cv.mouse_callback(1, x + 1, y + 1, 0, None)
        cv.mouse_callback(4, x + 1, y + 1, 0, None)
        self.assertTrue(view.apply_hover_action())
        self.assertNotIn("close", view.guard.commands)

    def test_header_drag_nonblocking(self):
        view, cv = self.view()
        view.draw_hover_controls(cv, FakeFrame())
        cv.mouse_callback(1, 20, 10, 0, None)
        cv.mouse_callback(0, 25, 12, 0, None)
        cv.mouse_callback(4, 25, 12, 0, None)
        self.assertEqual(view.guard.drag, ["start", "move", "end"])

    def test_hidden_preview_never_registers_hover_callback(self):
        view, cv = self.view(mode="hidden")
        self.assertIsNone(cv.mouse_callback)
        self.assertFalse(view._chrome_enabled)
        self.assertNotIn("borderless_attempt", view.guard.commands)

    def test_same_title_foreign_hwnd_never_style_changed(self):
        guard = _Win32WindowGuard("owned", None)
        api = FakeStyleAPI()
        guard.api = api
        guard._preview_hwnd = lambda: None
        self.assertFalse(guard.hide_native_caption())
        self.assertEqual(api.events, [])

    def test_owned_hwnd_style_only_removes_native_caption(self):
        guard = _Win32WindowGuard("owned", None)
        api = FakeStyleAPI()
        guard.api = api
        guard._preview_hwnd = lambda: 77
        self.assertTrue(guard.hide_native_caption())
        self.assertEqual(api.style & 0x00C00000, 0)
        self.assertNotEqual(api.style & 0x00040000, 0)
        self.assertEqual(api.events[1][1], 77)

    def test_failed_framechange_restores_style(self):
        guard = _Win32WindowGuard("owned", None)
        api = FakeStyleAPI(fail_frame=True)
        guard.api = api
        guard._preview_hwnd = lambda: 77
        old = api.style
        self.assertFalse(guard.hide_native_caption())
        self.assertEqual(api.style, old)

    def test_owned_hwnd_minimize_and_restore(self):
        guard = _Win32WindowGuard("owned", None)
        api = FakeStyleAPI()
        guard.api = api
        guard._preview_hwnd = lambda: 77
        self.assertTrue(guard.window_command("minimize"))
        self.assertTrue(guard.window_command("maximize"))
        self.assertEqual([e[2] for e in api.events if e[0] == "show"],
                         [6, 3])

    def test_invalid_native_command_inert(self):
        guard = _Win32WindowGuard("owned", None)
        api = FakeStyleAPI()
        guard.api = api
        guard._preview_hwnd = lambda: 77
        self.assertFalse(guard.window_command("launch_command"))
        self.assertEqual(api.events, [])


if __name__ == "__main__":
    unittest.main()
