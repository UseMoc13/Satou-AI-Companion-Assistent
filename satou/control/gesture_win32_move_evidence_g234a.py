"""C16 G23.4a: isolated Win32 pointer failure evidence (NOT production).

This explicit, typed-consent Windows console test compares one bounded
SetCursorPos and one bounded absolute SendInput movement. No camera, AI,
microphone, clicks, wheel, process/window names, screenshots, networking,
privilege changes, or persistent settings. F12 cancels the probe.

Only fixed categorical local output is printed; pointer coordinates and
raw Win32 errors never leave the process.
"""
from __future__ import annotations

import ctypes
from dataclasses import dataclass
import sys

from satou.control.gesture_win32_move_ab_g234 import (
    PAUSE_SECONDS, STEP_PX,
    _Input, _MouseInput,
    _MOUSEEVENTF_ABSOLUTE, _MOUSEEVENTF_MOVE, _MOUSEEVENTF_VIRTUALDESK,
    _buttons, _clip, _desktop, _emergency, _native_api, _point,
    _sleep_cancelable, absolute_coordinates, plan_horizontal_step,
)

CONSENT = "UJI MOVE G23.4A"
TOLERANCE_PX = 6
READBACK_DELAY_SECONDS = 0.24
BENCHMARK_BACKENDS = ("SetCursorPos", "SendInput")

_ERRORS = {
    0: "no_extended_error",
    5: "access_denied",
    6: "invalid_handle",
    8: "memory",
    87: "invalid_parameter",
    170: "busy",
}
_POSITIONS = frozenset(("origin", "target", "other", "unavailable"))
_CLIPS = frozenset(("full", "restricted", "unknown"))
_RESULTS = frozenset((
    "readback_ok", "readback_mismatch", "repositioned_after_move",
    "send_failed", "emergency_f12", "button_held",
    "position_unavailable", "takeover_or_stop", "clip_restricted",
    "clip_unknown", "target_unavailable", "readback_unavailable",
    "foreground_changed", "foreground_unavailable",
))
_ERRORS_OK = frozenset(_ERRORS.values()) | frozenset(("none", "other"))
_STOP_RESULTS = frozenset((
    "emergency_f12", "button_held", "position_unavailable",
    "takeover_or_stop", "clip_restricted", "clip_unknown",
    "target_unavailable", "readback_unavailable",
    "foreground_changed", "foreground_unavailable",
))


def classify_error(code: object) -> str:
    """Categorize immediate ctypes.get_last_error, without raw numbers."""
    if type(code) is not int or code < 0:
        return "other"
    return _ERRORS.get(code, "other")


def classify_readback(point, origin, target, tolerance: int = TOLERANCE_PX) -> str:
    """Compare valid internal coordinates, export only a constant label."""
    if (type(tolerance) is not int or not 0 <= tolerance <= TOLERANCE_PX
            or any(type(v) is not tuple or len(v) != 2 or
                   any(type(n) is not int for n in v)
                   for v in (origin, target))):
        return "unavailable"
    if point is None or type(point) is not tuple or len(point) != 2 or (
            any(type(n) is not int for n in point)):
        return "unavailable"
    if max(abs(point[0] - target[0]),
           abs(point[1] - target[1])) <= tolerance:
        return "target"
    if max(abs(point[0] - origin[0]),
           abs(point[1] - origin[1])) <= tolerance:
        return "origin"
    return "other"


@dataclass(frozen=True)
class StageEvidence:
    status: str
    error: str
    clip_before: str
    clip_after: str
    immediate: str
    delayed: str

    def safe_line(self, backend: str) -> str | None:
        """Status-only string. Never copy unknown/native strings."""
        if (backend not in BENCHMARK_BACKENDS or self.status not in _RESULTS or
                self.error not in _ERRORS_OK or
                self.clip_before not in _CLIPS or
                self.clip_after not in _CLIPS or
                self.immediate not in _POSITIONS or
                self.delayed not in _POSITIONS):
            return None
        return (
            f"[G23.4a] backend={backend} result={self.status} "
            f"error={self.error} clip={self.clip_before}/{self.clip_after} "
            f"point={self.immediate}/{self.delayed}"
        )


def _evidence(status: str, *, error: str = "none",
              clip_before: str = "unknown", clip_after: str = "unknown",
              immediate: str = "unavailable",
              delayed: str = "unavailable") -> StageEvidence:
    return StageEvidence(status, error, clip_before, clip_after,
                         immediate, delayed)


def _last_error() -> int:
    # On Windows, _native_api uses WinDLL(use_last_error=True) so ctypes
    # copies the Win32 LastError immediately after each call.
    method = getattr(ctypes, "get_last_error", None)
    return int(method()) if callable(method) else 0


def _clear_error() -> None:
    method = getattr(ctypes, "set_last_error", None)
    if callable(method):
        method(0)


def _issue_sendinput(api, target, desktop):
    """Exactly one MOVE-only absolute event; no click or keyboard flags."""
    pair = absolute_coordinates(target, desktop)
    if pair is None:
        return False
    flags = (_MOUSEEVENTF_MOVE | _MOUSEEVENTF_ABSOLUTE |
             _MOUSEEVENTF_VIRTUALDESK)
    packet = (_Input * 1)(
        _Input(0, _MouseInput(pair[0], pair[1], 0, flags, 0, 0)))
    _clear_error()
    return api.SendInput(1, packet, ctypes.sizeof(_Input)) == 1


