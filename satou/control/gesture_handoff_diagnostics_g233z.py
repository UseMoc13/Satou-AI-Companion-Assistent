"""G23.3z: local read-only classifications for cross-app handoff.

No device access, cursor movement, titles, HWNDs or coordinates are emitted.
The Win32 adapter supplies RECT/virtual metrics locally; only a fixed
classification is exported to the trusted Capri parent.
"""
from __future__ import annotations

CAUSES = frozenset((
    "physical_button", "physical_displacement", "button_race",
    "move_denied", "output_constrained", "gate_handoff",
))
CLIP_STATES = frozenset(("full", "restricted", "unknown"))


def classify_clip_rect(clip, desktop) -> str:
    """Return coarse cursor confinement without exposing screen geometry.

    Each input is a (left, top, right, bottom) tuple of built-in ints.
    Unknown/inconsistent Win32 readings must not imply freedom to inject.
    """
    def valid(rect):
        return (type(rect) is tuple and len(rect) == 4 and
                all(type(v) is int and -(2**31) < v < 2**31 for v in rect) and
                rect[0] < rect[2] and rect[1] < rect[3])
    if not valid(clip) or not valid(desktop):
        return "unknown"
    if (clip[0] <= desktop[0] and clip[1] <= desktop[1] and
            clip[2] >= desktop[2] and clip[3] >= desktop[3]):
        return "full"
    return "restricted"


def handoff_pulse(cause, clip, count) -> str | None:
    """Small strictly allowlisted local status, never an instruction."""
    if (type(cause) is not str or cause not in CAUSES or
            type(clip) is not str or clip not in CLIP_STATES or
            type(count) is not int or not 1 <= count <= 999999):
        return None
    return f"[C16-G23Z] cause={cause} clip={clip} count={count}"
