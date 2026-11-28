"""G23.3z: bounded, local-only, read-only handoff cause diagnostics.

Called ONLY by an already-approved native gesture session on genuine
handoff events. Never issues OS input; exports no pointer coordinates,
window/process identity, screen content, camera frames or audio.
"""
from __future__ import annotations

import math

_ALLOWED_CAUSES = frozenset((
    "physical_button", "pointer_displacement", "output_rejected",
    "output_constrained", "gate_handoff",
))
_ALLOWED_CLIP = frozenset(("free", "limited", "unknown"))


def readback_relation(cursor, expected) -> str:
    """Compare with the existing 6px gate limit; never return coordinates."""
    if (type(expected) is not tuple or len(expected) != 2 or
            any(type(n) is not int for n in expected)):
        return "unknown"
    try:
        observed = cursor.position()
        if (type(observed) is not tuple or len(observed) != 2 or
                any(type(n) is not int for n in observed)):
            return "unknown"
        return ("match" if math.hypot(
            observed[0] - expected[0], observed[1] - expected[1]) <= 6.0
            else "diverged")
    except (OSError, TypeError, ValueError, AttributeError):
        return "unknown"


def safe_clip_state(cursor) -> str:
    """Cursor may support an OS read-only diagnostic. No control grants."""
    try:
        method = getattr(cursor, "clip_state", None)
        state = method() if callable(method) else "unknown"
        return state if type(state) is str and state in _ALLOWED_CLIP else "unknown"
    except (OSError, TypeError, ValueError, AttributeError):
        return "unknown"


def handoff_pulse(reason, cursor, expected=None) -> str:
    # The process owner never forwards arbitrary reason values or raw data.
    kind = reason if type(reason) is str and reason in _ALLOWED_CAUSES else "gate_handoff"
    clip = safe_clip_state(cursor)
    relation = readback_relation(cursor, expected)
    return (f"[C16-G23Z] reason={kind} clip={clip} "
            f"readback={relation}")
