"""Owner-managed launch list. Local data only, never a model tool schema."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path, PureWindowsPath
import re
import sys
from urllib.parse import urlsplit

from satou.tools.ciae_application_preview_h41 import normalize_name
from satou.tools.ciae_app_approval_h41 import _EXCLUDED
from satou.tools.ciae_browser_receipt_h41 import fingerprint
from satou.tools.ciae_browser_delivery_h41 import Delivery, _allowed

FILENAME="capri-launch-list.json"
LIMIT=128
MAX_BYTES=256*1024
# These ordinary Windows desktop apps are eligible for explicit owner registration.
# Their executable path and SHA-256 identity are still validated and consent-bound.
# Keep shell surfaces and system-management tools reserved.
COMMON_WINDOWS_APPS=frozenset({"notepad","calculator","paint","mspaint"})
RESERVED=(_EXCLUDED | {"youtube","yotube","google","browser","file explorer","action center","start menu"}) - COMMON_WINDOWS_APPS


@dataclass(frozen=True)
class Entry:
    name: str
    kind: str
    target: str
    digest: str
    windowTarget: str = ""
    windowDigest: str = ""


def validated(row):
    if type(row) is not dict or set(row) not in ({"name","kind","target","digest"},{"name","kind","target","digest","windowTarget","windowDigest"}) or any(type(v) is not str for v in row.values()):
        raise ValueError("entry_shape")
    name,kind,target,digest=(row[k] for k in ("name","kind","target","digest"))
    if (not re.fullmatch(r"[a-z0-9][a-z0-9 _-]{0,79}",name)
            or normalize_name(name)!=name or name in RESERVED
            or re.search(r"\b(dan|atau|lalu|kemudian|jika|kalau|setelah|sebelum|jangan|batal|di|lewat|melalui|dengan|itu|ini)\b",name)):
        raise ValueError("name")
    if not 1<=len(target)<=2048 or not target.isascii() or any(ord(c)<32 or ord(c)==127 for c in target):
        raise ValueError("target")
    if kind=="app":
        p=PureWindowsPath(target)
        if (name in {"firefox","chrome","msedge"} and normalize_name(p.stem)!=name):
            raise ValueError("browser_identity")
        if (len(target)>1024 or not p.is_absolute() or not re.fullmatch(r"[A-Za-z]:",p.drive)
                or ".." in p.parts or p.suffix.casefold()!=".exe" or ":" in target[2:]
                or any(c in target for c in '"<>|?*%') or normalize_name(p.stem) in _EXCLUDED
                or not re.fullmatch(r"h41-explicit-v1:[0-9a-f]{64}",digest)):
            raise ValueError("app_path")
    elif kind=="url":
        if name in {"firefox","chrome","msedge"}:
            raise ValueError("browser_alias")
        u=urlsplit(target)
        if (u.scheme!="https" or not u.hostname or u.username is not None or u.password is not None
                or "\\" in target or any(c.isspace() for c in target) or digest!=""):
            raise ValueError("url")
        _=u.port
    else:
        raise ValueError("kind")
    window_target=row.get("windowTarget","")
    window_digest=row.get("windowDigest","")
    if window_target or window_digest:
        if kind!="app" or not window_target or not window_digest:
            raise ValueError("window_target")
        # Reuse all existing executable validation, including protected names.
        validated({"name":name,"kind":"app","target":window_target,"digest":window_digest})
        if PureWindowsPath(window_target).name.casefold()!=PureWindowsPath(target).name.casefold():
            raise ValueError("window_basename")
    return Entry(name,kind,target,digest,window_target,window_digest)


def read_list(root):
    """None only if absent (legacy migration); invalid existing file denies all."""
    path=Path(root)/"data"/FILENAME
    try:
        if path.is_symlink() or path.parent.is_symlink() or getattr(path.parent,"is_junction",lambda:False)():
            return ()
        if not path.exists():
            return None
        if not path.is_file() or path.stat().st_size>MAX_BYTES:
            return ()
        with path.open("rb") as stream:
            raw=stream.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:
            return ()
        def unique(pairs):
            out={}
            for key,value in pairs:
                if key in out:
                    raise ValueError("duplicate")
                out[key]=value
            return out
        rows=json.loads(raw.decode("utf-8"),object_pairs_hook=unique)
        if type(rows) is not list or len(rows)>LIMIT:
            return ()
        entries=tuple(validated(row) for row in rows)
        return entries if len({e.name for e in entries})==len(entries) else ()
    except (OSError,ValueError,TypeError,UnicodeError):
        return ()


def snapshot(root):
    return read_list(root)


def select(settings,name,*,root):
    live=read_list(root)
    start=getattr(settings,"capri_launch_list",None)
    if live is None or type(start) is not tuple:
        return None
    return next((e for e in live if e.name==name and e in start),None)


def active(settings,root):
    """A new list takes precedence, even if empty or malformed."""
    return getattr(settings,"capri_launch_list",None) is not None or read_list(root) is not None


def execute_entry(entry,*,authorize,identity=fingerprint,platform=None,lock=None,launch=None,open_url=None,observe_authorize=None,observe=None,window_identity=None,planned=False):
    if (sys.platform if platform is None else platform)!="win32":
        return Delivery("unsupported_platform","Fitur ini hanya tersedia di Windows.")
    if type(planned) is not bool or type(entry) is not Entry or not _allowed(authorize):
        return Delivery("denied","Izin shortcut belum aktif.")
    try:
        if validated(vars(entry))!=entry:
            raise ValueError("entry")
    except (ValueError,TypeError):
        return Delivery("invalid_destination","Shortcut tidak valid.")
    def locked():
        if not _allowed(authorize):
            return Delivery("denied","Izin shortcut dicabut.")
        if entry.kind=="app":
            try:
                first=identity(entry.target)
                if not first or first[0]!=entry.digest or identity(entry.target)!=first:
                    raise ValueError("identity")
            except (OSError,ValueError,TypeError,IndexError):
                return Delivery("identity_mismatch","File aplikasi berubah. Setujui ulang di PC Control.")
        if not _allowed(authorize):
            return Delivery("denied","Izin shortcut dicabut.")
        # Existing discovery consent is required for optional observation.
        # Launch authorization remains independent and is checked on each poll.
        observing=entry.kind=="app" and observe_authorize is not None
        def may_observe():
            return _allowed(authorize) and _allowed(observe_authorize)
        observation_path=entry.windowTarget or entry.target
        runtime_first=None
        runtime_identity=window_identity
        if observing and may_observe() and entry.windowTarget:
            if runtime_identity is None:
                from satou.tools.ciae_registered_window import window_fingerprint
                runtime_identity=window_fingerprint
            try:
                runtime_first=runtime_identity(observation_path)
                if not runtime_first or runtime_first[0]!=entry.windowDigest:
                    raise ValueError("window_identity")
            except (OSError,ValueError,TypeError,IndexError):
                observing=False  # explicit launch still allowed; no runtime observation
        def runtime_unchanged():
            if not entry.windowTarget:
                return True
            try:
                return runtime_first is not None and runtime_identity(observation_path)==runtime_first
            except (OSError,ValueError,TypeError,IndexError):
                return False
        if planned and (not observing or not may_observe()):
            return Delivery("readiness_unavailable","Izin atau identitas untuk pemeriksaan kesiapan aplikasi belum tersedia.")
        def ready_result():
            from satou.tools.ciae_launch_readiness import wait_ready
            status=wait_ready(observation_path,authorize=may_observe)
            print("[CIAE-READY] result="+status)
            if status=="ready" and runtime_unchanged() and may_observe():
                try:
                    if identity(entry.target)==first and may_observe():
                        return True
                except (OSError,ValueError,TypeError,IndexError):
                    pass
            return False
        if observing:
            from satou.tools.ciae_window_observation import observed,wait_for_window,window_exists
            probe=window_exists if observe is None else observe
            existing=observed(observation_path,authorize=may_observe,observe=probe)
            if planned and existing is None:
                return Delivery("readiness_unavailable","Belum dapat memeriksa jendela sebelum peluncuran.")
            if existing is True:
                if not _allowed(authorize):
                    return Delivery("denied","Izin shortcut dicabut.")
                if may_observe() and runtime_unchanged() and may_observe():
                    if planned and not ready_result():
                        return Delivery("readiness_unavailable","Jendela sudah ada, tetapi belum siap atau tidak unik. Tidak dibuka ulang.")
                    return Delivery("already_open_verified","Jendela aplikasi sudah terdeteksi; tidak dibuka ulang.")
        if not _allowed(authorize):
            return Delivery("denied","Izin shortcut dicabut.")
        if planned and not may_observe():
            return Delivery("denied","Izin pemeriksaan kesiapan dicabut.")
        if observing and may_observe():
            # Observation can take time. Recheck identity before dispatch.
            try:
                if identity(entry.target)!=first:
                    raise ValueError("identity")
            except (OSError,ValueError,TypeError,IndexError):
                return Delivery("identity_mismatch","File aplikasi berubah. Setujui ulang di PC Control.")
        if not _allowed(authorize) or (planned and not may_observe()):
            return Delivery("denied","Izin shortcut dicabut.")
        try:
            if entry.kind=="app":
                if launch is None:
                    from satou.tools.ciae_app_approval_h41 import _launch
                    _launch(entry.target)
                else:
                    launch(entry.target)
            else:
                if open_url is None:
                    from satou.tools.ciae_browser_delivery_h41 import _default_open
                    _default_open(entry.target)
                else:
                    open_url(entry.target)
        except (OSError,ValueError):
            return Delivery("delivery_uncertain","Perintah mungkin terkirim. Periksa sebelum mengulang.")
        if not _allowed(authorize):
            return Delivery("cancelled_after_dispatch","Izin dicabut setelah perintah dikirim.")
        if observing and may_observe():
            verified=ready_result() if planned else wait_for_window(observation_path,authorize=may_observe,observe=probe)
            if not _allowed(authorize):
                return Delivery("cancelled_after_dispatch","Izin dicabut setelah perintah dikirim.")
            if verified is True and may_observe() and runtime_unchanged() and may_observe():
                return Delivery("window_verified","Jendela aplikasi terdeteksi setelah permintaan buka.")
        return Delivery("delivered_unverified", "Link sudah dikirim ke browser. Halaman belum kucek." if entry.kind=="url" else "Perintah sudah dikirim. Hasilnya belum kucek.")
    from satou.control.desktop_input_lock_g7 import InputLockDenied,run_with_input_lock
    try:
        outcome=(run_with_input_lock if lock is None else lock)(locked)
    except InputLockDenied:
        return Delivery("desktop_busy","Desktop sedang digunakan.")
    except Exception:
        return Delivery("delivery_uncertain","Status perintah belum pasti. Jangan ulang otomatis.")
    return outcome if type(outcome) is Delivery else Delivery("desktop_busy","Desktop sedang digunakan.")
