"""Registered application window control. Explicit owner requests only."""
from __future__ import annotations
from dataclasses import dataclass
import ntpath
import re
import sys
import time

from satou.tools.ciae_browser_delivery_h41 import Delivery, _allowed
from satou.tools.ciae_browser_receipt_h41 import fingerprint
from satou.tools.ciae_registered_launch import launch_target
from satou.tools.ciae_launch_list import select, RESERVED

VERSION="ciae-window-v1"
OPS={"fokus ke":"focus","fokus":"focus","fokuskan ke":"focus","fokuskan":"focus","alihkan fokus ke":"focus",
     "minimize":"minimize","kecilkan":"minimize","perkecil":"minimize","maximize":"maximize","besarkan":"maximize","perbesar":"maximize",
     "restore":"restore","pulihkan":"restore","kembalikan":"restore"}


def parse(text):
    if type(text) is not str or not text.isascii() or not 4<=len(text)<=150:
        return None
    if any(ord(c)<32 or ord(c)==127 for c in text):
        return None
    verbs="|".join(sorted(OPS,key=len,reverse=True))
    m=re.fullmatch(r"(?:capri,? )?(?:tolong |coba )?("+verbs+r") (?:jendela )?([A-Za-z0-9][A-Za-z0-9 _-]{0,79})[.!]?",text.strip(),re.I)
    if not m:
        return None
    name=launch_target("Buka "+m[2])
    # Common Windows apps are allowed only when separately owner-registered
    # in the validated Generic Launch list; protected system targets remain denied.
    if name is None or name in RESERVED:
        return None
    return OPS[m[1].casefold()],name


@dataclass(frozen=True)
class Window:
    handle: int
    pid: int
    created: int


class Win32:
    """Local, bounded top-level window identity; no titles or content."""
    def __init__(self,path):
        import ctypes as c
        from ctypes import wintypes as w
        self.c,self.w=c,w
        self.target=ntpath.normcase(ntpath.normpath(path))
        self.u=c.WinDLL("user32",use_last_error=True)
        self.k=c.WinDLL("kernel32",use_last_error=True)
        self.callback=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
        for obj,name,args,ret in (
            (self.u,"EnumWindows",[self.callback,w.LPARAM],w.BOOL),
            (self.u,"IsWindowVisible",[w.HWND],w.BOOL),
            (self.u,"GetWindow",[w.HWND,w.UINT],w.HWND),
            (self.u,"GetWindowThreadProcessId",[w.HWND,c.POINTER(w.DWORD)],w.DWORD),
            (self.u,"IsIconic",[w.HWND],w.BOOL),
            (self.u,"IsZoomed",[w.HWND],w.BOOL),
            (self.u,"IsWindowEnabled",[w.HWND],w.BOOL),
            (self.u,"IsHungAppWindow",[w.HWND],w.BOOL),
            (self.u,"GetForegroundWindow",[],w.HWND),
            (self.u,"SetForegroundWindow",[w.HWND],w.BOOL),
            (self.u,"ShowWindowAsync",[w.HWND,c.c_int],w.BOOL),
            (self.k,"OpenProcess",[w.DWORD,w.BOOL,w.DWORD],w.HANDLE),
            (self.k,"QueryFullProcessImageNameW",[w.HANDLE,w.DWORD,w.LPWSTR,c.POINTER(w.DWORD)],w.BOOL),
            (self.k,"GetProcessTimes",[w.HANDLE,*([c.POINTER(w.FILETIME)]*4)],w.BOOL),
            (self.k,"CloseHandle",[w.HANDLE],w.BOOL)):
            fn=getattr(obj,name)
            fn.argtypes=args
            fn.restype=ret

    def identify(self,hwnd):
        c,w,u,k=self.c,self.w,self.u,self.k
        if not hwnd or not u.IsWindowVisible(hwnd) or u.GetWindow(hwnd,4):
            return None
        pid=w.DWORD()
        if not u.GetWindowThreadProcessId(hwnd,c.byref(pid)) or not pid.value:
            return None
        h=k.OpenProcess(0x1000,False,pid.value)
        if not h:
            return None
        try:
            buf=c.create_unicode_buffer(32768)
            size=w.DWORD(len(buf))
            if not k.QueryFullProcessImageNameW(h,0,buf,c.byref(size)) or ntpath.normcase(ntpath.normpath(buf.value))!=self.target:
                return None
            times=[w.FILETIME() for _ in range(4)]
            if not k.GetProcessTimes(h,*(c.byref(t) for t in times)):
                return None
            again=w.DWORD()
            if not u.GetWindowThreadProcessId(hwnd,c.byref(again)) or again.value!=pid.value or not u.IsWindowVisible(hwnd) or u.GetWindow(hwnd,4):
                return None
            created=(times[0].dwHighDateTime<<32)|times[0].dwLowDateTime
            return Window(int(hwnd),pid.value,created)
        finally:
            k.CloseHandle(h)

    def windows(self):
        rows=[]
        count=0
        @self.callback
        def visit(hwnd,_):
            nonlocal count
            count+=1
            if count>512:
                return False
            try:
                row=self.identify(hwnd)
                if row is not None:
                    rows.append(row)
                return True
            except Exception:
                return False
        if not self.u.EnumWindows(visit,0):
            return None
        return tuple(rows)

    def ready(self,row):
        return (self.identify(row.handle)==row and bool(self.u.IsWindowEnabled(row.handle))
                and not bool(self.u.IsHungAppWindow(row.handle)))

    def state(self,row,op):
        if self.identify(row.handle)!=row:
            return None
        u=self.u
        if op=="focus":
            return u.GetForegroundWindow()==row.handle and not bool(u.IsIconic(row.handle))
        if op=="minimize":
            return bool(u.IsIconic(row.handle))
        if op=="maximize":
            return bool(u.IsZoomed(row.handle)) and not bool(u.IsIconic(row.handle))
        if op=="restore":
            return not u.IsIconic(row.handle) and not u.IsZoomed(row.handle)
        if op=="unminimize":
            return not u.IsIconic(row.handle)
        return None

    def send(self,row,op):
        # No focus bypass, simulated keyboard, forced process termination.
        if self.identify(row.handle)!=row:
            return False
        if op=="focus":
            if self.u.IsIconic(row.handle):
                return False  # explicit restore is a separate action
            return bool(self.u.SetForegroundWindow(row.handle))
        return bool(self.u.ShowWindowAsync(row.handle,{"minimize":6,"maximize":3,"restore":9}[op]))


