"""S9 v1.6: window geometry for explicitly scoped, read-only screenshot OCR.

The caller must already have one fresh uppercase YA. This module only gets
the bounding rectangle of the top-level window beneath the mouse pointer.
No focus, activation, click, keyboard input or text extraction occurs.
"""
from __future__ import annotations

from satou.tools.ui_accessibility import UIAccessibilityError, _cursor_root_handle


class WindowRegionError(RuntimeError):
    """Local window-scoping validation failed; no screenshot should be scanned."""


def window_rect_under_cursor(*, root_handle: int | None = None) -> tuple[int, int, int, int]:
    """Read GetWindowRect of one pinned top-level HWND.

    The original cursor-selected behavior remains for legacy callers.
    Window-scoped unified search explicitly supplies the *same* handle
    to UIA and GetWindowRect, preventing cross-window target drift.
    """
    import ctypes
    from ctypes import wintypes

    class RECT(ctypes.Structure):
        _fields_ = [
            ("left", wintypes.LONG), ("top", wintypes.LONG),
            ("right", wintypes.LONG), ("bottom", wintypes.LONG),
        ]

    try:
        if root_handle is not None and (type(root_handle) is not int or root_handle <= 0):
            raise WindowRegionError("Handle jendela tidak valid.")
        handle = root_handle if root_handle is not None else _cursor_root_handle()
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.IsWindow.argtypes = [wintypes.HWND]
        user32.IsWindow.restype = wintypes.BOOL
        if not user32.IsWindow(handle):
            raise WindowRegionError("Jendela target sudah tidak tersedia.")
        user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(RECT)]
        user32.GetWindowRect.restype = wintypes.BOOL
        rect = RECT()
        if not user32.GetWindowRect(handle, ctypes.byref(rect)):
            raise WindowRegionError("Batas jendela tidak dapat dibaca.")
        return int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)
    except (OSError, UIAccessibilityError) as exc:
        raise WindowRegionError("Jendela di bawah kursor tidak dapat diperiksa.") from exc


def primary_window_region(
    window_rect: tuple[int, int, int, int], width: int, height: int,
) -> tuple[int, int, int, int]:
    """Clip a top-level window to the primary screenshot's coordinates.

    Reject invalid, completely offscreen and tiny windows. Never silently
    switch to full-monitor OCR if the selected window is unavailable.
    """
    if not (
        isinstance(window_rect, (tuple, list)) and len(window_rect) == 4
        and all(isinstance(v, int) and not isinstance(v, bool) for v in window_rect)
    ):
        raise WindowRegionError("Koordinat jendela tidak valid.")
    if not (isinstance(width, int) and isinstance(height, int)
            and 1 <= width <= 10000 and 1 <= height <= 10000
            and width * height <= 20_000_000):
        raise WindowRegionError("Ukuran monitor tidak valid.")
    left, top, right, bottom = window_rect
    if not (right > left and bottom > top):
        raise WindowRegionError("Batas jendela tidak valid.")
    region = (
        max(0, min(width, left)), max(0, min(height, top)),
        max(0, min(width, right)), max(0, min(height, bottom)),
    )
    x0, y0, x1, y1 = region
    if x1 - x0 < 64 or y1 - y0 < 48:
        raise WindowRegionError("Jendela target tidak cukup terlihat di monitor utama.")
    return region


def clip_element_to_region(element, region):
    """Clip an already-read UIA rectangle to the selected screen region."""
    from satou.tools.ui_accessibility import UIElement

    l, t, r, b = element.rectangle
    x0, y0, x1, y1 = region
    box = max(l, x0), max(t, y0), min(r, x1), min(b, y1)
    if box[2] <= box[0] or box[3] <= box[1]:
        return None
    return UIElement(element.role, element.name, box)
