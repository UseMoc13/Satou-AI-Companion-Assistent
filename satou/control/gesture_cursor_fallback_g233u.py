"""G23.3u: bounded relative pointer fallback policy.

No OS calls, camera, microphone or user data. This function only checks
whether one trusted, same-session relative mouse movement is small enough.
"""

MAX_FALLBACK_STEP_PX = 64


def bounded_relative_move(current, target, bounds):
    """Return (dx,dy) only for a trusted, on-screen bounded attempt."""
    if (not isinstance(current, tuple) or not isinstance(target, tuple) or
            len(current) != 2 or len(target) != 2 or
            any(type(n) is not int for n in current + target)):
        return None
    if (not isinstance(bounds, tuple) or len(bounds) != 4 or
            any(type(n) is not int for n in bounds)):
        return None
    x, y, w, h = bounds
    if w < 2 or h < 2:
        return None
    for px, py in (current, target):
        if not (x <= px < x + w and y <= py < y + h):
            return None
    dx, dy = target[0] - current[0], target[1] - current[1]
    if (dx == 0 and dy == 0) or (
            abs(dx) > MAX_FALLBACK_STEP_PX or
            abs(dy) > MAX_FALLBACK_STEP_PX):
        return None
    return dx, dy
