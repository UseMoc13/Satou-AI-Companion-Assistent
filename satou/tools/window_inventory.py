"""S9.3-A: opt-in Windows window metadata without screenshots or network.

Called only after explicit terminal approval. Window titles are hidden by
default; outputs are not persisted or forwarded to an AI model.
"""
from __future__ import annotations

from dataclasses import dataclass
import ntpath
import sys


class WindowInventoryError(RuntimeError):
    """Windows metadata inspection unavailable."""


@dataclass(frozen=True)
class WindowEntry:
    process: str
    focused: bool
    minimized: bool
    title_present: bool
    title: str | None = None


def enumerate_desktop_windows(*, enabled: bool, include_titles: bool = False,
                              max_windows: int = 40) -> list[WindowEntry]:
    """Read likely top-level application windows, never screen pixels.

    May include another desktop's windows. Never interpret a process name as
    evidence that particular application content is visible on the screen.
    """
    if not enabled:
        raise WindowInventoryError("Pemeriksaan jendela nonaktif (SATOU_WINDOW_INSPECTION_ENABLED=false).")
    if sys.platform != "win32":
        raise WindowInventoryError("Pemeriksaan jendela hanya tersedia di Windows.")
    if not 1 <= max_windows <= 80:
        raise ValueError("Batas jendela harus 1..80.")

    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.IsIconic.restype = wintypes.BOOL
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetWindowRect.restype = wintypes.BOOL
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.GetForegroundWindow.argtypes = []
    user32.GetForegroundWindow.restype = wintypes.HWND
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)
    ]
    kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL

    foreground = user32.GetForegroundWindow()
    result: list[WindowEntry] = []
    process_cache: dict[int, str] = {}
    errors: list[Exception] = []

    def process_name(pid: int) -> str:
        if pid in process_cache:
            return process_cache[pid]
        name = "unknown (access restricted)"
        handle = kernel32.OpenProcess(0x1000, False, pid)
        if handle:
            try:
                path_buffer = ctypes.create_unicode_buffer(1024)
                size = wintypes.DWORD(len(path_buffer))
                if kernel32.QueryFullProcessImageNameW(handle, 0, path_buffer, ctypes.byref(size)):
                    name = ntpath.basename(path_buffer.value) or name
            finally:
                kernel32.CloseHandle(handle)
        process_cache[pid] = name
        return name

    @callback_type
    def callback(hwnd, _):
        try:
            if not user32.IsWindowVisible(hwnd):
                return True
            if user32.GetWindowTextLengthW(hwnd) <= 0:
                return True
            rect = wintypes.RECT()
            if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return True
            if rect.right - rect.left < 60 or rect.bottom - rect.top < 40:
                return True
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == 0:
                return True
            title = None
            if include_titles:
                buf = ctypes.create_unicode_buffer(201)
                user32.GetWindowTextW(hwnd, buf, len(buf))
                title = " ".join(buf.value.split())[:200] or None
            result.append(WindowEntry(
                process=process_name(pid.value),
                focused=hwnd == foreground,
                minimized=bool(user32.IsIconic(hwnd)),
                title_present=True,
                title=title,
            ))
            return len(result) < max_windows
        except Exception as exc:
            errors.append(exc)
            return False

    user32.EnumWindows(callback, 0)
    if errors:
        raise WindowInventoryError("Windows API gagal membaca daftar jendela.") from errors[0]
    return result


def format_window_report(entries: list[WindowEntry], *, include_titles: bool = False) -> list[str]:
    """Do not reveal window titles unless explicit opt-in was granted."""
    result = []
    for entry in entries[:80]:
        flags = []
        if entry.focused:
            flags.append("foreground")
        if entry.minimized:
            flags.append("minimized")
        state = ", ".join(flags) if flags else "window"
        line = f"{entry.process[:100]} [{state}]"
        if include_titles and entry.title:
            line += f" | title: {entry.title[:200]}"
        result.append(line)
    return result
