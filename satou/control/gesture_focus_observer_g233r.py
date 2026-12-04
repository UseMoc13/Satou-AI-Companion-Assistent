"""G23.3r: focus observations are NOT pointer takeover commands.

Only use this read-only primitive to decide whether an optional fixed
diagnostic should be published. It never authorizes, pauses, cancels, or
restarts a camera or mouse input session.
"""


def foreground_changed(previous, current):
    if type(previous) is not int or type(current) is not int:
        return False
    if previous <= 0 or current <= 0:
        return False
    return previous != current
