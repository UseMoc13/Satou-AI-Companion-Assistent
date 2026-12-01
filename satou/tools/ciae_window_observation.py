"""CIAE-08: local, target-only top-level Windows window observation.

Never reads window titles, UI elements, screenshots or process command lines.
The exact approved executable path is the only target. A matching visible
window is evidence of window existence, not foreground, readiness or content.
"""
from __future__ import annotations

import ntpath
import sys
import time

from satou.tools.ciae_browser_delivery_h41 import _allowed

MAX_WINDOWS=512
WAIT_SECONDS=3.0
POLL_SECONDS=0.25


def window_exists(path):
    """True for a visible top-level window with exact executable path.

    False means no matching window found among accessible processes in this
    bounded pass (inaccessible processes may be skipped). None means unsupported
    or an aborted observation. No HWND/PID/path leaves this helper.
    """
    if sys.platform!="win32" or type(path) is not str or not ntpath.isabs(path):
        return None
    import ctypes as c
    from ctypes import wintypes as w
    try:
        user=c.WinDLL("user32",use_last_error=True)
        kernel=c.WinDLL("kernel32",use_last_error=True)
        callback_type=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
        user.EnumWindows.argtypes=[callback_type,w.LPARAM]
        user.EnumWindows.restype=w.BOOL
        user.IsWindowVisible.argtypes=[w.HWND]
        user.IsWindowVisible.restype=w.BOOL
        user.GetWindowThreadProcessId.argtypes=[w.HWND,c.POINTER(w.DWORD)]
        user.GetWindowThreadProcessId.restype=w.DWORD
        kernel.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD]
        kernel.OpenProcess.restype=w.HANDLE
        kernel.QueryFullProcessImageNameW.argtypes=[w.HANDLE,w.DWORD,w.LPWSTR,c.POINTER(w.DWORD)]
        kernel.QueryFullProcessImageNameW.restype=w.BOOL
        kernel.CloseHandle.argtypes=[w.HANDLE]
        kernel.CloseHandle.restype=w.BOOL
        target=ntpath.normcase(ntpath.normpath(path))
        found=False
        count=0
        incomplete=False
        cache={}

        @callback_type
        def visit(hwnd,_):
            nonlocal found,count,incomplete
            count+=1
            if count>MAX_WINDOWS:
                incomplete=True
                return False
            try:
                if not user.IsWindowVisible(hwnd):
                    return True
                pid=w.DWORD()
                if not user.GetWindowThreadProcessId(hwnd,c.byref(pid)) or not pid.value:
                    return True
                if pid.value not in cache:
                    handle=kernel.OpenProcess(0x1000,False,pid.value)
                    if not handle:
                        cache[pid.value]=False
                        incomplete=True
                    else:
                        try:
                            buf=c.create_unicode_buffer(32768)
                            size=w.DWORD(len(buf))
                            queried=kernel.QueryFullProcessImageNameW(handle,0,buf,c.byref(size))
                            if not queried:
                                incomplete=True
                            cache[pid.value]=bool(queried and ntpath.normcase(ntpath.normpath(buf.value))==target)
                        finally:
                            kernel.CloseHandle(handle)
                if cache[pid.value]:
                    # Recheck ownership before considering this window evidence.
                    now=w.DWORD()
                    if (user.GetWindowThreadProcessId(hwnd,c.byref(now)) and now.value==pid.value
                            and user.IsWindowVisible(hwnd)):
                        found=True
                        return False
                return True
            except Exception:
                incomplete=True
                return False
        completed=user.EnumWindows(visit,0)
        return True if found else None if not completed else False
    except (OSError,ValueError,AttributeError,TypeError):
        return None


def observed(path,*,authorize,observe=window_exists):
    if not _allowed(authorize):
        return None
    try:
        result=observe(path)
        return result if type(result) is bool and _allowed(authorize) else None
    except Exception:
        return None


def wait_for_window(path,*,authorize,observe=window_exists,clock=time.monotonic,sleep=time.sleep):
    """Bounded observation only; never repeat a launch on timeout."""
    deadline=clock()+WAIT_SECONDS
    for attempt in range(13):
        if not _allowed(authorize):
            return None
        result=observed(path,authorize=authorize,observe=observe)
        if result is True or result is None:
            return result
        remaining=deadline-clock()
        if remaining<=0 or attempt==12:
            break
        sleep(min(POLL_SECONDS,remaining))
    return False
