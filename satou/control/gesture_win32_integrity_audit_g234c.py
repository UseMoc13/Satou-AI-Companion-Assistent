"""G23.4c: FINAL read-only integrity / window-station diagnostic.

No gestures, camera, OS mouse/keyboard injection, network, UAC, elevation,
permissions changes, or process command lines. Exact interactive owner
consent. Only coarse fixed categories leave the diagnostic process.
Requires a stable foreground and the existing G23.4b input desktop check.

This diagnostic can identify a plausible privilege mismatch. It cannot
establish that UIPI caused a particular SetCursorPos/SendInput failure.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import sys

from satou.control.gesture_win32_move_ab_g234 import (
    _emergency, _sleep_cancelable,
)
from satou.control.gesture_win32_foreground_desktop_g234b import (
    _foreground, _object_name, bind_context_api, focus_class,
    read_input_desktop, settle_foreground,
)

CONSENT = "UJI HAK AKSES G23.4C"
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TOKEN_QUERY = 0x0008
TOKEN_ELEVATION = 20
TOKEN_INTEGRITY_LEVEL = 25
WINSTA_WRITEATTRIBUTES = 0x0010  # NOT 0x0020 (which is WINSTA_ACCESSCLIPBOARD).
FOCUS_COUNTDOWN_SECONDS = 6

_LEVELS = frozenset((
    "untrusted", "low", "medium", "medium_plus", "high", "system",
    "protected", "unknown",
))
_FLAGS = frozenset(("yes", "no", "unknown"))
_RIGHTS = frozenset(("available", "denied", "unknown"))
_RELATIONS = frozenset(("higher", "same", "lower", "unknown"))
_VERDICTS = frozenset((
    "potential_integrity_gap", "potential_station_access",
    "no_privilege_signal", "inconclusive",
))


class _SidAndAttributes(ctypes.Structure):
    _fields_ = [
        ("Sid", ctypes.c_void_p),
        ("Attributes", wintypes.DWORD),
    ]


class _TokenMandatoryLabel(ctypes.Structure):
    _fields_ = [("Label", _SidAndAttributes)]


def integrity_label(rid) -> str:
    """Map mandatory integrity RID to a *fixed category*, not a SID."""
    if type(rid) is not int or rid < 0:
        return "unknown"
    if rid < 0x1000:
        return "untrusted"
    if rid < 0x2000:
        return "low"
    if rid < 0x2100:
        return "medium"
    if rid < 0x3000:
        return "medium_plus"
    if rid < 0x4000:
        return "high"
    if rid < 0x5000:
        return "system"
    return "protected"


def integrity_relation(ours, theirs) -> str:
    """Exact RID comparison, avoiding false same for Medium/Medium+."""
    if (type(ours) is not int or type(theirs) is not int or
            not 0 <= ours <= 0xFFFFFFFF or
            not 0 <= theirs <= 0xFFFFFFFF):
        return "unknown"
    return ("higher" if theirs > ours else
            "lower" if theirs < ours else "same")


def interpret_signal(relation, winsta_access, desktop, focus) -> str:
    """Signal, not a proof of UIPI nor an authorization to elevate."""
    if focus != "stable" or desktop != "same":
        return "inconclusive"
    if winsta_access == "denied":
        return "potential_station_access"
    if relation == "higher":
        return "potential_integrity_gap"
    if relation in ("same", "lower") and winsta_access == "available":
        return "no_privilege_signal"
    return "inconclusive"


def bounded_line(ours, theirs, relation, our_elev, target_elev,
                 winsta, desktop, focus):
    """Return only seven fixed result categories; never raw handles/SIDs."""
    values = (ours, theirs, relation, our_elev, target_elev,
              winsta, desktop, focus)
    if any(type(value) is not str for value in values):
        return None
    if (ours not in _LEVELS or theirs not in _LEVELS or
            relation not in _RELATIONS or our_elev not in _FLAGS or
            target_elev not in _FLAGS or winsta not in _RIGHTS or
            desktop not in ("same", "different", "unknown") or
            focus not in ("stable", "changed", "unavailable")):
        return None
    verdict = interpret_signal(relation, winsta, desktop, focus)
    if verdict not in _VERDICTS:
        return None
    return (
        f"[G23.4c] self_il={ours} target_il={theirs} "
        f"relation={relation} self_elevated={our_elev} "
        f"target_elevated={target_elev} station_write={winsta} "
        f"desktop={desktop} focus={focus} verdict={verdict}"
    )


def bind_security_api(user32):
    """Bind least-privileged read-only process/token APIs."""
    kernel = bind_context_api(user32)
    user32.GetWindowThreadProcessId.argtypes = [
        wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.OpenWindowStationW.argtypes = [
        wintypes.LPCWSTR, wintypes.BOOL, wintypes.DWORD]
    user32.OpenWindowStationW.restype = wintypes.HANDLE
    user32.CloseWindowStation.argtypes = [wintypes.HANDLE]
    user32.CloseWindowStation.restype = wintypes.BOOL
    user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    user32.GetAsyncKeyState.restype = ctypes.c_short

    kernel.OpenProcess.argtypes = [
        wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.GetCurrentProcess.argtypes = []
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL

    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    adv.OpenProcessToken.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    adv.OpenProcessToken.restype = wintypes.BOOL
    adv.GetTokenInformation.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD)]
    adv.GetTokenInformation.restype = wintypes.BOOL
    adv.IsValidSid.argtypes = [ctypes.c_void_p]
    adv.IsValidSid.restype = wintypes.BOOL
    adv.GetSidSubAuthorityCount.argtypes = [ctypes.c_void_p]
    adv.GetSidSubAuthorityCount.restype = ctypes.POINTER(ctypes.c_ubyte)
    adv.GetSidSubAuthority.argtypes = [ctypes.c_void_p, wintypes.DWORD]
    adv.GetSidSubAuthority.restype = ctypes.POINTER(wintypes.DWORD)
    return kernel, adv


def _token_category(adv, token):
    """Return (RID | None, yes/no/unknown); never print SID/token."""
    rid = None
    elevation = "unknown"
    length = wintypes.DWORD(0)
    adv.GetTokenInformation(token, TOKEN_INTEGRITY_LEVEL, None, 0,
                            ctypes.byref(length))
    if ctypes.sizeof(_TokenMandatoryLabel) <= length.value <= 4096:
        buf = ctypes.create_string_buffer(length.value)
        size = wintypes.DWORD(0)
        if adv.GetTokenInformation(
                token, TOKEN_INTEGRITY_LEVEL, buf, len(buf),
                ctypes.byref(size)):
            sid = ctypes.cast(
                buf, ctypes.POINTER(_TokenMandatoryLabel)).contents.Label.Sid
            if sid and adv.IsValidSid(sid):
                n = adv.GetSidSubAuthorityCount(sid)
                if n and 1 <= int(n[0]) <= 15:
                    last = adv.GetSidSubAuthority(sid, int(n[0]) - 1)
                    if last:
                        rid = int(last[0])
    is_elevated = wintypes.DWORD(0)
    size = wintypes.DWORD(0)
    if adv.GetTokenInformation(
            token, TOKEN_ELEVATION, ctypes.byref(is_elevated),
            ctypes.sizeof(is_elevated), ctypes.byref(size)):
        elevation = "yes" if is_elevated.value else "no"
    return rid, elevation


def _process_security(kernel, adv, process_handle):
    """Always close only a token opened by this function."""
    token = wintypes.HANDLE()
    if not process_handle:
        return None, "unknown"
    if not adv.OpenProcessToken(process_handle, TOKEN_QUERY,
                                ctypes.byref(token)):
        return None, "unknown"
    try:
        return _token_category(adv, token)
    except (OSError, AttributeError, TypeError, ValueError,
            ctypes.ArgumentError):
        return None, "unknown"
    finally:
        if token:
            kernel.CloseHandle(token)


def _target_security(user32, kernel, adv, foreground):
    """Access only the window's owner token, not its contents or title."""
    pid = wintypes.DWORD(0)
    if not foreground or not user32.GetWindowThreadProcessId(
            foreground, ctypes.byref(pid)) or not pid.value:
        return None, "unknown"
    process = kernel.OpenProcess(
        PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not process:
        return None, "unknown"
    try:
        return _process_security(kernel, adv, process)
    finally:
        kernel.CloseHandle(process)


def _station_write_access(user32) -> str:
    """Read-only permission query: attempt to OPEN an additional handle.

    This checks whether a new handle can be opened requesting
    WINSTA_WRITEATTRIBUTES. No attributes are changed. It does not
    prove rights on the *existing* process station handle.
    """
    handle = None
    try:
        current = user32.GetProcessWindowStation()  # borrowed, never close.
        name = _object_name(user32, current)
        if not name:
            return "unknown"
        if hasattr(ctypes, "set_last_error"):
            ctypes.set_last_error(0)
        handle = user32.OpenWindowStationW(
            name, False, WINSTA_WRITEATTRIBUTES)
        if handle:
            return "available"
        code = ctypes.get_last_error() if hasattr(
            ctypes, "get_last_error") else None
        return "denied" if code == 5 else "unknown"
    except (OSError, AttributeError, TypeError, ValueError,
            ctypes.ArgumentError):
        return "unknown"
    finally:
        if handle:
            try:
                user32.CloseWindowStation(handle)
            except (OSError, AttributeError, TypeError, ValueError,
                    ctypes.ArgumentError):
                pass


def read_snapshot(user32, kernel, adv, anchor, *, desktop_reader=read_input_desktop):
    """Audit without mouse injection; caller validates focus again."""
    current_rid, ours_elev = _process_security(
        kernel, adv, kernel.GetCurrentProcess())
    target_rid, target_elev = _target_security(
        user32, kernel, adv, anchor)
    desktop, _station_present = desktop_reader(user32, kernel)
    station_access = _station_write_access(user32)
    return bounded_line(
        integrity_label(current_rid), integrity_label(target_rid),
        integrity_relation(current_rid, target_rid),
        ours_elev, target_elev, station_access,
        desktop, focus_class(anchor, _foreground(user32)))


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args != ["--audit"]:
        print("[G23.4c] Usage: python -m "
              "satou.control.gesture_win32_integrity_audit_g234c --audit")
        print("[G23.4c] No Windows APIs, mouse input or process queries.")
        return 2
    if sys.platform != "win32" or not sys.stdin.isatty():
        print("[G23.4c] BLOCKED: interactive Windows console required.")
        return 2
    print("[G23.4c] FINAL READ-ONLY access audit; NO cursor movement.")
    print("         STOP Capri Gesture first. Do NOT run as Administrator.")
    print("         Type consent, Alt+Tab to test app within 6 seconds,")
    print("         then keep its window in front until audit is complete.")
    print("         F12 aborts. No names, PIDs, SIDs or HWNDs are logged.")
    try:
        phrase = input("Type UJI HAK AKSES G23.4C: ")
    except (KeyboardInterrupt, EOFError):
        print("[G23.4c] CANCELLED")
        return 1
    if type(phrase) is not str or phrase != CONSENT:
        print("[G23.4c] CANCELLED: incorrect consent.")
        return 1
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel, adv = bind_security_api(user32)
        if _emergency(user32):
            print("[G23.4c] STOP: F12.")
            return 1
        print("[G23.4c] Switch to target window now.")
        if not _sleep_cancelable(user32, FOCUS_COUNTDOWN_SECONDS):
            print("[G23.4c] STOP: F12.")
            return 1
        anchor, focus = settle_foreground(user32)
        if focus != "stable" or anchor is None or _emergency(user32):
            print("[G23.4c] STOP: foreground unavailable/changed or F12.")
            return 1
        result = read_snapshot(user32, kernel, adv, anchor)
        if focus_class(anchor, _foreground(user32)) != "stable":
            print("[G23.4c] STOP: foreground changed during snapshot.")
            return 1
        if _emergency(user32) or not result:
            print("[G23.4c] STOP: cancelled/invalid diagnostics.")
            return 1
        print(result, flush=True)
        print("[G23.4c] Completed. Compare with a known-working app.")
        print("         A possible privilege gap is a clue, NOT proof of UIPI.")
        return 0
    except (OSError, ValueError, AttributeError, TypeError,
            OverflowError, ctypes.ArgumentError):
        print("[G23.4c] STOP: Windows query unavailable. No injection.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
