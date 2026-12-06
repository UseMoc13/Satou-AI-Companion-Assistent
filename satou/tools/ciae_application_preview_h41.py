"""H41 local app discovery and browser URL planning primitives, no launch.

Registry App Paths are candidates, not an exhaustive installed-app inventory
and not a source of executable authority. No shell, no navigation or process.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import PureWindowsPath
import os
import re
import sys
from urllib.parse import urlencode

_ALIAS = {
    "kalkulator":"calculator","calc":"calculator","calculatorapp":"calculator","mspaint":"paint",
    "mozilla firefox":"firefox","google chrome":"chrome","microsoft edge":"msedge",
    "edge":"msedge","file explorer":"explorer","windows explorer":"explorer",
}
_BROWSER = frozenset({"default","firefox","chrome","msedge"})


def normalize_name(value):
    if type(value) is not str or not 1 <= len(value) <= 100:
        raise ValueError("bad_name")
    name=value.casefold().strip()
    if name.endswith(".exe"):
        name=name[:-4]
    if not re.fullmatch(r"[a-z0-9][a-z0-9 ._-]{0,79}",name):
        raise ValueError("bad_name")
    return _ALIAS.get(name,name)


@dataclass(frozen=True)
class AppCandidate:
    name: str
    executable: str
    source: str


def app_candidate(name, executable, source):
    """Validate registry value syntax only; do not treat it as trusted code."""
    canonical=normalize_name(name)
    if (type(executable) is not str or not 4 <= len(executable) <= 1024
            or any(ord(c)<32 for c in executable)
            or any(c in executable for c in '"<>|?*%')):
        raise ValueError("bad_path")
    p=PureWindowsPath(executable)
    if (not p.is_absolute() or not re.fullmatch(r"[A-Za-z]:",p.drive)
            or ".." in p.parts or p.suffix.casefold()!=".exe"
            or ":" in str(p)[2:] or source not in {"hkcu_app_paths","hklm_app_paths"}):
        raise ValueError("bad_path")
    if normalize_name(p.stem)!=canonical:
        raise ValueError("name_mismatch")
    return AppCandidate(canonical,str(p),source)


def discover_app_paths():
    """Read Windows App Paths only. Returns bounded local data, never launches."""
    if sys.platform!="win32":
        return ()
    import winreg
    keyname=r"Software\Microsoft\Windows\CurrentVersion\App Paths"
    rows={}
    for hive,source in ((winreg.HKEY_CURRENT_USER,"hkcu_app_paths"),
                        (winreg.HKEY_LOCAL_MACHINE,"hklm_app_paths")):
        for view in (winreg.KEY_WOW64_64KEY,winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(hive,keyname,0,winreg.KEY_READ|view) as root:
                    for i in range(512):
                        try:
                            name=winreg.EnumKey(root,i)
                        except OSError:
                            break
                        try:
                            with winreg.OpenKey(root,name,0,winreg.KEY_READ|view) as sub:
                                executable,kind=winreg.QueryValueEx(sub,None)
                            if kind!=winreg.REG_SZ:
                                continue
                            row=app_candidate(name,executable,source)
                            if os.path.isfile(row.executable):
                                rows[(row.name,row.executable.casefold())]=row
                        except (OSError,ValueError):
                            continue
            except OSError:
                continue
    return tuple(sorted(rows.values(),key=lambda r:(r.name,r.executable.casefold())))


def resolve_app(name,candidates):
    """Exact canonical match only; ambiguous and missing remain explicit."""
    canonical=normalize_name(name)
    matches={}
    for row in candidates:
        if type(row) is not AppCandidate:
            raise ValueError("invalid_inventory")
        checked=app_candidate(row.name,row.executable,row.source)
        if checked.name==canonical:
            matches[checked.executable.casefold()]=checked
    if len(matches)!=1:
        return ("ambiguous" if matches else "missing"),None
    return "candidate",next(iter(matches.values()))


@dataclass(frozen=True)
class BrowserPlan:
    browser: str
    site: str
    query: str | None = None


def url_for(plan):
    """Only fixed HTTPS site URLs; query is encoded data, never executable."""
    if type(plan) is not BrowserPlan or plan.browser not in _BROWSER:
        raise ValueError("bad_plan")
    if plan.site not in {"youtube","google"}:
        raise ValueError("bad_site")
    if plan.query is None:
        return "https://www.youtube.com/" if plan.site=="youtube" else "https://www.google.com/"
    if (type(plan.query) is not str or not 1 <= len(plan.query.strip()) <= 300
            or len(plan.query)>300 or any(ord(c)<32 or ord(c)==127 for c in plan.query)):
        raise ValueError("bad_query")
    if plan.site=="youtube":
        return "https://www.youtube.com/results?"+urlencode({"search_query":plan.query})
    return "https://www.google.com/search?"+urlencode({"q":plan.query})


def preview_browser(text):
    """Small deterministic H41 proposal baseline; not the final intent engine."""
    if type(text) is not str or not 4<=len(text)<=500 or any(ord(c)<32 or ord(c)==127 for c in text):
        return None
    t=text.strip()
    if t.endswith("?"):
        return None  # a question is not authorization for navigation
    if t.endswith((".", "!")):
        t=t[:-1]
    for prefix in ("capri, ","tolong ","coba "):
        if t.casefold().startswith(prefix):
            t=t[len(prefix):]
    # A single URL dispatch satisfies explicit browser + homepage together.
    combined=re.fullmatch(r"buka (mozilla firefox|google chrome|microsoft edge|firefox|chrome|edge|msedge|browser),?\s+(?:lalu|kemudian)\s+buka (youtube|yotube|google)",t,re.I)
    if combined:
        b,s=combined[1].casefold(),combined[2].casefold()
        return BrowserPlan("default" if b=="browser" else normalize_name(b),"youtube" if s=="yotube" else s)
    if re.search(r"\b(jangan|batal|kalau|jika|setelah|lalu|kemudian)\b",t,re.I):
        return None
    browser=r"(mozilla firefox|google chrome|microsoft edge|firefox|chrome|edge|msedge|browser)"
    site=r"(youtube|yotube|google)"
    # Explicit browser followed by one search request; no multi-step planner.
    m=re.fullmatch(r"buka "+browser+r",\s*cari (.+?) di "+site,t,re.I)
    if m:
        b,q,s=m[1].casefold(),m[2],m[3].casefold()
        plan=BrowserPlan("default" if b=="browser" else normalize_name(b),
                         "youtube" if s=="yotube" else s,q)
        try:
            url_for(plan)
        except ValueError:
            return None
        return plan
    m=re.fullmatch(r"buka "+browser+r",\s*cari "+site,t,re.I)
    if m:
        b,s=m[1],m[2]
        return BrowserPlan("default" if b.casefold()=="browser" else normalize_name(b),
                           "youtube" if s.casefold()=="yotube" else s.casefold())
    m=re.fullmatch(r"(?:buka|bukain|jalankan) (?:beranda )?"+site+r"(?:-?ku)?(?: (?:di|lewat|melalui) "+browser+r")?",t,re.I)
    if m:
        s,b=m[1].casefold(),(m[2] or "browser").casefold()
        return BrowserPlan("default" if b=="browser" else normalize_name(b),
                           "youtube" if s=="yotube" else s)
    # Site-first wording is explicit; no need to infer an active browser.
    m=re.fullmatch(r"di "+site+r",?\s+cari (.+?)(?: (?:di|lewat|melalui) "+browser+r")?",t,re.I)
    if m:
        s,q,b=m[1].casefold(),m[2],(m[3] or "browser").casefold()
        plan=BrowserPlan("default" if b=="browser" else normalize_name(b),
                         "youtube" if s=="yotube" else s,q)
        try:
            url_for(plan)
        except ValueError:
            return None
        return plan
    m=re.fullmatch(r"cari (.+?) di "+site+r"(?: (?:di|lewat|melalui) "+browser+r")?",t,re.I)
    if m:
        q,s,b=m[1],m[2].casefold(),(m[3] or "browser").casefold()
        plan=BrowserPlan("default" if b=="browser" else normalize_name(b),
                         "youtube" if s=="yotube" else s,q)
        try:
            url_for(plan)
        except ValueError:
            return None
        return plan
    return None
