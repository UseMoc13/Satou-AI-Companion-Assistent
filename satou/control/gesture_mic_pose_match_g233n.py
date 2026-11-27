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
