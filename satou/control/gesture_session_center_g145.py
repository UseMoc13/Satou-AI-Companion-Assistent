"""G14.5: one-time safety-gated cursor centering at an approved session start.

Pure validation policy. Does not open a camera, inspect screen contents,
record coordinates, import Win32, or move anything unless the GESTURE lease
and the higher-level one-session approval have already been checked.

The initial move happens before prearm and is NOT counted as gesture input.
The runtime builds its G14 cursor-position baseline only AFTER this move.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

from satou.control.exclusive_modes_c16 import ControlLease, ExclusiveControl
from satou.control.gesture_finger_move_gate_g6_3b import _require_gesture
from satou.control.gesture_pointer_mapping_g6_2 import ScreenRect

CENTER_TOLERANCE_PX = 6


@dataclass(frozen=True)
class CenterResult:
    ok: bool
    reason: str
    moved: bool = False


def _valid(bounds: ScreenRect, position: object) -> bool:
    return (
        isinstance(position, tuple) and len(position) == 2
        and all(type(v) is int for v in position)
        and bounds.left <= position[0] < bounds.left + bounds.width
        and bounds.top <= position[1] < bounds.top + bounds.height
    )


def approved_session_center(*, cursor, bounds: ScreenRect,
                            control: ExclusiveControl,
                            lease: ControlLease) -> CenterResult:
    """Center once on the primary screen, after camera+consent+input lock.

    A fake cursor without primary_screen_center uses the virtual desktop
    center, allowing offline tests to run on non-Windows platforms.
    The real Windows implementation supplies its primary monitor center.
    """
    _require_gesture(control, lease)
    if not isinstance(bounds, ScreenRect):
        return CenterResult(False, "screen_unavailable")
    try:
        if cursor.f12_pressed():
            return CenterResult(False, "emergency_f12")
        if cursor.buttons_pressed():
            return CenterResult(False, "mouse_button_held")
        before = cursor.position()
        if not _valid(bounds, before):
            return CenterResult(False, "invalid_initial_pointer")

        primary_center = getattr(cursor, "primary_screen_center", None)
        center = (primary_center(bounds) if callable(primary_center)
                  else (bounds.left + bounds.width // 2,
                        bounds.top + bounds.height // 2))
        if not _valid(bounds, center):
            return CenterResult(False, "invalid_center_position")

        _require_gesture(control, lease)
        if cursor.f12_pressed():
            return CenterResult(False, "emergency_f12")
        if cursor.buttons_pressed():
            return CenterResult(False, "mouse_button_held")
        if cursor.position() != before:
            # Do not override an external pointer movement just before
            # centering. No forced recenter or reposition after takeover.
            return CenterResult(False, "manual_pointer_takeover")
        if center == before:
            return CenterResult(True, "already_centered")
        if cursor.move(*center) is not True:
            return CenterResult(False, "startup_center_failed")
        actual = cursor.position()
        if (not _valid(bounds, actual) or
                math.hypot(actual[0] - center[0],
                           actual[1] - center[1]) > CENTER_TOLERANCE_PX):
            return CenterResult(False, "startup_center_postcheck_failed")
        return CenterResult(True, "startup_centered", True)
    except PermissionError:
        raise
    except (AttributeError, OSError, ValueError, TypeError):
        return CenterResult(False, "startup_center_unavailable")
