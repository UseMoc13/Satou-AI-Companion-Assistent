"""C16 G23.4: deliberately isolated Win32 movement A/B experiment.

This is NOT Capri's production gesture runtime. No camera, microphone,
UI automation, clicks, focus setting, keyboard injection, network or cloud.
An interactive owner confirmation is mandatory. Use only after STOPPING
the live gesture session; does not modify any preferences or mapping.

SetCursorPos vs SendInput absolute MOUSEEVENTF_MOVE are compared while
the operator manually focuses a benign foreground application. The
script reports fixed result categories only: never positions or app names.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import sys
import time

from satou.control.gesture_handoff_diagnostics_g233z import classify_clip_rect

STEP_PX = 48
CONSENT = "UJI MOVE G23.4"
PAUSE_SECONDS = 6
_MOUSEEVENTF_MOVE = 0x0001
_MOUSEEVENTF_ABSOLUTE = 0x8000
_MOUSEEVENTF_VIRTUALDESK = 0x4000
_VK_F12 = 0x7B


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


def validated_rect(rect) -> bool:
    return (type(rect) is tuple and len(rect) == 4 and
            all(type(v) is int and -(2**31) < v < 2**31 for v in rect) and
            rect[0] < rect[2] and rect[1] < rect[3])


def plan_horizontal_step(position, desktop, pixels: int = STEP_PX):
    """Return a safe same-desktop target, or None. No OS access."""
    if (type(position) is not tuple or len(position) != 2 or
            any(type(v) is not int for v in position) or
            not validated_rect(desktop) or
            type(pixels) is not int or not 1 <= pixels <= STEP_PX):
        return None
    left, top, right, bottom = desktop
    x, y = position
    if not (left <= x < right and top <= y < bottom):
        return None
    if x + pixels < right:
        return (x + pixels, y)
    if x - pixels >= left:
        return (x - pixels, y)
    return None


def absolute_coordinates(point, desktop):
    """Normalize virtual-desktop pixels to SendInput 0..65535."""
    if (type(point) is not tuple or len(point) != 2 or
            any(type(v) is not int for v in point) or
            not validated_rect(desktop)):
        return None
    left, top, right, bottom = desktop
    width, height = right - left, bottom - top
    x, y = point
    if width < 2 or height < 2 or not (left <= x < right and top <= y < bottom):
        return None
    return (round((x - left) * 65535 / (width - 1)),
            round((y - top) * 65535 / (height - 1)))


def consent_valid(value) -> bool:
    return type(value) is str and value == CONSENT


def _native_api():
    if sys.platform != "win32":
        raise OSError("windows_required")
    # No external libs, and not invoked on import or during offline tests.
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    user32.GetCursorPos.restype = wintypes.BOOL
    user32.GetClipCursor.argtypes = [ctypes.POINTER(wintypes.RECT)]
    user32.GetClipCursor.restype = wintypes.BOOL
    user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    user32.GetSystemMetrics.restype = ctypes.c_int
    user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    user32.GetAsyncKeyState.restype = ctypes.c_short
    user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
    user32.SetCursorPos.restype = wintypes.BOOL
    user32.SendInput.argtypes = [
        wintypes.UINT, ctypes.POINTER(_Input), ctypes.c_int]
    user32.SendInput.restype = wintypes.UINT
    if ctypes.sizeof(_Input) != (40 if ctypes.sizeof(ctypes.c_void_p) == 8
                                 else 28):
        raise OSError("win32_input_layout_unavailable")
    return user32


def _point(api):
    point = wintypes.POINT()
    if api.GetCursorPos(ctypes.byref(point)) != 1:
        return None
    return (int(point.x), int(point.y))


def _desktop(api):
    left = int(api.GetSystemMetrics(76))
    top = int(api.GetSystemMetrics(77))
    width = int(api.GetSystemMetrics(78))
    height = int(api.GetSystemMetrics(79))
    rect = (left, top, left + width, top + height)
    return rect if validated_rect(rect) and width >= 2 and height >= 2 else None


def _clip(api, desktop):
    clip = wintypes.RECT()
    if api.GetClipCursor(ctypes.byref(clip)) != 1:
        return "unknown"
    return classify_clip_rect(
        (int(clip.left), int(clip.top), int(clip.right), int(clip.bottom)),
        desktop)


def _emergency(api):
    return bool(api.GetAsyncKeyState(_VK_F12) & 0x8000)


def _buttons(api):
    return any(bool(api.GetAsyncKeyState(vk) & 0x8000)
               for vk in (0x01, 0x02, 0x04, 0x05, 0x06))


def _sleep_cancelable(api, seconds: float) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if _emergency(api):
            return False
        time.sleep(min(0.08, max(0.0, deadline - time.monotonic())))
    return not _emergency(api)


def _send_absolute(api, target, desktop) -> bool:
    coords = absolute_coordinates(target, desktop)
    if coords is None:
        return False
    flags = _MOUSEEVENTF_MOVE | _MOUSEEVENTF_ABSOLUTE | _MOUSEEVENTF_VIRTUALDESK
    packet = (_Input * 1)(
        _Input(0, _MouseInput(coords[0], coords[1], 0, flags, 0, 0)))
    return api.SendInput(1, packet, ctypes.sizeof(_Input)) == 1


def _run_stage(api, name: str):
    if _emergency(api):
        return "emergency_f12"
    if _buttons(api):
        return "button_held"
    desktop = _desktop(api)
    origin = _point(api)
    if desktop is None or origin is None:
        return "position_unavailable"
    clip = _clip(api, desktop)
    if clip != "full":
        return ("clip_restricted" if clip == "restricted"
                else "clip_unknown")
    target = plan_horizontal_step(origin, desktop)
    if target is None:
        return "target_unavailable"
    if _emergency(api) or _buttons(api) or _point(api) != origin:
        return "takeover_or_stop"
    if name == "SetCursorPos":
        issued = api.SetCursorPos(*target) == 1
    elif name == "SendInput":
        issued = _send_absolute(api, target, desktop)
    else:
        return "invalid_backend"
    if not issued:
        return "send_failed"
    observed = _point(api)
    if observed is None:
        return "readback_unavailable"
    if max(abs(observed[0] - target[0]),
           abs(observed[1] - target[1])) > 6:
        return "readback_mismatch"
    if not _sleep_cancelable(api, 0.12):
        return "emergency_f12"
    stable = _point(api)
    if stable is None:
        return "readback_unavailable"
    if max(abs(stable[0] - target[0]),
           abs(stable[1] - target[1])) > 6:
        return "repositioned_after_move"
    return "readback_ok"


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args != ["--probe"]:
        print("[G23.4] Usage: python -m satou.control.gesture_win32_move_ab_g234 --probe")
        print("[G23.4] No Win32 calls, camera, microphone or cursor input.")
        return 2
    if sys.platform != "win32" or not sys.stdin.isatty():
        print("[G23.4] BLOCKED: interactive Windows terminal required.")
        return 2
    print("[G23.4] STOP any active Capri Gesture session FIRST.")
    print("[G23.4] This separate A/B probe moves the OS pointer twice by")
    print("        at most 48 px each, with NO click, drag, wheel or focus change.")
    print("        After consent, focus Discord/Steam or a benign app via Alt+Tab.")
    print("        Keep physical mouse still; press F12 to abort.")
    print("        No app identity, cursor coordinates or contents are logged.")
    try:
        phrase = input("Type UJI MOVE G23.4 to authorize THIS probe: ")
    except (EOFError, KeyboardInterrupt):
        print("[G23.4] CANCELLED")
        return 1
    if not consent_valid(phrase):
        print("[G23.4] CANCELLED: invalid consent.")
        return 1
    try:
        api = _native_api()
        if _emergency(api) or _buttons(api):
            print("[G23.4] BLOCKED: release F12 and physical buttons.")
            return 1
        print("[G23.4] Switch to the TARGET app via Alt+Tab within 6 seconds.")
        if not _sleep_cancelable(api, PAUSE_SECONDS):
            print("[G23.4] STOPPED: F12.")
            return 1
        for index, name in enumerate(("SetCursorPos", "SendInput")):
            if index and not _sleep_cancelable(api, 2.0):
                print("[G23.4] STOPPED: F12.")
                return 1
            result = _run_stage(api, name)
            print(f"[G23.4] backend={name} result={result}", flush=True)
            if result in ("emergency_f12", "button_held",
                          "position_unavailable", "takeover_or_stop",
                          "readback_unavailable", "clip_restricted",
                          "clip_unknown", "target_unavailable"):
                print("[G23.4] STOPPED: safety/desktop condition.")
                return 1
        print("[G23.4] Completed. Report the two fixed backend/result lines")
        print("        and whether the target visually responded to movement.")
        print("        Readback success does NOT prove target input acceptance.")
        return 0
    except (OSError, ValueError, AttributeError, TypeError):
        print("[G23.4] BLOCKED: native Win32 API unavailable.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
