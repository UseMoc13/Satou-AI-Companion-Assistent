"""S9 v1.9: opt-in monitor geometry; strict physical-pixel coordinate boundaries.

No screen contents are accessed here. Windows provides Win32 virtual-desktop
coordinates. All rectangles are half-open (left, top, right, bottom).
The caller must obtain fresh consent before inspecting a display.
"""
from __future__ import annotations

from dataclasses import dataclass


class MonitorGeometryError(RuntimeError):
    """Monitor location or pixel mapping cannot be trusted."""


@dataclass(frozen=True)
class MonitorRect:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top

    @property
    def bounds(self) -> tuple[int, int, int, int]:
        return self.left, self.top, self.right, self.bottom


def validate_monitor_rect(rect: tuple[int, int, int, int]) -> MonitorRect:
    if (not isinstance(rect, (tuple, list)) or len(rect) != 4
            or any(type(n) is not int for n in rect)):
        raise MonitorGeometryError("Koordinat monitor tidak valid.")
    monitor = MonitorRect(*rect)
    if not (64 <= monitor.width <= 10000 and 48 <= monitor.height <= 10000
            and monitor.width * monitor.height <= 20_000_000):
        raise MonitorGeometryError("Ukuran monitor tidak aman untuk pencarian.")
    return monitor


def clipped_window_region(
    window: tuple[int, int, int, int], monitor: MonitorRect,
) -> tuple[int, int, int, int]:
    """Intersection in GLOBAL virtual-desktop coordinates, never full screen."""
    if (not isinstance(window, (tuple, list)) or len(window) != 4
            or any(type(n) is not int for n in window)):
        raise MonitorGeometryError("Koordinat jendela tidak valid.")
    l, t, r, b = window
    if r <= l or b <= t:
        raise MonitorGeometryError("Batas jendela tidak valid.")
    box = (max(l, monitor.left), max(t, monitor.top),
           min(r, monitor.right), min(b, monitor.bottom))
    if box[2] - box[0] < 64 or box[3] - box[1] < 48:
        raise MonitorGeometryError("Jendela tidak cukup terlihat di monitor target.")
    return box


def to_image_box(
    global_rect: tuple[int, int, int, int], monitor: MonitorRect,
) -> tuple[int, int, int, int]:
    """Convert a global virtual-desktop rectangle to monitor-image pixels."""
    l, t, r, b = global_rect
    if not (monitor.left <= l < r <= monitor.right
            and monitor.top <= t < b <= monitor.bottom):
        raise MonitorGeometryError("Area berada di luar monitor target.")
    return (l - monitor.left, t - monitor.top,
            r - monitor.left, b - monitor.top)


def validate_captured_pixels(image, monitor: MonitorRect) -> None:
    """Reject DPI-virtualized / incorrectly scaled Pillow screenshot geometry.

    There is deliberately no guessed scale factor: Windows DPI virtualization
    can make mixed-DPI coordinates ambiguous. A mismatch fails closed.
    """
    if image.width != monitor.width or image.height != monitor.height:
        raise MonitorGeometryError(
            "Ukuran screenshot tidak cocok dengan koordinat monitor; "
            "periksa DPI/scaling Windows."
        )


def monitor_for_window(root_handle: int) -> MonitorRect:
    """Get physical Win32 monitor bounds from the selected, pinned HWND.

    MonitorFromWindow selects the monitor with the largest window overlap.
    Does not list window titles, enumerate windows, or change DPI awareness.
    """
    if type(root_handle) is not int or root_handle <= 0:
        raise MonitorGeometryError("Handle jendela tidak valid.")
    import ctypes
    from ctypes import wintypes

    class RECT(ctypes.Structure):
        _fields_ = [
            ("left", wintypes.LONG), ("top", wintypes.LONG),
            ("right", wintypes.LONG), ("bottom", wintypes.LONG),
        ]

    class MONITORINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", RECT),
            ("rcWork", RECT),
            ("dwFlags", wintypes.DWORD),
        ]

    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.IsWindow.argtypes = [wintypes.HWND]
        user32.IsWindow.restype = wintypes.BOOL
        user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        user32.MonitorFromWindow.restype = wintypes.HANDLE
        user32.GetMonitorInfoW.argtypes = [
            wintypes.HANDLE, ctypes.POINTER(MONITORINFO)
        ]
        user32.GetMonitorInfoW.restype = wintypes.BOOL
        if not user32.IsWindow(root_handle):
            raise MonitorGeometryError("Jendela target sudah tidak tersedia.")
        hmonitor = user32.MonitorFromWindow(root_handle, 2)
        if not hmonitor:
            raise MonitorGeometryError("Monitor target tidak ditemukan.")
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if not user32.GetMonitorInfoW(hmonitor, ctypes.byref(info)):
            raise MonitorGeometryError("Geometri monitor tidak tersedia.")
        bounds = info.rcMonitor
        return validate_monitor_rect((
            int(bounds.left), int(bounds.top),
            int(bounds.right), int(bounds.bottom),
        ))
    except (OSError, AttributeError) as exc:
        raise MonitorGeometryError(
            "Windows monitor API tidak tersedia."
        ) from exc
