"""C16 G23.4b: FINAL opt-in foreground / input-desktop Win32 A/B audit.

Not production Capri. Runs independently AFTER stopping gesture. No
camera, files, app titles, PIDs, raw HWND/desktop names, cloud, click,
keyboard injection, process manipulation, elevation or ClipCursor write.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import sys

from satou.control.gesture_win32_move_ab_g234 import (
    _buttons, _emergency, _native_api, _sleep_cancelable,
)
from satou.control.gesture_win32_move_evidence_g234a import (
    BENCHMARK_BACKENDS, _STOP_RESULTS, run_stage,
)

CONSENT = "UJI FINAL G23.4B"
DESKTOP_READOBJECTS = 0x0001
UOI_NAME = 2
FOCUS_SETTLE_SAMPLES = 3
FOCUS_SETTLE_SECONDS = 0.35
FOCUS_COUNTDOWN_SECONDS = 6


def focus_class(anchor, current) -> str:
    """Compare private HWND integers; only fixed category is returned."""
    if (type(anchor) is not int or anchor <= 0 or
            type(current) is not int or current <= 0):
        return "unavailable"
    return "stable" if anchor == current else "changed"


def desktop_name_match(first, second) -> str:
    """Compare read-only desktop object names; never return their values."""
    if (type(first) is not str or type(second) is not str or
            not first or not second or len(first) > 256 or len(second) > 256):
        return "unknown"
    return "same" if first == second else "different"


def context_line(focus, input_desktop, station) -> str | None:
    """Strict allowlist; no untrusted Win32 identifiers in console."""
    if (focus not in ("stable", "changed", "unavailable") or
            input_desktop not in ("same", "different", "unknown") or
            station not in ("present", "unknown")):
        return None
    return (f"[G23.4b] focus={focus} input_desktop={input_desktop} "
            f"window_station={station}")


def bind_context_api(api):
    """Read-only native functions. No desktop switch or window focus."""
    api.GetForegroundWindow.argtypes = []
    api.GetForegroundWindow.restype = wintypes.HWND
    api.GetProcessWindowStation.argtypes = []
    api.GetProcessWindowStation.restype = wintypes.HANDLE
    api.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    api.OpenInputDesktop.restype = wintypes.HANDLE
    api.GetThreadDesktop.argtypes = [wintypes.DWORD]
    api.GetThreadDesktop.restype = wintypes.HANDLE
    api.GetUserObjectInformationW.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
        wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
    ]
    api.GetUserObjectInformationW.restype = wintypes.BOOL
    api.CloseDesktop.argtypes = [wintypes.HANDLE]
    api.CloseDesktop.restype = wintypes.BOOL
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentThreadId.argtypes = []
    kernel32.GetCurrentThreadId.restype = wintypes.DWORD
    return kernel32


def _foreground(api):
    try:
        handle = api.GetForegroundWindow()
        return int(handle) if handle else None
    except (OSError, ValueError, TypeError, AttributeError,
            ctypes.ArgumentError):
        return None


def _object_name(api, handle):
    if not handle:
        return None
    # Internal only. Never print buffers or desktop/user identifiers.
    buffer = ctypes.create_unicode_buffer(260)
    needed = wintypes.DWORD()
    try:
        ok = api.GetUserObjectInformationW(
            handle, UOI_NAME, ctypes.cast(buffer, ctypes.c_void_p),
            ctypes.sizeof(buffer), ctypes.byref(needed))
        name = buffer.value if ok else None
        return name if name and len(name) <= 256 else None
    except (OSError, ValueError, TypeError, AttributeError,
            ctypes.ArgumentError):
        return None


def read_input_desktop(api, kernel32):
    """Return (desktop_same/different/unknown, station_present/unknown).

    DESKTOP_READOBJECTS requests only a read right and does NOT check
    WINSTA_WRITEATTRIBUTES, UI integrity, UIPI, or whether an app later
    repositions the cursor. A failed query is not proof of denied input.
    """
    station = "unknown"
    input_handle = None
    try:
        station = ("present" if api.GetProcessWindowStation() else "unknown")
        thread = api.GetThreadDesktop(kernel32.GetCurrentThreadId())
        if not thread:
            return ("unknown", station)
        # This handle must be closed on every path; never CloseDesktop
        # for a handle returned from GetThreadDesktop.
        input_handle = api.OpenInputDesktop(0, False, DESKTOP_READOBJECTS)
        if not input_handle:
            return ("unknown", station)
        thread_name = _object_name(api, thread)
        input_name = _object_name(api, input_handle)
        return (desktop_name_match(thread_name, input_name), station)
    except (OSError, ValueError, TypeError, AttributeError,
            ctypes.ArgumentError):
        return ("unknown", station)
    finally:
        if input_handle:
            try:
                api.CloseDesktop(input_handle)
            except (OSError, ValueError, TypeError, AttributeError,
            ctypes.ArgumentError):
                pass


def settle_foreground(api, *, sleep=_sleep_cancelable, samples=FOCUS_SETTLE_SAMPLES):
    """Return a private anchor and fixed status after stable observations."""
    if type(samples) is not int or not 1 <= samples <= 5:
        return (None, "unavailable")
    anchor = _foreground(api)
    if anchor is None:
        return (None, "unavailable")
    for _ in range(samples):
        if not sleep(api, FOCUS_SETTLE_SECONDS):
            return (None, "unavailable")
        current = focus_class(anchor, _foreground(api))
        if current != "stable":
            return (None, current)
    return (anchor, "stable")


def fixed_backend_line(backend: str, evidence) -> str | None:
    source = evidence.safe_line(backend)
    if source is None or not source.startswith("[G23.4a] "):
        return None
    return "[G23.4b] " + source[len("[G23.4a] "):]


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args != ["--probe"]:
        print("[G23.4b] Usage: python -m "
              "satou.control.gesture_win32_foreground_desktop_g234b --probe")
        print("[G23.4b] No camera, mouse movement or Win32 calls.")
        return 2
    if sys.platform != "win32" or not sys.stdin.isatty():
        print("[G23.4b] BLOCKED: interactive Windows terminal required.")
        return 2
    print("[G23.4b] FINAL isolated input audit. STOP Capri Gesture FIRST.")
    print("[G23.4b] TWO bounded moves max 48px, no clicks/keys/clip changes.")
    print("[G23.4b] After consent: Alt+Tab within 6s to a normal window.")
    print("         Leave the target in foreground until BOTH stages finish.")
    print("         Avoid admin windows, secure prompts, or protected games.")
    print("         F12 stops. No private window/desktop names or pixels logged.")
    try:
        phrase = input("Type UJI FINAL G23.4B to authorize: ")
    except (KeyboardInterrupt, EOFError):
        print("[G23.4b] CANCELLED")
        return 1
    if type(phrase) is not str or phrase != CONSENT:
        print("[G23.4b] CANCELLED: invalid consent.")
        return 1
    try:
        api = _native_api()
        kernel32 = bind_context_api(api)
        if _emergency(api) or _buttons(api):
            print("[G23.4b] STOP: release F12 and physical mouse buttons.")
            return 1
        print("[G23.4b] Switch to the target now; settling foreground.")
        if not _sleep_cancelable(api, FOCUS_COUNTDOWN_SECONDS):
            print("[G23.4b] STOP: F12.")
            return 1
        anchor, focus = settle_foreground(api)
        desktop, station = read_input_desktop(api, kernel32)
        preflight = context_line(focus, desktop, station)
        if preflight is None:
            print("[G23.4b] STOP: unexpected audit category.")
            return 1
        print(preflight, flush=True)
        if focus != "stable" or desktop != "same" or station != "present":
            print("[G23.4b] STOP: unstable focus or input desktop unknown.")
            return 1

        def foreground_guard():
            return focus_class(anchor, _foreground(api))

        for index, backend in enumerate(BENCHMARK_BACKENDS):
            if index and not _sleep_cancelable(api, 2.0):
                print("[G23.4b] STOP: F12.")
                return 1
            if foreground_guard() != "stable":
                print("[G23.4b] STOP: foreground changed before stage.")
                return 1
            # Re-check desktop on BOTH stages; never grant authority based
            # solely on earlier access or a changing input desktop.
            desktop, station = read_input_desktop(api, kernel32)
            if desktop != "same" or station != "present":
                line = context_line("stable", desktop, station)
                if line is not None:
                    print(line, flush=True)
                print("[G23.4b] STOP: input desktop changed/unavailable.")
                return 1
            evidence = run_stage(
                api, backend, foreground_guard=foreground_guard)
            line = fixed_backend_line(backend, evidence)
            if line is None:
                print("[G23.4b] STOP: invalid evidence.")
                return 1
            print(line, flush=True)
            if evidence.status in _STOP_RESULTS:
                print("[G23.4b] STOP: stage or safety guard failed.")
                return 1
        print("[G23.4b] Completed. Capture the context and two backend lines.")
        print("         Cursor readback does NOT prove app hover/interaction.")
        return 0
    except (OSError, TypeError, ValueError, AttributeError, OverflowError,
            ctypes.ArgumentError):
        print("[G23.4b] STOP: Win32 read-only context unavailable.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
