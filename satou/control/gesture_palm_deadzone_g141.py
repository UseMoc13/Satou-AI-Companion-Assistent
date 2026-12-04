"""G14.1: local-only thumb-in-palm deadzone for G14 gesture classification.

Uses 2D normalized MediaPipe Tasks landmarks. The palm exclusion region
prevents thumb-on-palm false positives from being interpreted as thumb raised.
It does NOT change G12/G13 recognition and grants no Windows input authority.
"""
from __future__ import annotations

import math
from collections.abc import Sequence

from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_finger_states_g12 import (
    FingerPattern, UNKNOWN, classify_fingers,
)

PALM_DEPTH_MIN = 0.18
PALM_DEPTH_MAX = 0.87
PALM_HALF_WIDTH = 0.59


def palm_depth_limits(height_percent: int = 100) -> tuple[float, float]:
    """Scale vertical palm extent around its previous center (100% unchanged)."""
    if type(height_percent) is not int or not 10 <= height_percent <= 200:
        raise ValueError("invalid_palm_height")
    center = (PALM_DEPTH_MIN + PALM_DEPTH_MAX) / 2.0
    radius = (PALM_DEPTH_MAX - PALM_DEPTH_MIN) / 2.0
    stretch = height_percent / 100.0
    return center - radius * stretch, center + radius * stretch

LABELS = {
    (False, False, False, False, False): "FIST",
    (False, True, True, False, False): "PEACE",
    (True, True, False, False, False): "THUMB_INDEX",
    (False, True, False, False, False): "INDEX_ONLY",
    (True, True, True, True, True): "OPEN_PALM",
    (True, False, False, False, False): "THUMB_ONLY",
}


def palm_geometry(hand: Sequence[NormalizedPoint]):
    """Return (wrist, palm-axis unit vector, span) or None, no raw logging."""
    if not isinstance(hand, (list, tuple)) or len(hand) != 21:
        return None
    for p in hand:
        if (not isinstance(p, NormalizedPoint)
                or type(p.x) not in (int, float)
                or type(p.y) not in (int, float)
                or not math.isfinite(p.x) or not math.isfinite(p.y)
                or not (0 <= p.x <= 1 and 0 <= p.y <= 1)):
            return None
    wrist, middle = hand[0], hand[9]
    dx, dy = middle.x - wrist.x, middle.y - wrist.y
    length = math.hypot(dx, dy)
    if length < 0.07:
        return None
    return wrist, (dx / length, dy / length), length


def thumb_inside_palm(hand: Sequence[NormalizedPoint],
                      width_percent: int = 100,
                      height_percent: int = 100) -> bool:
    """Conservative palm-centered ellipse-like box, mirror/rotation invariant.

    This is a LANDMARK deadzone (not a mouse-position deadzone).
    Outside the palm, the thumb can be recognized normally even while
    approaching the index. Inside the palm it must not count as extended.
    """
    if type(width_percent) is not int or not 10 <= width_percent <= 200:
        raise ValueError("invalid_palm_width")
    depth_min, depth_max = palm_depth_limits(height_percent)
    geom = palm_geometry(hand)
    if geom is None:
        return False
    wrist, axis, span = geom
    px, py = hand[4].x - wrist.x, hand[4].y - wrist.y
    depth = (px * axis[0] + py * axis[1]) / span
    side = abs(px * -axis[1] + py * axis[0]) / span
    return (depth_min <= depth <= depth_max
            and side <= PALM_HALF_WIDTH * width_percent / 100.0)


def apply_palm_deadzone(hand: Sequence[NormalizedPoint],
                        pattern: FingerPattern,
                        width_percent: int = 100,
                        height_percent: int = 100) -> FingerPattern:
    """Override the thumb alone when confidently within central palm."""
    if not isinstance(pattern, FingerPattern):
        return UNKNOWN
    if not thumb_inside_palm(hand, width_percent, height_percent):
        return pattern
    states = (False,) + pattern.states[1:]
    if any(state is None for state in states):
        return FingerPattern(states, "UNSURE", None)
    return FingerPattern(states, LABELS.get(states, "OTHER"),
                         sum(bool(state) for state in states))


def classify_g14_fingers(hand: Sequence[NormalizedPoint],
                         width_percent: int = 100,
                         height_percent: int = 100) -> FingerPattern:
    return apply_palm_deadzone(
        hand, classify_fingers(hand), width_percent, height_percent)


def palm_preview_polygon(hand: Sequence[NormalizedPoint], width: int,
                         height: int, width_percent: int = 100,
                         height_percent: int = 100):
    """Four points for an optional, local camera-only deadzone outline."""
    if type(width_percent) is not int or not 10 <= width_percent <= 200:
        raise ValueError("invalid_palm_width")
    depth_min, depth_max = palm_depth_limits(height_percent)
    geom = palm_geometry(hand)
    if geom is None or type(width) is not int or type(height) is not int:
        return None
    if width < 2 or height < 2:
        return None
    wrist, (ux, uy), span = geom
    corners = []
    half = PALM_HALF_WIDTH * width_percent / 100.0
    for depth, side in (
        (depth_min, -half),
        (depth_min, half),
        (depth_max, half),
        (depth_max, -half),
    ):
        x = wrist.x + span * (depth * ux - side * uy)
        y = wrist.y + span * (depth * uy + side * ux)
        corners.append((
            max(0, min(width - 1, round(x * (width - 1)))),
            max(0, min(height - 1, round(y * (height - 1)))),
        ))
    return tuple(corners)


def draw_palm_deadzone(cv2, frame, hand,
                       width_percent: int = 100,
                       height_percent: int = 100) -> bool:
    height, width = frame.shape[:2]
    vertices = palm_preview_polygon(
        hand, width, height, width_percent, height_percent)
    if vertices is None:
        return False
    for i in range(4):
        cv2.line(frame, vertices[i], vertices[(i + 1) % 4],
                 (225, 135, 50), 1)
    return True
