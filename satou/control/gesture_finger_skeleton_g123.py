"""G12.3: draw an EPHEMERAL MediaPipe 21-point finger skeleton locally.

Only the already-consented preview frames are annotated in memory. No
camera opens, cursor/keyboard actions, file I/O, frame storage or cloud.
OpenCV is passed in by the caller; this module does not import it.
"""
from __future__ import annotations

import math
from typing import Sequence

from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_finger_states_g12 import FingerPattern

# Standard 21-landmark MediaPipe Hands topology.
PALM_BONES = ((0, 5), (5, 9), (9, 13), (13, 17), (17, 0))
FINGER_BONES = (
    ((0, 1), (1, 2), (2, 3), (3, 4)),
    ((5, 6), (6, 7), (7, 8)),
    ((9, 10), (10, 11), (11, 12)),
    ((13, 14), (14, 15), (15, 16)),
    ((17, 18), (18, 19), (19, 20)),
)
TIP_IDS = (4, 8, 12, 16, 20)

# OpenCV BGR palette. Designed for contrast on real camera frames.
COLOR_PALM = (230, 190, 70)       # cyan-blue
COLOR_UP = (60, 220, 60)          # green
COLOR_DOWN = (30, 150, 255)       # orange
COLOR_UNSURE = (0, 240, 255)      # yellow
COLOR_JOINT = (255, 255, 255)


def _valid_hand(hand: Sequence[NormalizedPoint]) -> bool:
    return (isinstance(hand, (tuple, list))
            and len(hand) == 21
            and all(isinstance(p, NormalizedPoint)
                    and type(p.x) in (int, float)
                    and type(p.y) in (int, float)
                    and math.isfinite(p.x) and math.isfinite(p.y)
                    and 0.0 <= p.x <= 1.0 and 0.0 <= p.y <= 1.0
                    for p in hand))


def draw_finger_skeleton(
    frame, hand: Sequence[NormalizedPoint], pattern: FingerPattern,
    *, cv2_module
) -> bool:
    """Draw locally, never return/send landmark positions.

    Invalid, missing or ambiguous multi-hand samples draw no skeleton
    rather than retaining a stale hand position from a previous frame.
    """
    if not _valid_hand(hand) or not isinstance(pattern, FingerPattern):
        return False
    shape = getattr(frame, "shape", None)
    if not isinstance(shape, (tuple, list)) or len(shape) < 2:
        return False
    height, width = shape[:2]
    if type(height) is not int or type(width) is not int or height < 2 or width < 2:
        return False

    pix = [
        (max(0, min(width - 1, round(p.x * (width - 1)))),
         max(0, min(height - 1, round(p.y * (height - 1)))))
        for p in hand
    ]
    for start, end in PALM_BONES:
        cv2_module.line(frame, pix[start], pix[end], COLOR_PALM, 2)

    for finger_index, links in enumerate(FINGER_BONES):
        state = pattern.states[finger_index]
        color = (COLOR_UP if state is True else
                 COLOR_DOWN if state is False else COLOR_UNSURE)
        for start, end in links:
            cv2_module.line(frame, pix[start], pix[end], color, 2)
        cv2_module.circle(frame, pix[TIP_IDS[finger_index]], 6, color, 2)

    for point in pix:
        cv2_module.circle(frame, point, 2, COLOR_JOINT, -1)
    return True
