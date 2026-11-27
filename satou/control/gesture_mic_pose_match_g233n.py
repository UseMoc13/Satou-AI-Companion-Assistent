"""G23.3n mic pose resolution independent of pointer thumb deadzone.

Camera input is classified through the same five-finger geometry, but mic
recognition also checks the RAW (pre-deadzone) finger pattern. A mismatch
is accepted only if the tuned result is the exact thumb-folded form of
the requested raw gesture. All other ambiguous/unknown input fails closed.
"""
from __future__ import annotations

# G14's palm deadzone may force the thumb to False for cursor safety.
# These are the ONLY known downstream labels resulting from that single-bit
# modification. Never use arbitrary "near matches".
_THUMB_FOLDED = {
    "thumb_only": "fist",
    "thumb_index": "index_only",
    "thumb_index_middle": "peace",
    "shaka": "pinky_only",
    "ily": "horns",
}


def resolve_mic_pose(selected: str, tuned: str, raw: str) -> str:
    if type(selected) is not str or type(tuned) is not str or type(raw) is not str:
        return "neutral_none"
    if tuned == selected:
        return selected
    if raw == selected and _THUMB_FOLDED.get(selected) == tuned:
        return selected
    # Use the tuned label for diagnostics but not as an authorization.
    return tuned

def strong_shaka_thumb_geometry(hand, raw_pattern) -> bool:
    """Rescue a Shaka with a falsely folded/unknown thumb, not pinky-only.

    Requires exactly three folded middle fingers, extended pinky, a thumb
    pointing OUTWARD from the index knuckle, and a large thumb-tip reach.
    This is local geometry only; no pixels, cameras, OS actions or cloud.
    """
    from satou.control.gesture_finger_states_g12 import FingerPattern
    from satou.control.gesture_palm_deadzone_g141 import palm_geometry
    import math

    if (not isinstance(raw_pattern, FingerPattern) or
            raw_pattern.states[0] not in (False, None) or
            raw_pattern.states[1:] != (False, False, False, True)):
        return False
    geom = palm_geometry(hand)
    if geom is None:
        return False
    _, _, span = geom
    # thumb's outward axis is defined by its MCP relative to index MCP.
    outward_x = hand[2].x - hand[5].x
    outward_y = hand[2].y - hand[5].y
    axis_length = math.hypot(outward_x, outward_y)
    if axis_length < 0.16 * span:
        return False
    distal_x = hand[4].x - hand[3].x
    distal_y = hand[4].y - hand[3].y
    outward_projection = (distal_x * outward_x +
                          distal_y * outward_y) / axis_length / span
    thumb_reach = math.hypot(
        hand[4].x - hand[2].x, hand[4].y - hand[2].y) / span
    index_separation = math.hypot(
        hand[4].x - hand[5].x, hand[4].y - hand[5].y) / span
    # Two independent styles of genuine thumb spread:
    # (1) distal segment points outward; or (2) foreshortened thumb IP
    # still has an unmistakably wide tip compared with its base.
    # Neither accepts an ordinary pinky-only curled thumb.
    distal_spread = (outward_projection >= 0.18 and
                     thumb_reach >= 0.56 and index_separation >= 0.86)
    wide_spread = (index_separation >= 1.32 and
                   thumb_reach >= 0.84 and outward_projection >= 0.04)
    return distal_spread or wide_spread