def run_stage(api, backend: str, *, wait=_sleep_cancelable,
              read_error=_last_error, foreground_guard=None) -> StageEvidence:
    """One fixed small move with pre/post clip and two readbacks.

    The separate probe does not intercept app events; readback success
    does not establish whether hover/click is accepted by a target.
    """
    if backend not in BENCHMARK_BACKENDS:
        return _evidence("takeover_or_stop")
    if _emergency(api):
        return _evidence("emergency_f12")
    if _buttons(api):
        return _evidence("button_held")
    desktop = _desktop(api)
    origin = _point(api)
    if desktop is None or origin is None:
        return _evidence("position_unavailable")
    before = _clip(api, desktop)
    if before != "full":
        status = "clip_restricted" if before == "restricted" else "clip_unknown"
        return _evidence(status, clip_before=before, clip_after=before)
    target = plan_horizontal_step(origin, desktop, STEP_PX)
    if target is None:
        return _evidence("target_unavailable", clip_before=before,
                         clip_after=before)
    # Never issue an event if another pointer owner took over during
    # preparation; no retry after takeover or refusal.
    if _emergency(api) or _buttons(api) or _point(api) != origin:
        return _evidence("takeover_or_stop", clip_before=before,
                         clip_after=before)

    # G23.4b strictly read-only foreground equality check. Optional:
    # standalone G23.4a retains its original behavior by default.
    if foreground_guard is not None:
        focus = foreground_guard()
        if focus != "stable":
            return _evidence(
                "foreground_changed" if focus == "changed"
                else "foreground_unavailable",
                clip_before=before, clip_after=before)

    if backend == "SetCursorPos":
        _clear_error()
        issued = api.SetCursorPos(*target) != 0
        code = int(read_error()) if not issued else None
    else:
        # This call does not share a backend with production Capri.
        issued = _issue_sendinput(api, target, desktop)
        code = int(read_error()) if not issued else None
    # GetLastError must be captured BEFORE any readback/API query.
    error = classify_error(code) if code is not None else "none"

    immediate_point = _point(api)
    immediate = classify_readback(immediate_point, origin, target)
    focus_after_submit = (foreground_guard() if foreground_guard is not None
                          else "stable")
    # Even on Windows API failure, measure the pointer once more; this
    # distinguishes an unchanged pointer from a later OS adjustment.
    survived = wait(api, READBACK_DELAY_SECONDS)
    delayed_point = _point(api)
    delayed = classify_readback(delayed_point, origin, target)
    after = _clip(api, desktop)
    focus_after_delay = (foreground_guard() if foreground_guard is not None
                         else "stable")

    if not survived or _emergency(api):
        status = "emergency_f12"
    elif foreground_guard is not None and (
            focus_after_submit != "stable" or focus_after_delay != "stable"):
        status = ("foreground_changed" if "changed" in (
            focus_after_submit, focus_after_delay)
            else "foreground_unavailable")
    elif immediate == "unavailable" or delayed == "unavailable":
        status = "readback_unavailable"
    elif not issued:
        status = "send_failed"
    elif immediate != "target":
        status = "readback_mismatch"
    elif delayed != "target":
        status = "repositioned_after_move"
    else:
        status = "readback_ok"
    return _evidence(status, error=error, clip_before=before,
                     clip_after=after, immediate=immediate,
                     delayed=delayed)




def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args != ["--probe"]:
        print("[G23.4a] Usage: python -m "
              "satou.control.gesture_win32_move_evidence_g234a --probe")
        print("[G23.4a] No camera, mouse movement or Win32 calls.")
        return 2
    if sys.platform != "win32" or not sys.stdin.isatty():
        print("[G23.4a] BLOCKED: interactive Windows terminal required.")
        return 2
    print("[G23.4a] STOP Capri Gesture FIRST. Run only on normal")
    print("         user-level apps; not admin/security prompts or games.")
    print("[G23.4a] Two small horizontal OS moves, maximum 48px each.")
    print("         No clicks, keys, camera, clip changes or escalation.")
    print("         After consent, Alt+Tab to your test app in 6 seconds.")
    print("         F12 aborts. Move the physical mouse as little as possible.")
    try:
        phrase = input("Type UJI MOVE G23.4A to authorize: ")
    except (EOFError, KeyboardInterrupt):
        print("[G23.4a] CANCELLED")
        return 1
    if type(phrase) is not str or phrase != CONSENT:
        print("[G23.4a] CANCELLED: invalid consent.")
        return 1
    try:
        api = _native_api()
        if _emergency(api) or _buttons(api):
            print("[G23.4a] BLOCKED: release F12 and all mouse buttons.")
            return 1
        print("[G23.4a] Switch to the target window via Alt+Tab.")
        if not _sleep_cancelable(api, PAUSE_SECONDS):
            print("[G23.4a] STOPPED: F12.")
            return 1
        for i, backend in enumerate(BENCHMARK_BACKENDS):
            if i and not _sleep_cancelable(api, 2.0):
                print("[G23.4a] STOPPED: F12.")
                return 1
            evidence = run_stage(api, backend)
            line = evidence.safe_line(backend)
            if line is None:
                print("[G23.4a] STOPPED: invalid diagnostic state.")
                return 1
            print(line, flush=True)
            if evidence.status in _STOP_RESULTS:
                print("[G23.4a] STOPPED: safety/desktop condition.")
                return 1
        print("[G23.4a] Completed. Share only two [G23.4a] backend lines.")
        print("         A successful readback does NOT prove app hover acceptance.")
        return 0
    except (OSError, ValueError, AttributeError, TypeError):
        print("[G23.4a] BLOCKED: native Windows input query unavailable.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
