"""G14: restricted Win32 mouse output for separately approved gesture control.

No camera acquisition or desktop action on import. The G14 local runtime
owns this cursor only AFTER an exact, per-session consent. Uses SendInput
for bounded left/right/middle clicks, holds and WHEEL/HWHEEL; G22.1 adds
XBUTTON1/2 only after strict foreground/hover HWND validation. G24.2
adds a *separate* strictly preconfigured one-shot keyboard method; never
arbitrary keyboard sequences, URLs or cloud data. Partial button injection
attempts UP-only recovery, never another DOWN.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import ntpath
import sys

from satou.control.gesture_navigation_policy_g221 import (
    navigation_xbutton, trusted_navigation_context,
)

from satou.control.gesture_finger_cursor_g6_3b import FingerWindowsCursor


class _MouseInput(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _Input(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("mi", _MouseInput)]


class GestureWindowsCursor(FingerWindowsCursor):
    # Read-only class capability: must be present on the actual backend,
    # never inferred from the dynamically patched constructor in tests.
    native_move_fallback_capable = True

    def __init__(self, scroll_units: int = 240):
        if type(scroll_units) is not int or scroll_units not in (120, 240, 360):
            raise ValueError("invalid_scroll_units")
        super().__init__()
        self._scroll_units = scroll_units
        self._held = False
        self._held_right = False
        # Assigned TRUE only by the explicitly consented, native Capri
        # owner loop; never enabled for older modes or imported tests.
        self.allow_restricted_move_fallback = False
        self._api.SendInput.argtypes = [
            wintypes.UINT, ctypes.POINTER(_Input), ctypes.c_int]
        self._api.SendInput.restype = wintypes.UINT

    def move(self, x: int, y: int) -> bool:
        """Try normal SetCursorPos, then ONE guarded relative movement.

        SendInput is governed by Windows integrity/UIPI and may be denied;
        never elevate, change desktop security, retry automatically or
        submit clicks. The owner's _move checks readback before accepting.
        """
        if type(x) is not int or type(y) is not int:
            return False
        try:
            if super().move(x, y) is True:
                return True
        except (OSError, ValueError, TypeError, AttributeError):
            return False
        if not getattr(self, "allow_restricted_move_fallback", False):
            return False
        if (getattr(self, "_held", False) or
                getattr(self, "_held_right", False)):
            return False
        try:
            if self.f12_pressed() or self.buttons_pressed():
                return False
            origin = self.position()
            screen = self.bounds()
            from satou.control.gesture_cursor_fallback_g233u import (
                bounded_relative_move,
            )
            step = bounded_relative_move(
                origin, (x, y), (screen.left, screen.top,
                                 screen.width, screen.height))
            if step is None:
                return False
            delta_x, delta_y = step
            packet = (_Input * 1)(_Input(
                0, _MouseInput(delta_x, delta_y, 0, 0x0001, 0, 0)))
            if self._api.SendInput(1, packet, ctypes.sizeof(_Input)) != 1:
                return False
            observed = self.position()
            # The unchanged parent gate enforces post-move readback too.
            # Require a close result HERE so denied/ignored movement is
            # reported as a pause rather than a successful move.
            return (abs(observed[0] - x) <= 6 and
                    abs(observed[1] - y) <= 6)
        except (OSError, TypeError, ValueError, AttributeError):
            return False

    def foreground_identity(self):
        """Read-only foreground handle, never a title/process identity or grant.

        A change merely asks the gesture runtime to pause and re-arm; all
        input/session safety checks remain in their original owner gate.
        """
        try:
            self._api.GetForegroundWindow.argtypes = []
            self._api.GetForegroundWindow.restype = wintypes.HWND
            hwnd = self._api.GetForegroundWindow()
            return int(hwnd) if hwnd else None
        except (OSError, TypeError, ValueError, AttributeError):
            return None

    def clip_status(self) -> str:
        """Read ONLY whether Windows currently confines the OS cursor.

        Never calls ClipCursor (which would change another app's ownership).
        No rectangle, window name, position or monitor layout leaves this
        method; even an unavailable native query produces a fixed label.
        """
        try:
            from satou.control.gesture_handoff_diagnostics_g233z import (
                classify_clip_rect,
            )
            self._api.GetClipCursor.argtypes = [ctypes.POINTER(wintypes.RECT)]
            self._api.GetClipCursor.restype = wintypes.BOOL
            clip = wintypes.RECT()
            if not self._api.GetClipCursor(ctypes.byref(clip)):
                return "unknown"
            # SM_X/YVIRTUALSCREEN = 76/77; CX/CYVIRTUALSCREEN = 78/79.
            virtual_left = int(self._api.GetSystemMetrics(76))
            virtual_top = int(self._api.GetSystemMetrics(77))
            virtual_width = int(self._api.GetSystemMetrics(78))
            virtual_height = int(self._api.GetSystemMetrics(79))
            if virtual_width < 1 or virtual_height < 1:
                return "unknown"
            return classify_clip_rect(
                (int(clip.left), int(clip.top),
                 int(clip.right), int(clip.bottom)),
                (virtual_left, virtual_top, virtual_left + virtual_width,
                 virtual_top + virtual_height))
        except (AttributeError, OSError, TypeError, ValueError,
                OverflowError):
            return "unknown"

    def primary_screen_center(self) -> tuple[int, int]:
        """Center of primary display, not center of combined monitors.

        Called only once after explicit G14.4 session consent and stable
        prearm. This method is a read-only screen-metrics query.
        """
        width = int(self._api.GetSystemMetrics(0))   # SM_CXSCREEN
        height = int(self._api.GetSystemMetrics(1))  # SM_CYSCREEN
        if width < 2 or height < 2:
            raise OSError("invalid_primary_display")
        return (width // 2, height // 2)

    def buttons_pressed(self) -> bool:
        # A synthetic button-down may appear physically pressed according
        # to GetAsyncKeyState. Ignore ONLY the synthetic button we hold.
        # F12, pointer-position takeover and other mouse buttons remain
        # active; physical presses of the same held key cannot be
        # distinguished from our own injected press.
        keys = ((0x01,) if not self._held else ())
        keys += ((0x02,) if not getattr(self, "_held_right", False) else ())
        keys += (0x04, 0x05, 0x06)  # middle, physical XBUTTON1/2
        return any(bool(self._api.GetAsyncKeyState(k) & 0x8000)
                   for k in keys)

    def _send(self, *flags: int) -> bool:
        events = (_Input * len(flags))(*(
            _Input(0, _MouseInput(0, 0, 0, f, 0, 0))
            for f in flags
        ))
        return self._api.SendInput(
            len(events), events, ctypes.sizeof(_Input)) == len(events)

    def send_keyboard_shortcut(self, preset) -> bool:
        """G24.2: one preset only, never a caller-supplied VK/raw key list.

        Called by the existing, consented mapped G19 gate. Does not run
        automatically on gesture camera startup or allow arbitrary tools.
        """
        from satou.control.gesture_keyboard_sendinput_g242 import (
            send_keyboard_shortcut,
        )
        return send_keyboard_shortcut(self, preset)

    def _up_only(self) -> bool:
        try:
            return self._send(0x0004)
        except (OSError, TypeError, ValueError, AttributeError):
            return False

    def press_left(self) -> bool:
        if self._held or getattr(self, "_held_right", False):
            return False
        try:
            if not self._send(0x0002):
                self._up_only()
                return False
            self._held = True
            return True
        except (OSError, TypeError, ValueError, AttributeError):
            self._up_only()
            return False

    def release_left(self) -> bool:
        if not self._held:
            return True
        if self._up_only():
            self._held = False
            return True
        # Keep the held marker so final cleanup can retry UP only; never
        # inject DOWN again. If OS input is blocked, report failure.
        return False

    def press_right(self) -> bool:
        if self._held or getattr(self, "_held_right", False):
            return False
        try:
            if not self._send(0x0008):
                self._right_up_only()
                return False
            self._held_right = True
            return True
        except (OSError, TypeError, ValueError, AttributeError):
            self._right_up_only()
            return False

    def _right_up_only(self) -> bool:
        try:
            return self._send(0x0010)
        except (OSError, TypeError, ValueError, AttributeError):
            return False

    def release_right(self) -> bool:
        if not getattr(self, "_held_right", False):
            return True
        if self._right_up_only():
            self._held_right = False
            return True
        # Leave marker held to retry RIGHTUP in bounded cleanup.
        return False

    def _single_click(self, down: int, up: int) -> bool:
        if self._held or getattr(self, "_held_right", False):
            return False
        try:
            if self._send(down, up):
                return True
            # Partial delivery can leave the OS button down. Do not retry
            # the DOWN; only attempt release.
            self._send(up)
            return False
        except (OSError, TypeError, ValueError, AttributeError):
            try:
                self._send(up)
            except (OSError, TypeError, ValueError, AttributeError):
                pass
            return False

    def click_left(self) -> bool:
        return self._single_click(0x0002, 0x0004)

    def click_right(self) -> bool:
        return self._single_click(0x0008, 0x0010)

    def click_middle(self) -> bool:
        """Press and release the physical wheel button (NOT wheel scroll).

        Win32 MOUSEEVENTF_MIDDLEDOWN=0x0020, MIDDLEUP=0x0040.
        Uses the same partial-SendInput UP-only recovery as other clicks.
        F12, physical middle-button takeover and consent are checked by
        the mapped gate before this method is ever called.
        """
        return self._single_click(0x0020, 0x0040)

    def navigation_target_allowed(self) -> bool:
        """Read-only immediate foreground + under-pointer app validation.

        Fail closed on native-call failures or unknown browser/Explorer
        windows. Never inspect URLs, browser state, tabs or private content.
        A verified process name alone is not enough: HWND class and cursor
        hit-test must independently match the actual foreground HWND.
        """
        if sys.platform != "win32":
            return False
        try:
            api = self._api
            api.GetForegroundWindow.argtypes = []
            api.GetForegroundWindow.restype = wintypes.HWND
            api.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
            api.GetCursorPos.restype = wintypes.BOOL
            api.WindowFromPoint.argtypes = [wintypes.POINT]
            api.WindowFromPoint.restype = wintypes.HWND
            api.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
            api.GetAncestor.restype = wintypes.HWND
            api.GetClassNameW.argtypes = [
                wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
            api.GetClassNameW.restype = ctypes.c_int
            api.GetWindowThreadProcessId.argtypes = [
                wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
            api.GetWindowThreadProcessId.restype = wintypes.DWORD

            foreground = api.GetForegroundWindow()
            if not foreground:
                return False
            # Refuse child/popup foreground windows, desktop, taskbar.
            if api.GetAncestor(foreground, 2) != foreground:  # GA_ROOT
                return False
            cursor_pt = wintypes.POINT()
            if not api.GetCursorPos(ctypes.byref(cursor_pt)):
                return False
            hover = api.WindowFromPoint(cursor_pt)
            if not hover or api.GetAncestor(hover, 2) != foreground:
                return False
            window_class = ctypes.create_unicode_buffer(128)
            if not api.GetClassNameW(
                    foreground, window_class, len(window_class)):
                return False
            pid = wintypes.DWORD()
            if not api.GetWindowThreadProcessId(
                    foreground, ctypes.byref(pid)) or not pid.value:
                return False
            kernel = ctypes.windll.kernel32
            kernel.OpenProcess.argtypes = [
                wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            kernel.OpenProcess.restype = wintypes.HANDLE
            kernel.QueryFullProcessImageNameW.argtypes = [
                wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                ctypes.POINTER(wintypes.DWORD)]
            kernel.QueryFullProcessImageNameW.restype = wintypes.BOOL
            kernel.CloseHandle.argtypes = [wintypes.HANDLE]
            kernel.CloseHandle.restype = wintypes.BOOL
            handle = kernel.OpenProcess(0x1000, False, pid.value)
            if not handle:
                return False
            try:
                buf = ctypes.create_unicode_buffer(4096)
                chars = wintypes.DWORD(len(buf))
                if not kernel.QueryFullProcessImageNameW(
                        handle, 0, buf, ctypes.byref(chars)):
                    return False
                process = ntpath.basename(buf.value).lower()
            finally:
                kernel.CloseHandle(handle)
            return trusted_navigation_context(
                process, window_class.value, int(foreground),
                int(api.GetAncestor(hover, 2)))
        except (OSError, TypeError, ValueError, AttributeError):
            return False

    def _xbutton_up_only(self, button: int) -> bool:
        """Best-effort release only; NEVER retry an XBUTTON DOWN."""
        try:
            event = _Input(
                0, _MouseInput(0, 0, button, 0x0100, 0, 0))
            return self._api.SendInput(
                1, ctypes.byref(event), ctypes.sizeof(_Input)) == 1
        except (OSError, TypeError, ValueError, AttributeError):
            return False

    def _navigate_xbutton(self, direction: str) -> bool:
        button = navigation_xbutton(direction)
        if button is None or self._held or self._held_right:
            return False
        # Second check immediately before DOWN+UP; even after the mapped
        # gate validates the action lease, F12 and foreground context.
        if not self.navigation_target_allowed():
            return False
        # Recheck emergency stop and physical mouse buttons immediately
        # before native SendInput; the gate has already checked them too.
        if self.f12_pressed() or self.buttons_pressed():
            return False
        events = (_Input * 2)(
            _Input(0, _MouseInput(0, 0, button, 0x0080, 0, 0)),
            _Input(0, _MouseInput(0, 0, button, 0x0100, 0, 0)))
        try:
            if self._api.SendInput(
                    2, events, ctypes.sizeof(_Input)) == 2:
                return True
            self._xbutton_up_only(button)
            return False
        except (OSError, TypeError, ValueError, AttributeError):
            self._xbutton_up_only(button)
            return False

    def navigate_backward(self) -> bool:
        return self._navigate_xbutton("backward")

    def navigate_forward(self) -> bool:
        return self._navigate_xbutton("forward")

    def scroll_wheel(self, direction: str) -> bool:
        """One bounded Windows wheel tick, vertical or horizontal.

        Scrolls under the current Windows cursor without moving it; the
        trusted G14.3 gate provides direction only, never arbitrary data.
        """
        if type(direction) is not str or direction not in (
                "up", "down", "left", "right"):
            return False
        if self._held or getattr(self, "_held_right", False):
            return False
        # Positive WHEEL = up; positive HWHEEL = right on Windows.
        flag = 0x0800 if direction in ("up", "down") else 0x1000
        # Two standard wheel notches per accepted fist-scroll event:
        # noticeable on typical documents, but bounded by gate rate/cap.
        delta = (getattr(self, "_scroll_units", 240) if direction in ("up", "right")
                 else -getattr(self, "_scroll_units", 240))
        # Windows MOUSEINPUT.mouseData is DWORD; signed wheel delta must
        # be represented in 32-bit two's complement.
        data = ctypes.c_uint32(delta).value
        entry = _Input(0, _MouseInput(0, 0, data, flag, 0, 0))
        try:
            return self._api.SendInput(
                1, ctypes.byref(entry), ctypes.sizeof(_Input)) == 1
        except (OSError, TypeError, ValueError, AttributeError):
            return False