MESSAGES={"focus":"Jendela aplikasi sudah menjadi fokus.",
          "minimize":"Jendela aplikasi sudah diminimize.",
          "maximize":"Jendela aplikasi sudah dimaximize.",
          "restore":"Jendela aplikasi sudah kembali ke ukuran normal.",
          "unminimize":"Jendela aplikasi sudah dipulihkan dari minimize."}


def window_fingerprint(path):
    return fingerprint(path,max_bytes=512*1024*1024)


def execute(settings,text,*,root,authorize,identity=window_fingerprint,native=Win32,
            platform=None,lock=None,sleep=time.sleep):
    parsed=parse(text)
    if parsed is None:
        return Delivery("invalid_request","Perintah jendela belum jelas.")
    if (sys.platform if platform is None else platform)!="win32":
        return Delivery("unsupported_platform","Fitur ini hanya tersedia di Windows.")
    op,name=parsed
    if not _allowed(authorize):
        return Delivery("cancelled","Izin kontrol jendela belum aktif.")
    entry=select(settings,name,root=root)
    if entry is None or entry.kind!="app":
        return Delivery("unsupported_target","Aplikasi belum disetujui dalam daftar Generic Launch.")
    target=entry.windowTarget or entry.target
    digest=entry.windowDigest or entry.digest
    def allowed():
        return _allowed(authorize) and select(settings,name,root=root)==entry
    def run():
        if not allowed():
            return Delivery("cancelled","Izin kontrol jendela dicabut.")
        try:
            first=identity(target)
            if not first or first[0]!=digest:
                return Delivery("unsupported_target","Identitas aplikasi berubah. Setujui ulang di PC Control.")
            if not allowed():
                return Delivery("cancelled","Izin kontrol jendela dicabut.")
            api=native(target)
            rows=api.windows()
            if rows is None:
                return Delivery("incomplete","Daftar jendela belum dapat diperiksa.")
            if len(rows)!=1:
                return Delivery("ambiguous" if rows else "missing","Jendelanya tidak unik. Sisakan satu jendela." if rows else "Jendela aplikasi belum ditemukan. Periksa path proses jendela di Generic Launch.")
            row=rows[0]
            if not allowed() or identity(target)!=first or api.windows()!=(row,):
                return Delivery("cancelled","Izin atau identitas jendela berubah. Tidak ada tindakan.")
            # Restoring a minimized maximized window may correctly restore
            # its previous maximized state rather than normal size.
            check_op="unminimize" if op=="restore" and api.state(row,"minimize") is True else op
            state=api.state(row,check_op)
            if state is None:
                return Delivery("missing","Jendela aplikasi berubah sebelum tindakan.")
            if not allowed():
                return Delivery("cancelled","Izin kontrol jendela dicabut.")
            if state is True:
                return Delivery("verified",MESSAGES[check_op])
            sent=api.send(row,op)
            if not allowed():
                return Delivery("cancelled","Izin dicabut setelah tindakan mungkin terkirim.")
            if sent is not True:
                return Delivery("execution_failed","Windows menolak perpindahan fokus atau jendelanya masih diminimize. Klik jendela atau pulihkan dahulu." if op=="focus" else "Windows belum menerima tindakan. Periksa jendelanya.")
            for attempt in range(9):
                if not allowed():
                    return Delivery("cancelled","Izin dicabut setelah tindakan terkirim.")
                state=api.state(row,check_op)
                if not allowed():
                    return Delivery("cancelled","Izin dicabut setelah tindakan terkirim.")
                if state is True:
                    return Delivery("verified",MESSAGES[check_op])
                if state is None or attempt==8:
                    break
                sleep(0.125)
            return Delivery("unverified","Perintah jendela sudah dikirim.")
        except (OSError,ValueError,TypeError,AttributeError,RuntimeError,IndexError):
            return Delivery("execution_failed","Status tindakan jendela belum pasti. Periksa sebelum mengulang.")
    from satou.control.desktop_input_lock_g7 import InputLockDenied,run_with_input_lock
    try:
        outcome=(run_with_input_lock if lock is None else lock)(run)
    except InputLockDenied:
        return Delivery("desktop_input_busy","Desktop sedang digunakan.")
    except Exception:
        return Delivery("execution_failed","Status tindakan jendela belum pasti.")
    return outcome if type(outcome) is Delivery else Delivery("desktop_input_busy","Desktop sedang digunakan.")
