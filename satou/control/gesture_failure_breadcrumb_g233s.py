"""G23.3s bounded native camera failure classifier.

Only constant phase/category strings leave the camera subprocess.
No dynamic exception messages, stack traces, paths or window metadata.
"""
PHASES = frozenset({
    "preparing", "landmarker", "camera_open", "owner_loop",
    "prearm", "inference", "input_gate", "preview"
})
KINDS = frozenset({"permission", "io", "value", "runtime", "other"})


def failure_breadcrumb(phase, error):
    if type(phase) is not str or phase not in PHASES:
        phase = "preparing"
    kind = (
        "permission" if isinstance(error, PermissionError) else
        "io" if isinstance(error, OSError) else
        "value" if isinstance(error, (ValueError, TypeError)) else
        "runtime" if isinstance(error, RuntimeError) else "other"
    )
    return "[C16-G23S] failure phase=" + phase + " kind=" + kind
