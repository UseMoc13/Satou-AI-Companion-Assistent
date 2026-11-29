"""C16 G24.3: camera PREVIEW window policy, independent from hand tracking.

Never opens the camera, sends OS input, changes avatar HWND/topmost,
reads screenshots, or logs private window titles/rectangles. Only acts on
the fixed HighGUI title created by our explicitly consented process.

SHOW displays HighGUI. HIDE creates an owned HighGUI window then calls
SW_HIDE while capture/inference continues. OFF creates no window at all.
For TopMost, the preview is only promoted if the *trusted Capri parent*
process windows can be inspected and a non-overlapping corner is found.
We demote it if a Capri window moves over it; never move the avatar.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
import sys

from satou.control.gesture_preview_hover_g245a import (
    PreviewHoverChrome, hit_button,
)

SIZE_PIXELS = {
    "tiny": (240, 180),
    "small": (320, 240),
    "medium": (480, 360),
    "large": (640, 480),
}
CORNERS = ("top_left", "top_right", "bottom_left", "bottom_right")
MODES = ("shown", "hidden", "off")
MARGIN = 18
CHECK_INTERVAL_MS = 1500
THEME_IDS = ("night_city", "modern_black", "night_city_dock")
# Windows DWM uses 0x00BBGGRR COLORREF, not OpenCV's BGR triple.
DWM_CAPTION_PALETTES = {
    "night_city": (0x1B1015, 0xE2B7FF, 0xF5F1EA),
    "modern_black": (0x141414, 0x666666, 0xF5F5F5),
    "night_city_dock": (0x211322, 0xE34CBF, 0xF8EAFB),
}


def layout_candidates(work_area, size, preferred, occupied=()):
    """Pure deterministic positions; never returns off-screen coordinates.

    A nonoverlapping candidate is preferred, beginning with the owner
    requested corner. The size includes a modest Win32 titlebar estimate
    for collision avoidance, not DPI-sensitive camera resolution.
    """
    if (type(preferred) is not str or preferred not in CORNERS or
            type(work_area) not in (tuple, list) or len(work_area) != 4 or
            type(size) not in (tuple, list) or len(size) != 2 or
            any(type(n) is not int for n in (*work_area, *size))):
        return None
    left, top, right, bottom = work_area
    width, height = size
    if (right <= left or bottom <= top or width < 80 or height < 60 or
            width > right - left - 8 or height > bottom - top - 8):
        return None
    w = width + 20
    h = height + 54
    choices = (preferred,) + tuple(x for x in CORNERS if x != preferred)
    for label in choices:
        x = (left + MARGIN if label.endswith("left") else
             right - MARGIN - w)
        y = (top + MARGIN if label.startswith("top") else
             bottom - MARGIN - h)
        x = min(max(x, left), max(left, right - w))
        y = min(max(y, top), max(top, bottom - h))
        rect = (x, y, x + w, y + h)
        if not any(intersects(rect, o) for o in occupied):
            return (x, y, True)
    # No safe nonoverlapping slot exists: use requested corner but NEVER
    # grant TopMost; the compositor retains normal foreground priorities.
    label = preferred
    x = left + MARGIN if label.endswith("left") else right - MARGIN - w
    y = top + MARGIN if label.startswith("top") else bottom - MARGIN - h
    return (min(max(x, left), max(left, right - w)),
            min(max(y, top), max(top, bottom - h)), False)


def intersects(a, b) -> bool:
    try:
        return (a[0] < b[2] and b[0] < a[2] and
                a[1] < b[3] and b[1] < a[3])
    except (TypeError, ValueError, IndexError):
        return True  # fail closed on unknown parent window geometry.


def valid_parent_pid(raw) -> int | None:
    if (type(raw) is not str or not raw or len(raw) > 10 or
            not raw.isascii() or not raw.isdecimal()):
        return None
    pid = int(raw)
    return pid if 1 <= pid < 2**31 else None


class _Win32WindowGuard:
    """Read only Capri PID window rectangles; mutate ONLY our preview HWND."""

    def __init__(self, title, parent_pid):
        self.title = title
        self.parent_pid = parent_pid
        self.api = None
        self.dwm = None
        self._topmost = False
        self._last_xy = None
        self._original_style = None
        self._drag_anchor = None
        if sys.platform != "win32" or type(title) is not str:
            return
        try:
            api = ctypes.WinDLL("user32", use_last_error=True)
            api.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
            api.FindWindowW.restype = wintypes.HWND
            api.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
            api.ShowWindow.restype = wintypes.BOOL
            api.SetWindowPos.argtypes = [
                wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                ctypes.c_int, ctypes.c_int, wintypes.UINT]
            api.SetWindowPos.restype = wintypes.BOOL
            api.GetWindowRect.argtypes = [
                wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
            api.GetWindowRect.restype = wintypes.BOOL
            api.IsWindowVisible.argtypes = [wintypes.HWND]
            api.IsWindowVisible.restype = wintypes.BOOL
            api.IsIconic.argtypes = [wintypes.HWND]
            api.IsIconic.restype = wintypes.BOOL
            api.IsZoomed.argtypes = [wintypes.HWND]
            api.IsZoomed.restype = wintypes.BOOL
            api.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
            api.GetCursorPos.restype = wintypes.BOOL
            api.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
            api.GetWindowLongW.restype = ctypes.c_long
            api.SetWindowLongW.argtypes = [
                wintypes.HWND, ctypes.c_int, ctypes.c_long]
            api.SetWindowLongW.restype = ctypes.c_long
            api.GetWindowThreadProcessId.argtypes = [
                wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
            api.GetWindowThreadProcessId.restype = wintypes.DWORD
            api.SystemParametersInfoW.argtypes = [
                wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.UINT]
            api.SystemParametersInfoW.restype = wintypes.BOOL
            cbtype = ctypes.WINFUNCTYPE(
                wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            api.EnumWindows.argtypes = [cbtype, wintypes.LPARAM]
            api.EnumWindows.restype = wintypes.BOOL
            self._cbtype = cbtype
            self.api = api
            # DWM caption styling is OPTIONAL. If Windows/version does
            # not support it, themed camera pixels still display.
            try:
                dwm_api = ctypes.WinDLL("dwmapi", use_last_error=True)
                dwm = dwm_api.DwmSetWindowAttribute
                dwm.argtypes = [
                    wintypes.HWND, wintypes.DWORD,
                    ctypes.c_void_p, wintypes.DWORD,
                ]
                dwm.restype = ctypes.c_long
                self.dwm = dwm
            except (OSError, AttributeError, TypeError, ValueError):
                self.dwm = None
        except (OSError, AttributeError, TypeError, ValueError):
            self.api = None

    def _preview_hwnd(self):
        # A title match alone is NOT proof of ownership. A foreign app
        # can create an identically named window; never ShowWindow or
        # SetWindowPos against another process' HWND.
        if not self.api:
            return None
        hwnd = self.api.FindWindowW(None, self.title)
        if not hwnd:
            return None
        pid = wintypes.DWORD(0)
        if not self.api.GetWindowThreadProcessId(
                hwnd, ctypes.byref(pid)):
            return None
        return hwnd if pid.value == os.getpid() else None

    def hide_native_caption(self) -> bool:
        """Remove only our own HighGUI WS_CAPTION, preserving resize border.

        A failed Win32 style mutation is never considered success. The
        ordinary native title bar stays available when this cannot work.
        """
        try:
            hwnd = self._preview_hwnd()
            if not hwnd or not self.api:
                return False
            reset_error = getattr(ctypes, "set_last_error", lambda _: None)
            last_error = getattr(ctypes, "get_last_error", lambda: 0)
            reset_error(0)
            style = self.api.GetWindowLongW(hwnd, -16)  # GWL_STYLE
            if style == 0 and last_error() != 0:
                return False
            if not (style & 0x00C00000):  # WS_CAPTION
                return self._original_style is not None
            # Keep WS_THICKFRAME for ordinary edge-resizing; do not
            # remove TopMost/permission or alter any parent Capri HWND.
            new_style = style & ~0x00C00000
            reset_error(0)
            previous = self.api.SetWindowLongW(hwnd, -16, new_style)
            if previous == 0 and last_error() != 0:
                return False
            # SWP_FRAMECHANGED | NOSIZE | NOMOVE | NOZORDER | NOACTIVATE.
            if not self.api.SetWindowPos(
                    hwnd, wintypes.HWND(0), 0, 0, 0, 0,
                    0x0020 | 0x0001 | 0x0002 | 0x0004 | 0x0010):
                self.api.SetWindowLongW(hwnd, -16, style)
                return False
            self._original_style = style
            return True
        except (OSError, AttributeError, TypeError, ValueError):
            return False

    def restore_native_caption(self) -> bool:
        try:
            hwnd = self._preview_hwnd()
            if not hwnd or not self.api or self._original_style is None:
                return False
            style = self._original_style
            self.api.SetWindowLongW(hwnd, -16, style)
            self.api.SetWindowPos(
                hwnd, wintypes.HWND(0), 0, 0, 0, 0,
                0x0020 | 0x0001 | 0x0002 | 0x0004 | 0x0010)
            self._original_style = None
            return True
        except (OSError, AttributeError, TypeError, ValueError):
            return False

    def cursor_over(self) -> bool:
        """Poll for exit from the preview; never alter/read mouse input."""
        try:
            hwnd = self._preview_hwnd()
            if not hwnd or self.api.IsIconic(hwnd):
                return False
            p = wintypes.POINT()
            rect = wintypes.RECT()
            return bool(
                self.api.GetCursorPos(ctypes.byref(p)) and
                self.api.GetWindowRect(hwnd, ctypes.byref(rect)) and
                rect.left <= p.x < rect.right and
                rect.top <= p.y < rect.bottom)
        except (OSError, AttributeError, TypeError, ValueError):
            return False

    def is_maximized(self) -> bool:
        try:
            hwnd = self._preview_hwnd()
            return bool(hwnd and self.api.IsZoomed(hwnd))
        except (OSError, AttributeError, TypeError, ValueError):
            return False

    def window_command(self, command: str) -> bool:
        """Only minimize/maximize the owned preview; never target avatar."""
        if command not in ("minimize", "maximize"):
            return False
        try:
            hwnd = self._preview_hwnd()
            if not hwnd:
                return False
            # SW_MINIMIZE=6, SW_MAXIMIZE=3, SW_RESTORE=9.
            mode = (6 if command == "minimize" else
                    9 if self.is_maximized() else 3)
            self.api.ShowWindow(hwnd, mode)
            return True
        except (OSError, AttributeError, TypeError, ValueError):
            return False

    def start_drag(self) -> None:
        """Non-blocking drag from custom HUD header; no cursor injection."""
        self._drag_anchor = None
        try:
            hwnd = self._preview_hwnd()
            if not hwnd or self.is_maximized():
                return
            mouse = wintypes.POINT()
            rect = wintypes.RECT()
            if (self.api.GetCursorPos(ctypes.byref(mouse)) and
                    self.api.GetWindowRect(hwnd, ctypes.byref(rect))):
                self._drag_anchor = (mouse.x, mouse.y,
                                     rect.left, rect.top)
        except (OSError, AttributeError, TypeError, ValueError):
            return

    def update_drag(self) -> None:
        if self._drag_anchor is None:
            return
        try:
            hwnd = self._preview_hwnd()
            mouse = wintypes.POINT()
            if not hwnd or not self.api.GetCursorPos(ctypes.byref(mouse)):
                return
            old_x, old_y, x, y = self._drag_anchor
            new_x = x + mouse.x - old_x
            new_y = y + mouse.y - old_y
            # SWP_NOSIZE | NOZORDER | NOACTIVATE, own HWND only.
            if self.api.SetWindowPos(
                    hwnd, wintypes.HWND(0), new_x, new_y, 0, 0,
                    0x0001 | 0x0004 | 0x0010):
                self._last_xy = (new_x, new_y)
        except (OSError, AttributeError, TypeError, ValueError):
            return

    def stop_drag(self) -> None:
        self._drag_anchor = None

    def apply_caption(self, theme) -> bool:
        """Style own preview titlebar on Windows 11 where DWM supports it.

        This never calls DWM on Capri/any other HWND; preview HWND must
        match our own Python process ID. All effects are cosmetic.
        """
        if theme not in THEME_IDS or self.dwm is None:
            return False
        try:
            hwnd = self._preview_hwnd()  # verifies os.getpid()
            if not hwnd:
                return False
            pairs = (
                (20, ctypes.c_int(1)),  # immersive dark titlebar
                (35, ctypes.c_uint32(DWM_CAPTION_PALETTES[theme][0])),
                (34, ctypes.c_uint32(DWM_CAPTION_PALETTES[theme][1])),
                (36, ctypes.c_uint32(DWM_CAPTION_PALETTES[theme][2])),
            )
            results = []
            for attr, value in pairs:
                results.append(self.dwm(
                    hwnd, attr, ctypes.byref(value),
                    ctypes.sizeof(value)) == 0)
            return any(results)
        except (OSError, AttributeError, TypeError, ValueError,
                ctypes.ArgumentError):
            return False

    def work_area(self):
        if not self.api:
            return None
        rect = wintypes.RECT()
        if not self.api.SystemParametersInfoW(
                0x0030, 0, ctypes.byref(rect), 0):  # SPI_GETWORKAREA
            return None
        return (rect.left, rect.top, rect.right, rect.bottom)

    def parent_windows(self):
        """None means NOT VERIFIED; [] means verified no visible windows."""
        if not self.api or self.parent_pid is None:
            return None
        result = []
        def callback(hwnd, _):
            pid = wintypes.DWORD(0)
            if (not self.api.IsWindowVisible(hwnd) or
                    self.api.IsIconic(hwnd) or
                    not self.api.GetWindowThreadProcessId(
                        hwnd, ctypes.byref(pid)) or
                    pid.value != self.parent_pid):
                return True
            rect = wintypes.RECT()
            if self.api.GetWindowRect(hwnd, ctypes.byref(rect)):
                if rect.right > rect.left and rect.bottom > rect.top:
                    result.append((rect.left, rect.top, rect.right, rect.bottom))
            else:
                # Couldn't inspect a potentially overlapping Capri window.
                result.append(None)
            return True
        try:
            cb = self._cbtype(callback)
            if not self.api.EnumWindows(cb, 0):
                return None
            return result
        except (OSError, AttributeError, TypeError, ValueError):
            return None

    def hide(self) -> bool:
        try:
            hwnd = self._preview_hwnd()
            if not hwnd:
                return False
            self.api.ShowWindow(hwnd, 0)  # SW_HIDE (void-like return)
            return not bool(self.api.IsWindowVisible(hwnd))
        except (OSError, AttributeError, ValueError, TypeError):
            return False

    def guard(self, preferred, size, request_topmost) -> bool:
        """Never raise. If parent unavailable, keep preview NOT TOPMOST.

        Returns whether this owned preview HWND is confirmed topmost-safe.
        No HWND from another process is ever passed to SetWindowPos.
        """
        try:
            hwnd = self._preview_hwnd()
            area = self.work_area()
            parents = self.parent_windows()
            if not hwnd or area is None:
                return False
            # Do not interpret 'no access to Capri windows' as permission
            # for TopMost. An unknown parent geometry cannot be bypassed.
            placement = None
            kept_current = False
            if self._last_xy is not None and parents is not None:
                # Respect the user's live preview dragging/position:
                # do not pull it back to the initial preferred corner
                # every 1.5s. Only relocate when it overlaps Capri.
                current = wintypes.RECT()
                if self.api.GetWindowRect(hwnd, ctypes.byref(current)):
                    current_rect = (
                        current.left, current.top,
                        current.right, current.bottom)
                    if (current.right > current.left and
                            current.bottom > current.top and
                            not any(intersects(current_rect, p)
                                    for p in parents)):
                        placement = (current.left, current.top, True)
                        kept_current = True
            if placement is None:
                placement = layout_candidates(
                    area, size, preferred, occupied=parents or ())
            if placement is None:
                return False
            x, y, no_overlap = placement
            allowed = (request_topmost is True and
                       parents is not None and no_overlap)
            # HWND_TOPMOST=-1, HWND_NOTOPMOST=-2; flags SWP_NOSIZE,
            # SWP_NOACTIVATE, SWP_NOOWNERZORDER, SWP_NOSENDCHANGING.
            insert = wintypes.HWND(-1 if allowed else -2)
            flags = 0x0001 | 0x0010 | 0x0200 | 0x0400
            # Never snap a manually moved window back when it still
            # avoids Capri and the requested topmost layer is unchanged.
            if kept_current and self._topmost == allowed:
                self._last_xy = (x, y)
                return allowed
            # Move only if placement/layer changes, not each camera frame.
            if self._last_xy != (x, y) or self._topmost != allowed:
                if not self.api.SetWindowPos(
                        hwnd, insert, x, y, 0, 0, flags):
                    return False
                self._last_xy = (x, y)
                self._topmost = allowed
            if parents is not None and not no_overlap:
                # No free corner at all: explicitly keep our preview
                # below normal Capri windows too, rather than merely
                # removing its TopMost state. Never alter Capri HWNDs.
                # HWND_BOTTOM=1, SWP_NOMOVE=0x0002.
                self.api.SetWindowPos(
                    hwnd, wintypes.HWND(1), 0, 0, 0, 0, flags | 0x0002)
            return allowed
        except (OSError, AttributeError, TypeError, ValueError):
            return False


class PreviewWindow:
    """Manages only HighGUI presentation; no change to camera/inference."""

    def __init__(self, title, mode="shown", size="medium",
                 position="top_right", topmost=False, parent_pid=None,
                 theme="night_city"):
        if (type(title) is not str or not title or
                type(mode) is not str or mode not in MODES or
                type(size) is not str or size not in SIZE_PIXELS or
                type(position) is not str or position not in CORNERS or
                type(topmost) is not bool or
                type(theme) is not str or theme not in THEME_IDS):
            raise ValueError("invalid_preview_layout")
        self.title = title
        self.mode = mode
        self.theme = theme
        self.size = SIZE_PIXELS[size]
        self.position = position
        self.topmost = topmost
        self.guard = _Win32WindowGuard(title, parent_pid)
        self.created = False
        self.failed = False
        self._last_guard = None
        self._chrome = None
        self._chrome_enabled = False
        self._close_requested = False

    def _on_mouse(self, event, x, y, flags=0, userdata=None):
        if self._chrome is None:
            return
        self._chrome.on_mouse(event, x, y, flags, userdata)
        if event == 1 and 0 <= y <= 32 and hit_button(
                self._chrome.width, self._chrome.height, x, y) is None:
            self.guard.start_drag()
        elif event == 0:
            self.guard.update_drag()
        elif event == 4:
            self.guard.stop_drag()

    def draw_hover_controls(self, cv2, frame):
        if self.mode != "shown" or not self._chrome_enabled:
            return frame
        try:
            return self._chrome.draw(
                cv2, frame, pointer_over=self.guard.cursor_over(),
                theme=self.theme)
        except Exception:
            # If drawing ever fails after native caption removal,
            # restore the ordinary Windows controls rather than leaving
            # an unclosable preview. F12 remains active throughout.
            try:
                self.guard.restore_native_caption()
            except Exception:
                pass
            self._chrome_enabled = False
            self._chrome = None
            return frame

    def apply_hover_action(self) -> bool:
        """Apply queued button intent on owner thread after HighGUI pump.

        Returns True only for an intentional CLOSE that must terminate the
        gesture owner loop through its normal release/finally safety path.
        """
        if not self._chrome_enabled or self._chrome is None:
            return False
        action = self._chrome.take_action()
        if action == "close":
            self._close_requested = True
        elif action in ("minimize", "maximize"):
            try:
                self.guard.window_command(action)
            except Exception:
                pass
        return self._close_requested

    def prepare(self, cv2) -> bool:
        if self.mode == "off" or self.created or self.failed:
            return self.created
        # Hidden preview HWND stays allocated to compare with OFF mode,
        # but no imshow, overlay painting, image scaling or event pump
        # happens. If OS hide fails, destroy the window immediately.
        try:
            if not hasattr(cv2, "namedWindow"):
                if self.mode == "hidden":
                    self.failed = True
                    return False
                self.created = True  # legacy fake HighGUI test doubles
                return True
            cv2.namedWindow(self.title, getattr(cv2, "WINDOW_NORMAL", 0))
            if hasattr(cv2, "resizeWindow"):
                cv2.resizeWindow(self.title, *self.size)
            if self.mode == "shown":
                # Cosmetic only; Windows may ignore unsupported DWM
                # attributes without changing the camera lifecycle.
                try:
                    self.guard.apply_caption(self.theme)
                except (OSError, AttributeError, TypeError, ValueError):
                    pass
                # Only replace native controls after a real HighGUI mouse
                # callback is installed; failed setup retains old titlebar.
                if (hasattr(cv2, "setMouseCallback") and
                        hasattr(self.guard, "hide_native_caption")):
                    try:
                        self._chrome = PreviewHoverChrome()
                        cv2.setMouseCallback(self.title, self._on_mouse)
                        if self.guard.hide_native_caption():
                            self._chrome_enabled = True
                        else:
                            self._chrome = None
                    except Exception:
                        try:
                            self.guard.restore_native_caption()
                        except Exception:
                            pass
                        self._chrome = None
                        self._chrome_enabled = False
            if self.mode == "hidden":
                if not self.guard.hide():
                    if hasattr(cv2, "destroyWindow"):
                        cv2.destroyWindow(self.title)
                    self.failed = True
                    return False
            self.created = True
            return True
        except Exception:
            # HighGUI raises cv2.error (not always a RuntimeError).
            # Visual failure must NOT cancel an approved camera session.
            try:
                cv2.destroyWindow(self.title)
            except Exception:
                pass
            self.failed = True
            return False

    def ensure_layout(self, now_ms) -> None:
        if (self.mode != "shown" or not self.created or
                type(now_ms) is not int or now_ms < 0 or
                (self._last_guard is not None and
                 now_ms - self._last_guard < CHECK_INTERVAL_MS)):
            return
        if self._chrome_enabled and self.guard.is_maximized():
            return
        if self._last_guard is not None and not self.topmost:
            # Initial placement only for ordinary preview windows.
            # No need to enumerate Capri windows on every live frame.
            return
        self._last_guard = now_ms
        try:
            self.guard.guard(self.position, self.size, self.topmost)
        except Exception:
            # TopMost/placement is optional display-only behavior.
            # Never terminate camera or OS-input safety gates for it.
            return
