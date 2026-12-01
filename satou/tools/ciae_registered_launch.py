"""CIAE-01 local registered-app launch. No shell, model paths or arguments."""
from __future__ import annotations
import re

from satou.tools.ciae_application_preview_h41 import normalize_name, discover_app_paths, resolve_app
from satou.tools.ciae_app_approval_h41 import _EXCLUDED, issue_approval, launch_approved
from satou.tools.ciae_browser_receipt_h41 import fingerprint
from satou.tools.ciae_browser_delivery_h41 import Delivery

KEY="SATOU_CAPRI_SUITE_APP_LAUNCH"
VERSION="ciae-app-v1"
SLOTS=tuple("SATOU_CAPRI_APP_SLOT_"+str(i) for i in range(1,9))
NAME_PATTERN=r"[a-z0-9][a-z0-9 _-]{0,79}"
RECEIPT_PATTERN=re.compile(VERSION+r":("+NAME_PATTERN+r"):([0-9a-f]{64})")


def parse_slot(value):
    if type(value) is not str:
        return None
    m=RECEIPT_PATTERN.fullmatch(value)
    if not m:
        return None
    name=m[1]
    if normalize_name(name)!=name or name in _EXCLUDED:
        return None
    return name,"h41-explicit-v1:"+m[2]


def valid_slot(value):
    return value=="off" or parse_slot(value) is not None


def launch_target(text):
    """Explicit single application name; no inferred aliases or arguments."""
    if type(text) is not str or not 4<=len(text)<=120 or not text.isascii() or any(ord(c)<32 or ord(c)==127 for c in text):
        return None
    m=re.fullmatch(r"(?:capri,? )?(?:tolong |coba )?(?:buka|bukain|jalankan) (?:aplikasi )?([A-Za-z0-9][A-Za-z0-9 _-]{0,79})[.!]?",text.strip(),re.I)
    if not m:
        return None
    name=m[1].casefold().strip()
    if re.search(r"\b(dan|atau|lalu|kemudian|jika|kalau|setelah|sebelum|jangan|batal|di|lewat|melalui|dengan|itu|ini)\b",name) or re.search(r"\byang\s+(?:tadi|sebelumnya|terakhir|barusan|sedang|aktif)\b",name):
        return None
    try:
        name=normalize_name(name)
    except ValueError:
        return None
    return name if name not in _EXCLUDED and name not in {"youtube","google","yotube","browser"} else None


def selected_slot(settings, name, *, root):
    from satou.tools.capri_local_tool_consent_h36c7b import live_preferences
    live=live_preferences(root)
    if not live:
        return None
    found=[]
    for i,key in enumerate(SLOTS,1):
        value=getattr(settings,"capri_app_slot_"+str(i),"off")
        parsed=parse_slot(value)
        if parsed and parsed[0]==name and live.get(key)==value:
            found.append((key,value,parsed[1]))
    return found[0] if len(found)==1 else None


def execute_registered(settings,text,*,root,authorize,
                       inventory=discover_app_paths,identity=fingerprint,
                       platform=None,lock=None,launch=None,observe_authorize=None,observe=None,planned=False):
    name=launch_target(text)
    if name is None:
        return Delivery("intent_mismatch","Aku belum memahami nama satu aplikasi yang ingin dibuka.")
    if authorize() is not True:
        return Delivery("denied","Izin membuka aplikasi terdaftar belum aktif.")
    from satou.tools.ciae_launch_list import active,select,execute_entry
    if active(settings,root):
        entry=select(settings,name,root=root)
        if entry is None:
            return Delivery("approval_required","Aplikasi atau website itu belum disetujui dalam daftar PC Control. Jika baru ditambahkan, restart Capri.")
        def list_authorize():
            if authorize() is not True or select(settings,name,root=root)!=entry:
                return False
            if entry.kind=="url":
                from satou.tools.capri_local_tool_consent_h36c7b import granted
                from satou.tools.agent_desktop_suite_catalog_h36 import BROWSER_TOOL
                return granted(settings,BROWSER_TOOL,root=root)
            return True
        return execute_entry(entry,authorize=list_authorize,identity=identity,platform=platform,lock=lock,launch=launch,
                             observe_authorize=observe_authorize,observe=observe,planned=planned)
    if planned:
        return Delivery("approval_required","Task Planner memerlukan aplikasi dalam daftar Generic Launch.")
    slot=selected_slot(settings,name,root=root)
    if slot is None:
        return Delivery("approval_required","Aplikasi itu belum memiliki persetujuan di PC Control.")
    def live():
        return authorize() is True and selected_slot(settings,name,root=root)==slot
    try:
        status,row=resolve_app(name,inventory())
        if status!="candidate" or row is None:
            return Delivery("identity_mismatch","Aplikasi tidak ditemukan secara unik. Periksa persetujuannya.")
        def checked(path):
            observed=identity(path)
            if type(observed) is not tuple or not observed or observed[0]!=slot[2]:
                raise ValueError("identity_changed")
            return observed
        receipt=issue_approval(row,scope="registered_launch",confirmed=True,authorize=live,
                               inventory=inventory,identity=checked,platform=platform)
        if receipt is None:
            return Delivery("identity_mismatch","Identitas aplikasi berubah atau belum dapat diperiksa.")
        kwargs={} if launch is None else {"launch":launch}
        return launch_approved(text,receipt=receipt,authorize=live,inventory=inventory,
                               identity=checked,platform=platform,lock=lock,**kwargs)
    except (OSError,ValueError,TypeError,AttributeError):
        return Delivery("identity_unavailable","Identitas aplikasi tidak dapat diperiksa.")
