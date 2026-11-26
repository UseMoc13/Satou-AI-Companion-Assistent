"""G14: restricted Win32 mouse output for separately approved gesture control.

No camera acquisition or desktop action on import. The G14 local runtime
owns this cursor only AFTER an exact, per-session typed consent. Uses
SendInput for LEFTDOWN/LEFTUP/RIGHTDOWN/RIGHTUP and bounded WHEEL/HWHEEL
scrolls only, never keyboard.
Fail-safe attempts an UP on any failed partial button injection.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes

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
    def __init__(self):
        super().__init__()
        self._held = False
        self._held_right = False
        self._api.SendInput.argtypes = [
            wintypes.UINT, ctypes.POINTER(_Input), ctypes.c_int]
        self._api.SendInput.restype = wintypes.UINT

    def primary_screen_center(self, bounds):
        """Middle of Windows PRIMARY monitor, not between monitors.

        The primary monitor is always anchored at screen coordinates
        (0,0) on Windows; virtual screen can extend to negative positions.
        Only queried during an explicitly approved local gesture session.
        """
        from satou.control.gesture_pointer_mapping_g6_2 import ScreenRect

        if not isinstance(bounds, ScreenRect):
            raise ValueError("invalid_screen_bounds")
        metric = self._api.GetSystemMetrics
        width, height = metric(0), metric(1)  # SM_CXSCREEN / SM_CYSCREEN
        if (type(width) is not int or type(height) is not int or
                width < 160 or height < 120):
            raise ValueError("primary_screen_unavailable")
        center = (width // 2, height // 2)
        if not (bounds.left <= center[0] < bounds.left + bounds.width
                and bounds.top <= center[1] < bounds.top + bounds.height):
            raise ValueError("primary_center_outside_desktop")
        return center

    def buttons_pressed(self) -> bool:
        # A synthetic button-down may appear physically pressed according
        # to GetAsyncKeyState. Ignore ONLY the synthetic button we hold.
        # F12, pointer-position takeover and other mouse buttons remain
        # active; physical presses of the same held key cannot be
        # distinguished from our own injected press.
        keys = ((0x01,) if not self._held else ())
        keys += ((0x02,) if not getattr(self, "_held_right", False) else ())
        keys += (0x04,)
        return any(bool(self._api.GetAsyncKeyState(k) & 0x8000)
                   for k in keys)

    def _send(self, *flags: int) -> bool:
        events = (_Input * len(flags))(*(
            _Input(0, _MouseInput(0, 0, 0, f, 0, 0))
            for f in flags
        ))
        return self._api.SendInput(
            len(events), events, ctypes.sizeof(_Input)) == len(events)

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

    def scroll_wheel(self, direction: str) -> bool:
        """One bounded 240-unit Windows wheel step, vertical or horizontal.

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
        delta = 240 if direction in ("up", "right") else -240
        # Windows MOUSEINPUT.mouseData is DWORD; signed wheel delta must
        # be represented in 32-bit two's complement.
        data = ctypes.c_uint32(delta).value
        entry = _Input(0, _MouseInput(0, 0, data, flag, 0, 0))
        try:
            return self._api.SendInput(
                1, ctypes.byref(entry), ctypes.sizeof(_Input)) == 1
        except (OSError, TypeError, ValueError, AttributeError):
            return False

