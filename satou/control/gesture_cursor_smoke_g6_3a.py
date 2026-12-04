"""C16-G6.3A: explicit, fixed 24px Windows cursor MOVE-ONLY smoke test.

No webcam, MediaPipe, click/keyboard injection, clipboard, files, cloud,
arbitrary coordinates or model data. Imports do not open a device.
The only live action requires --move-smoke and exact typed consent.

This is NOT hand-tracking-to-cursor yet. The GESTURE lease is process-local;
the owner must stop other PC-control programs before a live smoke run.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import math
import sys
import time

from satou.control.exclusive_modes_c16 import (
    ControlLease, ControlMode, ExclusiveControl, NextStep,
)
from satou.control.gesture_pointer_mapping_g6_2 import ScreenRect

from satou.control.desktop_input_lock_g7 import InputLockDenied, run_with_input_lock

APPROVAL = "IZINKAN GERAK KURSOR G6.3A"
# At most 24 pixels from start on either axis. No arbitrary user/model input.
_FIXED_OFFSETS = ((16, 0), (24, 12), (8, 12), (0, 0))
MAX_MOVES = len(_FIXED_OFFSETS)
_TAKEOVER_TOLERANCE_PX = 4
_WAIT_SECONDS = 0.18
_POLL_SECONDS = 0.02
_VK_F12 = 0x7B


@dataclass(frozen=True)
class CursorSmokeResult:
    status: str
    reason: str
    moves: int = 0


def _require_gesture(control: ExclusiveControl, lease: ControlLease) -> None:
    if (not isinstance(control, ExclusiveControl)
            or not isinstance(lease, ControlLease)
            or control.mode is not ControlMode.GESTURE
            or lease.mode is not ControlMode.GESTURE
            or not control.allows(lease)):
        raise PermissionError("GESTURE-only lease required")


class WindowsCursor:
    """Win32 user32 bound only when the explicit smoke is authorized."""

    def __init__(self) -> None:
        if sys.platform != "win32":
            raise OSError("Windows only")
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.GetSystemMetrics.argtypes = [ctypes.c_int]
        user32.GetSystemMetrics.restype = ctypes.c_int
        user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
        user32.GetCursorPos.restype = wintypes.BOOL
        user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
        user32.SetCursorPos.restype = wintypes.BOOL
        user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
        user32.GetAsyncKeyState.restype = ctypes.c_short
        self._api = user32

    def bounds(self) -> ScreenRect:
        # Windows SM_X/Y/CX/CYVIRTUALSCREEN support negative monitor origins.
        metric = self._api.GetSystemMetrics
        return ScreenRect(metric(76), metric(77), metric(78), metric(79))

    def position(self) -> tuple[int, int]:
        point = wintypes.POINT()
        if not self._api.GetCursorPos(ctypes.byref(point)):
            raise OSError("Cursor unavailable")
        return (point.x, point.y)

    def f12_pressed(self) -> bool:
        return bool(self._api.GetAsyncKeyState(_VK_F12) & 0x8000)

    def move(self, x: int, y: int) -> bool:
        return bool(self._api.SetCursorPos(x, y))


def _within(bounds: ScreenRect, xy: tuple[int, int]) -> bool:
    return (bounds.left <= xy[0] < bounds.left + bounds.width
            and bounds.top <= xy[1] < bounds.top + bounds.height)


def _same_position(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return (math.hypot(a[0] - b[0], a[1] - b[1])
            <= _TAKEOVER_TOLERANCE_PX)


def _check_stop(api, *, control: ExclusiveControl, lease: ControlLease,
                last: tuple[int, int] | None = None) -> str | None:
    if not control.allows(lease):
        return "lease_revoked"
    if api.f12_pressed():
        return "emergency_f12"
    if last is not None and not _same_position(api.position(), last):
        return "manual_pointer_takeover"
    return None


def _wait_safe(api, *, control: ExclusiveControl, lease: ControlLease,
               last: tuple[int, int], sleeper) -> str | None:
    # Poll F12 even while the program has no focused console/OpenCV window.
    for _ in range(round(_WAIT_SECONDS / _POLL_SECONDS)):
        reason = _check_stop(api, control=control, lease=lease, last=last)
        if reason is not None:
            return reason
        sleeper(_POLL_SECONDS)
    return _check_stop(api, control=control, lease=lease, last=last)


def run_smoke(*, control: ExclusiveControl, lease: ControlLease,
              approved: bool = False, backend_factory=WindowsCursor,
              sleeper=time.sleep) -> CursorSmokeResult:
    """At most four short moves, restore start only if no manual takeover.

    One GESTURE-only session; failed/cancelled moves are never retried. A
    physical takeover or emergency F12 stops without repositioning the cursor.
    """
    _require_gesture(control, lease)
    if approved is not True:
        return CursorSmokeResult("blocked", "explicit_approval_required")
    try:
        api = backend_factory()
        bounds = api.bounds()
        if not isinstance(bounds, ScreenRect):
            return CursorSmokeResult("blocked", "screen_unavailable")
        original = api.position()
        if (type(original) is not tuple or len(original) != 2 or
                any(type(v) is not int for v in original) or
                not _within(bounds, original)):
            return CursorSmokeResult("blocked", "cursor_outside_screen")
        last = original
        before = _wait_safe(api, control=control, lease=lease,
                            last=last, sleeper=sleeper)
        if before is not None:
            return CursorSmokeResult("stopped", before)

        moves = 0
        for dx, dy in _FIXED_OFFSETS:
            reason = _check_stop(api, control=control, lease=lease, last=last)
            if reason is not None:
                return CursorSmokeResult("stopped", reason, moves)
            target = (min(bounds.left + bounds.width - 1,
                          max(bounds.left, original[0] + dx)),
                      min(bounds.top + bounds.height - 1,
                          max(bounds.top, original[1] + dy)))
            if not api.move(*target):
                return CursorSmokeResult("stopped", "cursor_move_failed", moves)
            moves += 1
            last = target
            reason = _wait_safe(api, control=control, lease=lease,
                                last=last, sleeper=sleeper)
            if reason is not None:
                return CursorSmokeResult("stopped", reason, moves)
        return CursorSmokeResult("completed", "short_pattern_observed", moves)
    except KeyboardInterrupt:
        return CursorSmokeResult("stopped", "console_interrupt")
    except (OSError, ValueError, TypeError, AttributeError):
        # Do not expose desktop state, input paths or Win32 error strings.
        return CursorSmokeResult("stopped", "cursor_backend_unavailable")


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args != ["--move-smoke"]:
        print("Usage: python -m satou.control.gesture_cursor_smoke_g6_3a --move-smoke")
        print("[C16-G6.3A] Mouse remains OFF; no device accessed.")
        return 2
    print("[C16-G6.3A] PERINGATAN: tes ini akan menggeser KURSOR WINDOWS NYATA")
    print("[C16-G6.3A] Maksimal 24px tiap sumbu, 4 langkah, tanpa klik/drag.")
    print("[C16-G6.3A] F12 = stop darurat; gerakkan mouse manual untuk ambil alih.")
    print("[C16-G6.3A] Tutup PC Control lain. Webcam dan cloud tidak digunakan.")
    try:
        answer = input("Ketik IZINKAN GERAK KURSOR G6.3A untuk satu tes: ")
    except (EOFError, KeyboardInterrupt):
        print("[C16-G6.3A] Dibatalkan tanpa akses mouse.")
        return 1
    if answer != APPROVAL:
        print("[C16-G6.3A] Dibatalkan tanpa akses mouse.")
        return 1
    def one_session():
        owner = ExclusiveControl()
        owner.request(ControlMode.GESTURE)
        lease = owner.acknowledge_started(ControlMode.GESTURE)
        try:
            return run_smoke(control=owner, lease=lease, approved=True)
        finally:
            if owner.fail_closed() is NextStep.STOP_OLD:
                owner.acknowledge_stopped(ControlMode.GESTURE)

    try:
        result = run_with_input_lock(one_session)
    except InputLockDenied:
        print("[C16-G7] blocked: desktop_input_busy_or_unavailable; "
              "moves=0; camera=OFF; cloud=OFF.")
        return 1
    print(f"[C16-G6.3A] {result.status}: {result.reason}; "
          f"moves={result.moves}; clicks=0; camera=OFF; cloud=OFF.")
    return 0 if result.status == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
