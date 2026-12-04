"""G12.3: optional 21-point hand skeleton + recent index-tip motion trail.

Pure view rendering; accepts MediaPipe Tasks points already in RAM.
No camera acquisition, cursor/keyboard control, file recording or cloud.
Every frame is drawn directly on the existing local OpenCV preview only.
"""
from __future__ import annotations

from collections import deque
import math
from typing import Sequence

from satou.control.gesture_intent_g6 import NormalizedPoint
from satou.control.gesture_finger_states_g12 import FingerPattern

# Standard 21-landmark MediaPipe hand topology. Draw all five fingers
# including the thumb, with the thumb joints shown in a distinct color.
HAND_CONNECTIONS = (
    (0, 1), (1, 2), (2, 3), (3, 4),      # thumb
    (0, 5), (5, 6), (6, 7), (7, 8),      # index
    (5, 9), (9, 10), (10, 11), (11, 12),# middle
    (9, 13), (13, 14), (14, 15), (15, 16), # ring
    (13, 17), (17, 18), (18, 19), (19, 20), # pinky
    (0, 17),                           # palm
)
FINGERTIPS = (4, 8, 12, 16, 20)
# BGR, not RGB; colors stay in the user's local preview frame.
THUMB_COLOR = (240, 110, 235)
INDEX_COLOR = (0, 235, 255)
BONE_COLOR = (210, 190, 120)
TRAIL_COLOR = (0, 190, 255)
RAISED_COLOR = (80, 220, 80)
FOLDED_COLOR = (80, 100, 240)
UNKNOWN_COLOR = (180, 180, 180)


def hand_pixels(hand: Sequence[NormalizedPoint], width: int, height: int
                ) -> tuple[tuple[int, int], ...] | None:
    """Convert a single validated hand to pixels in the ALREADY flipped image."""
    if not isinstance(hand, (list, tuple)) or len(hand) != 21:
        return None
    if (type(width) is not int or type(height) is not int
            or width < 2 or height < 2):
        return None
    coordinates = []
    for point in hand:
        if not isinstance(point, NormalizedPoint):
            return None
        if not (
            type(point.x) in (int, float) and
            type(point.y) in (int, float) and
            math.isfinite(point.x) and math.isfinite(point.y) and
            0 <= point.x <= 1 and 0 <= point.y <= 1
        ):
            return None
        coordinates.append((
            min(width - 1, max(0, round(point.x * (width - 1)))),
            min(height - 1, max(0, round(point.y * (height - 1)))),
        ))
    return tuple(coordinates)


class FingerSkeletonPreview:
    """Ephemeral 12-point index-tip history; reset on missing/ambiguous hand."""

    def __init__(self) -> None:
        self._index_trail: deque[tuple[int, int]] = deque(maxlen=12)

    def reset(self) -> None:
        self._index_trail.clear()

    def draw(self, cv2, frame, hands: Sequence[Sequence[NormalizedPoint]],
             pattern: FingerPattern) -> bool:
        """Draw only for one valid hand; never stores the image or raw landmarks.

        Returns True if it painted the preview. This rendering result is NOT
        connected to any gesture or OS authorization decision.
        """
        if not isinstance(hands, (list, tuple)) or len(hands) != 1:
            self.reset()
            return False
        height, width = frame.shape[:2]
        pixels = hand_pixels(hands[0], int(width), int(height))
        if pixels is None:
            self.reset()
            return False

        for i, j in HAND_CONNECTIONS:
            color = (THUMB_COLOR if i in (0, 1, 2, 3) and j <= 4 else
                     INDEX_COLOR if j in (5, 6, 7, 8) else BONE_COLOR)
            cv2.line(frame, pixels[i], pixels[j], color, 2)
        for xy in pixels:
            cv2.circle(frame, xy, 3, (245, 245, 245), -1)

        states = pattern.states if isinstance(pattern, FingerPattern) else (
            None, None, None, None, None)
        for tip_id, state in zip(FINGERTIPS, states):
            color = (RAISED_COLOR if state is True else
                     FOLDED_COLOR if state is False else UNKNOWN_COLOR)
            cv2.circle(frame, pixels[tip_id], 7, color, 2)

        # A small visible history illustrates where MediaPipe's index TIP
        # travelled in the webcam, not the mouse's OS-screen trajectory.
        self._index_trail.append(pixels[8])
        for before, after in zip(self._index_trail,
                                 list(self._index_trail)[1:]):
            cv2.line(frame, before, after, TRAIL_COLOR, 2)

        index_x, index_y = pixels[8]
        x0, x1 = max(0, index_x - 11), min(width - 1, index_x + 11)
        y0, y1 = max(0, index_y - 11), min(height - 1, index_y + 11)
        cv2.line(frame, (x0, index_y), (x1, index_y), INDEX_COLOR, 1)
        cv2.line(frame, (index_x, y0), (index_x, y1), INDEX_COLOR, 1)
        return True
