"""C16-G21.1: pure allowlisted mouse/scroll action routing.

Does not import OS input, camera, screen, network, or device capabilities.
The already consented MappedGestureGate owns F12, exclusive lease, pointer
takeover, dwell, rate limits and UP-only shutdown. This resolver does not
execute actions or authorize any input.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ButtonRoute:
    action: str
    side: str
    click_method: str | None
    press_method: str | None
    release_method: str | None


BUTTON_ROUTES = {
    "left_click": ButtonRoute(
        "left_click", "left", "click_left", "press_left", "release_left"),
    "right_click": ButtonRoute(
        "right_click", "right", "click_right", "press_right", "release_right"),
    "middle_click": ButtonRoute(
        "middle_click", "middle", "click_middle", None, None),
    "left_hold": ButtonRoute(
        "left_hold", "left", "click_left", "press_left", "release_left"),
    "right_hold": ButtonRoute(
        "right_hold", "right", "click_right", "press_right", "release_right"),
    # G21.2: explicit Hold-only; no click, keyboard, or arbitrary methods.
    "drag": ButtonRoute(
        "drag", "left", None, "press_left", "release_left"),
}

SCROLL_ROUTES = frozenset(("scroll_universal", "scroll_up", "scroll_down"))
# G22.1: navigation is a SEPARATE Trigger-only allowlist, not a button
# hold/click or a keyboard chord. No dynamic method names from JSON.
NAVIGATION_ROUTES = {
    "backward": "navigate_backward",
    "forward": "navigate_forward",
}


def navigation_route(action: str, *, trigger: bool, hold: bool,
                     move_cursor: bool) -> str | None:
    if (type(action) is not str or type(trigger) is not bool
            or type(hold) is not bool or type(move_cursor) is not bool
            or not trigger or hold or move_cursor):
        return None
    return NAVIGATION_ROUTES.get(action)



def button_route(action: str, *, trigger: bool, hold: bool) -> ButtonRoute | None:
    """Only already-supported mouse mappings; no dynamic method creation.

    Trigger+Hold on left/right hold actions remains valid for compatibility
    with G19.2.5 per-pose flags. A middle click is always trigger-only.
    Trigger+Hold is also preserved for left_click/right_click profiles.
    """
    if type(action) is not str or type(trigger) is not bool or type(hold) is not bool:
        return None
    result = BUTTON_ROUTES.get(action)
    if result is None or not (trigger or hold):
        return None
    if result.side == "middle" and (not trigger or hold):
        return None
    if result.action == "drag" and (trigger or not hold):
        return None
    if hold and result.press_method is None:
        return None
    return result


def scroll_route(action: str, *, move_cursor: bool) -> str | None:
    """Whitelist known wheel actions; do not move pointer during scroll."""
    if type(action) is not str or type(move_cursor) is not bool or move_cursor:
        return None
    return action if action in SCROLL_ROUTES else None


def guarded_dispatch(cursor, method: str | None, safety_guard) -> str | None:
    """Invoke ONE allowlisted method only after the existing safety guard.

    An unexpected exception/false result does not retry a button DOWN.
    The gate owns recovery and must stop/release on error.
    """
    if method not in frozenset((
            "click_left", "click_right", "click_middle",
            "press_left", "press_right",
            "release_left", "release_right",
            "navigate_backward", "navigate_forward")):
        return "invalid_mapping_action"
    if not callable(safety_guard):
        return "gesture_input_failed"
    reason = safety_guard()
    if reason is not None:
        return reason
    method_fn = getattr(cursor, method, None)
    if not callable(method_fn):
        return "gesture_input_failed"
    try:
        if method_fn() is True:
            return None
    except (OSError, TypeError, ValueError, AttributeError):
        pass
    return "gesture_input_failed"
