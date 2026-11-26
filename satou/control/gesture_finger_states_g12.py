"""G12: CVZone-inspired, Tasks-API-compatible five-finger states.

This is a small, locally adapted geometry-only part of the
CVZone HandTrackingModule.fingersUp() approach (MIT-licensed):
https://github.com/cvzone/cvzone/blob/master/cvzone/HandTrackingModule.py
Copyright (c) 2021 Vizdx LLC, Computer Vision Zone.
See third_party_licenses/CVZONE_LICENSE.txt.

Unlike the original module, this adapter consumes the existing Satou
MediaPipe Tasks 21-point NormalizedPoint objects and does NOT instantiate
another MediaPipe hand detector or webcam. The palm-axis projection
generalizes the upright-hand tip-vs-PIP comparison to tilted images.
Thumb is measured separately using its local sideways axis.
It is a heuristic, NOT a calibrated gesture or OS input authorization.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence

from satou.control.gesture_intent_g6 import NormalizedPoint

FINGER_NAMES = ("thumb", "index", "middle", "ring", "pinky")
# CVZone uses fingertip vs joint-two-below for the four long fingers.
LONG_FINGER_TIP_PIP = ((8, 6), (12, 10), (16, 14), (20, 18))
UNKNOWN_STATES = (None, None, None, None, None)

_LABELS = {
    (False, False, False, False, False): "FIST",
    (True, True, True, True, True): "OPEN_PALM",
    (False, True, False, False, False): "INDEX_ONLY",
    (False, True, True, False, False): "PEACE",
    (True, False, False, False, False): "THUMB_ONLY",
}


@dataclass(frozen=True)
class FingerPattern:
    """Five physical states ordered thumb/index/middle/ring/pinky.

    Unknown/unreliable finger states use None and NEVER imply a click,
    scroll or movement grant. The ONLY consumer in G12 is an overlay.
    """
    states: tuple[bool | None, bool | None, bool | None,
                  bool | None, bool | None]
    label: str
    count: int | None

    def preview_text(self) -> str:
        codes = "".join(
            "1" if bit is True else "0" if bit is False else "?"
            for bit in self.states)
        return "T I M R P: " + " ".join(codes)


UNKNOWN = FingerPattern(UNKNOWN_STATES, "UNSURE", None)


def classify_fingers(hand: Sequence[NormalizedPoint]) -> FingerPattern:
    """Pure read-only inference from ONE existing 21-point Tasks hand.

    No dependence on handedness sign (the video frame is mirrored by Satou);
    palm-axis geometry is invariant to simple 2D hand rotations. Occlusions,
    foreshortening and side-on hands remain uncertain.
    """
    if not isinstance(hand, (list, tuple)) or len(hand) != 21:
        return UNKNOWN
    for p in hand:
        if not isinstance(p, NormalizedPoint):
            return UNKNOWN
        if not (type(p.x) in (int, float) and type(p.y) in (int, float)
                and math.isfinite(p.x) and math.isfinite(p.y)
                and 0 <= p.x <= 1 and 0 <= p.y <= 1):
            return UNKNOWN

    wrist, middle_mcp = hand[0], hand[9]
    axis_x, axis_y = middle_mcp.x - wrist.x, middle_mcp.y - wrist.y
    span = math.hypot(axis_x, axis_y)
    if span < 0.07:
        return UNKNOWN
    unit_x, unit_y = axis_x / span, axis_y / span

    result: list[bool | None] = []
    # The thumb bends sideways. CVZone applies separate thumb logic; here
    # we infer its outward direction from thumb MCP (2) vs index MCP (5),
    # not a hard-coded right/left x-axis or an unreliable mirrored label.
    side_x = hand[2].x - hand[5].x
    side_y = hand[2].y - hand[5].y
    side_len = math.hypot(side_x, side_y)
    thumb_base = math.hypot(
        hand[3].x - hand[2].x, hand[3].y - hand[2].y)
    # G12.1: the original CVZone-style sideways projection often landed
    # in the gray band for a thumb pointing diagonally/up rather than
    # straight outward: ?0000 / ?1111 on the owner's real camera.
    # A second, rotation/mirror-independent cue compares fingertip reach
    # away from the index MCP to the thumb IP (joint 3). Both are scaled
    # by the same palm geometry; a genuinely occluded tip stays unknown.
    if side_len < 0.16 * span or thumb_base < 0.08 * span:
        result.append(None)
    else:
        thumb_dx = hand[4].x - hand[3].x
        thumb_dy = hand[4].y - hand[3].y
        lateral = ((thumb_dx * side_x + thumb_dy * side_y)
                   / side_len / span)
        reach_gain = (
            math.hypot(hand[4].x - hand[5].x,
                       hand[4].y - hand[5].y)
            - math.hypot(hand[3].x - hand[5].x,
                         hand[3].y - hand[5].y)
        ) / span
        extension = (math.hypot(
            hand[4].x - hand[2].x,
            hand[4].y - hand[2].y) / thumb_base)

        # G12.2: when the thumb folds DOWN / ACROSS the palm, its IP-to-tip
        # segment may still be long and far from the index MCP. That made
        # the G12.1 "strong reach" rule incorrectly report 1. Verify that
        # the thumb TIP is within the wrist-to-knuckle palm region and that
        # its distal segment points towards the wrist instead of away.
        # All measurements are normalized by palm span and invariant to
        # mirroring / 2D rotation (no guessed handedness or raw pixels).
        tip_from_wrist_x = hand[4].x - wrist.x
        tip_from_wrist_y = hand[4].y - wrist.y
        palm_depth = ((tip_from_wrist_x * unit_x
                       + tip_from_wrist_y * unit_y) / span)
        palm_side = abs(
            tip_from_wrist_x * unit_y - tip_from_wrist_y * unit_x
        ) / span
        distal_up = ((thumb_dx * unit_x + thumb_dy * unit_y) / span)
        folded_onto_palm = (
            0.08 <= palm_depth <= 0.78
            and palm_side <= 0.75
            and distal_up <= -0.05
        )

        # G12.3 calibration: the thumb may be visibly spread without
        # reaching the old "1.55x" extension threshold. Near-contact with
        # ANY index landmark (MCP/PIP/DIP/TIP) must still read as folded.
        # These cues are ratios to palm span, never absolute screen pixels;
        # classify only a single observed hand and NEVER issue OS input.
        closest_index = min(
            math.hypot(hand[4].x - hand[i].x,
                       hand[4].y - hand[i].y) / span
            for i in (5, 6, 7, 8))
        spread_from_index_base = math.hypot(
            hand[4].x - hand[5].x,
            hand[4].y - hand[5].y) / span
        thumb_joint_visible = math.hypot(
            thumb_dx, thumb_dy) >= 0.08 * span

        # Priority matters: explicit contact + palm fold override reach.
        # Do not conflate "partly open" with "touching the index".
        if folded_onto_palm:
            result.append(False)
        elif thumb_joint_visible and closest_index <= 0.16:
            result.append(False)
        elif extension >= 1.55 and reach_gain >= 0.08:
            result.append(True)
        elif extension <= 1.35 and reach_gain <= -0.08:
            result.append(False)
        elif lateral >= 0.12 and reach_gain >= -0.10:
            result.append(True)
        elif lateral <= -0.08 and reach_gain <= 0.08:
            result.append(False)
        elif (thumb_joint_visible and extension >= 1.12
              and spread_from_index_base >= 0.58
              and distal_up >= -0.14
              and reach_gain >= -0.02):
            # Mildly splayed thumb: count as 1 without insisting that it
            # be stretched as wide as the owner's G12.2 behavior.
            result.append(True)
        else:
            result.append(None)

    # For an upright palm, projection to palm axis equals the CVZone
    # tip-y < PIP-y rule. This adaptation also handles rotated hands.
    for tip_id, pip_id in LONG_FINGER_TIP_PIP:
        tip, pip = hand[tip_id], hand[pip_id]
        projection = ((tip.x - pip.x) * unit_x
                      + (tip.y - pip.y) * unit_y)
        if projection >= 0.10 * span:
            result.append(True)
        elif projection <= -0.06 * span:
            result.append(False)
        else:
            result.append(None)

    states = tuple(result)
    if any(bit is None for bit in states):
        return FingerPattern(states, "UNSURE", None)
    total = sum(bool(bit) for bit in states)
    return FingerPattern(states, _LABELS.get(states, "OTHER"), total)
