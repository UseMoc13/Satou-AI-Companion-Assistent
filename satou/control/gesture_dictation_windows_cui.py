"""CUI native focus probe and literal Unicode input, not registered at runtime.

Call only from an explicitly consented dictation owner loop on Windows.
Read only focused UIA metadata, never field text or clipboard. Conservative
Edit + writable ValuePattern is required; unsupported applications fail closed.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import sys

from satou.voice.gesture_dictation_cui import FocusTarget, literal_units


def _windows_api():
    if sys.platform != "win32":
        raise OSError("windows_required")
    from satou.control.gesture_win32_integrity_audit_g234c import bind_security_api
    api = ctypes.WinDLL("user32", use_last_error=True)
    kernel, adv = bind_security_api(api)
    return api, kernel, adv


def _safe_context(api, kernel, adv):
    from satou.control.gesture_win32_foreground_desktop_g234b import read_input_desktop
    from satou.control.gesture_win32_integrity_audit_g234c import (
        _process_security, _target_security, integrity_relation,
    )
    hwnd = api.GetForegroundWindow()
    pid = wintypes.DWORD()
    if not hwnd or not api.GetWindowThreadProcessId(hwnd, ctypes.byref(pid)) or not pid.value:
        return None
    desktop, station = read_input_desktop(api, kernel)
    ours, our_elev = _process_security(kernel, adv, kernel.GetCurrentProcess())
    theirs, target_elev = _target_security(api, kernel, adv, hwnd)
    if (desktop != "same" or station != "present" or our_elev != "no"
            or target_elev != "no" or integrity_relation(ours, theirs) not in ("same", "lower")):
        return None
    return int(hwnd), int(pid.value)


def focused_edit_target() -> FocusTarget | None:
    """Never search by title/name or read value. Unknown UIA means no insert."""
    try:
        api, kernel, adv = _windows_api()
        context = _safe_context(api, kernel, adv)
        if context is None:
            return None
        from pywinauto.uia_defines import IUIA
        uia = IUIA()
        element = uia.iuia.GetFocusedElement()
        if element is None:
            return None
        # UIA Edit=50004, ValuePattern=10002. Do not read CurrentValue.
        if (int(element.CurrentControlType) != 50004
                or int(element.CurrentProcessId) != context[1]
                or not element.CurrentHasKeyboardFocus
                or not element.CurrentIsKeyboardFocusable
                or not element.CurrentIsEnabled or element.CurrentIsPassword):
            return None
        value = element.GetCurrentPattern(10002).QueryInterface(
            uia.ui_automation_client.IUIAutomationValuePattern)
        if value.CurrentIsReadOnly:
            return None
        identity = tuple(int(i) for i in element.GetRuntimeId())
        if _safe_context(api, kernel, adv) != context:
            return None
        target = FocusTarget(*context, identity, True, False, False, True)
        return target if target.valid() else None
    except Exception:
        return None


def submit_literal(target: FocusTarget, text: str) -> str:
    """Single Unicode SendInput batch, never a paste/shortcut/Enter.

    A partial OS send is uncertain: no retry. A final focus check narrows,
    but cannot eliminate, the Win32 foreground race.
    """
    units = literal_units(text)
    if type(target) is not FocusTarget or not target.valid() or units is None:
        return "blocked"
    try:
        from satou.control.gesture_keyboard_sendinput_g242 import (
            _WinInput, _InputUnion, _KeybdInput, INPUT_KEYBOARD, KEYEVENTF_KEYUP,
        )
        from satou.control.gesture_windows_input_g14 import _Input
        api, _, _ = _windows_api()
        api.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(_Input), ctypes.c_int]
        api.SendInput.restype = wintypes.UINT
        if ctypes.sizeof(_WinInput) != ctypes.sizeof(_Input):
            return "blocked"
        # Reject active mouse buttons, Ctrl/Shift/Alt/Win, ESC/F12.
        protected = (1, 2, 4, 5, 6, 0x10, 0x11, 0x12, 0x1B, 0x5B, 0x5C, 0x7B)
        events = []
        for unit in units:
            for flags in (0x0004, 0x0004 | KEYEVENTF_KEYUP):
                events.append(_WinInput(INPUT_KEYBOARD, _InputUnion(
                    ki=_KeybdInput(0, unit, flags, 0, 0))))
        packet = (_WinInput * len(events))(*events)
        if (focused_edit_target() != target or
                any(api.GetAsyncKeyState(k) & 0x8000 for k in protected)):
            return "blocked"
        count = api.SendInput(len(packet), ctypes.cast(packet, ctypes.POINTER(_Input)),
                              ctypes.sizeof(_Input))
        return "submitted" if count == len(packet) else "unverified"
    except Exception:
        return "unverified"
