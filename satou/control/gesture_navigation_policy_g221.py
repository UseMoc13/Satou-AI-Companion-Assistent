"""C16-G22.1: pure, fail-closed navigation target and XBUTTON policy.

No OS input, window access, camera, network, keyboard, file I/O, or cloud.
A trusted native adapter must gather current foreground HWND, hovered-root
HWND, executable basename and HWND class immediately before sending an
XBUTTON pair. This module only validates those values.
"""
from __future__ import annotations

from types import MappingProxyType


# These are exact Windows process *basenames* and top-level window classes.
# The pair must match, and the cursor must be above the SAME foreground
# top-level HWND. This is an accidental-target guard, not an OS security
# boundary against same-named executables.
_NAV_WINDOWS = MappingProxyType({
    "chrome.exe": frozenset(("Chrome_WidgetWin_1",)),
    "msedge.exe": frozenset(("Chrome_WidgetWin_1",)),
    "firefox.exe": frozenset(("MozillaWindowClass",)),
    "explorer.exe": frozenset(("CabinetWClass", "ExploreWClass")),
})

# Win32 MOUSEEVENTF_XDOWN / XUP with 16-bit XBUTTON id as DWORD mouseData.
_XBUTTON_BY_ACTION = MappingProxyType({
    "backward": 0x0001,  # XBUTTON1 / Back
    "forward": 0x0002,   # XBUTTON2 / Forward
})


def navigation_xbutton(action: str) -> int | None:
    """Fixed enum only, never user-provided native flags."""
    return _XBUTTON_BY_ACTION.get(action) if type(action) is str else None


def trusted_navigation_context(process: str, window_class: str,
                               foreground_hwnd: int,
                               hovered_root_hwnd: int) -> bool:
    """Reject unknown process, unknown/popup HWND, desktop/taskbar and others."""
    if (type(process) is not str or type(window_class) is not str
            or type(foreground_hwnd) is not int
            or type(hovered_root_hwnd) is not int
            or foreground_hwnd <= 0
            or foreground_hwnd != hovered_root_hwnd):
        return False
    # Exact process/class pair; no substring suffix or wildcard matching.
    classes = _NAV_WINDOWS.get(process.lower())
    return classes is not None and window_class in classes
