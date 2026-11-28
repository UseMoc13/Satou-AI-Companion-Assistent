"""C16 G24.2: bounded one-shot Win32 keyboard SendInput backend.

Only the exact preset table in gesture_keyboard_slots_g242 may generate
keyboard input. Requires the already G20-consented gesture cursor owner;
never runs on import or in offline tests. No arbitrary text, mouse events,
untrusted VK values, Windows/Alt/F9/F12 shortcuts, cloud, or process data.

OS SendInput success is 'submitted', not proof foreground app received it.
This cannot bypass UIPI, Raw Input, anti-cheat or higher-privileged apps.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes

from satou.control.gesture_keyboard_slots_g242 import (
    PROTECTED_VKS, shortcut_keys,
)
from satou.control.gesture_windows_input_g14 import _Input, _MouseInput

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002


class _KeybdInput(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _InputUnion(ctypes.Union):
    _fields_ = [("mi", _MouseInput), ("ki", _KeybdInput)]


class _WinInput(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("data", _InputUnion)]


def make_packet(preset) -> tuple[_WinInput, ...] | None:
    """Construct all DOWN then reverse-UP in one atomic SendInput call."""
    keys = shortcut_keys(preset)
    if keys is None or not 1 <= len(keys) <= 3:
        return None
    events = []
    for vk in keys:
        events.append(_WinInput(
            INPUT_KEYBOARD, _InputUnion(ki=_KeybdInput(vk, 0, 0, 0, 0))))
    for vk in reversed(keys):
        events.append(_WinInput(
            INPUT_KEYBOARD,
            _InputUnion(ki=_KeybdInput(vk, 0, KEYEVENTF_KEYUP, 0, 0))))
    return tuple(events)


def _send_packet(api, packet) -> bool:
    if (not packet or len(packet) > 6 or
            ctypes.sizeof(_WinInput) != ctypes.sizeof(_Input)):
        return False
    entry = (_WinInput * len(packet))(*packet)
    # GestureWindowsCursor already binds SendInput to _Input pointer;
    # both structures are the exact Windows INPUT layout and size.
    typed = ctypes.cast(entry, ctypes.POINTER(_Input))
    return api.SendInput(len(entry), typed, ctypes.sizeof(_Input)) == len(entry)


def _release_only(api, keys) -> None:
    """Best effort UP-only after ANY partial send, never retry DOWN."""
    if keys is None:
        return
    for vk in reversed(keys):
        try:
            packet = (_WinInput(INPUT_KEYBOARD, _InputUnion(
                ki=_KeybdInput(vk, 0, KEYEVENTF_KEYUP, 0, 0))),)
            _send_packet(api, packet)
        except (OSError, AttributeError, TypeError, ValueError,
                ctypes.ArgumentError):
            continue


def send_keyboard_shortcut(cursor, preset) -> bool:
    """One bounded keyboard chord, gated again immediately before input.

    Called exclusively from MappedGestureGate following its exclusive
    lease, active session, Open Palm, dwell, cooldown and rate guards.
    No raw strings become virtual keys. Blocks other physical modifiers
    to avoid mixing a gesture with the user's ongoing typing.
    """
    keys = shortcut_keys(preset)
    packet = make_packet(preset)
    if keys is None or packet is None:
        return False
    api = getattr(cursor, "_api", None)
    if api is None or getattr(cursor, "_held", False) or getattr(
            cursor, "_held_right", False):
        return False
    try:
        if cursor.f12_pressed() or cursor.buttons_pressed():
            return False
        # No injection if physical Ctrl/Shift/Alt/Win/F12 is held, nor
        # if the user is already pressing any key in the selected chord.
        if any(bool(api.GetAsyncKeyState(vk) & 0x8000)
               for vk in frozenset(PROTECTED_VKS) | frozenset(keys)):
            return False
        reader = getattr(cursor, "foreground_identity", None)
        foreground = reader() if callable(reader) else None
        if type(foreground) is not int or foreground <= 0:
            return False
        if cursor.f12_pressed() or cursor.buttons_pressed():
            return False
        if reader() != foreground:
            return False
        if _send_packet(api, packet):
            return True
        _release_only(api, keys)
        return False
    except (OSError, AttributeError, TypeError, ValueError,
            ctypes.ArgumentError):
        _release_only(api, keys)
        return False
