"""CIAE bounded task planner. Trusted owner text only; no model or OS calls in parsing."""
from __future__ import annotations
from dataclasses import dataclass
import re
import time

from satou.tools.agent_desktop_suite_catalog_h36 import (
    BROWSER_TOOL, REGISTERED_LAUNCH_TOOL, REGISTERED_WINDOW_TOOL, Intent, request,
)
from satou.tools.ciae_registered_launch import launch_target
from satou.tools.ciae_registered_window import parse as window_parse
from satou.tools.ciae_application_preview_h41 import preview_browser, BrowserPlan
from satou.tools.ciae_working_context import Context, followup
from satou.tools.ciae_launch_list import select

TOOL="agent_desktop_task_plan"
VERSION="ciae-plan-v1"
MAX_STEPS=4
MAX_SECONDS=45
BROWSERS=frozenset({"firefox","chrome","msedge"})
GUARD=re.compile(r"\b(jangan|jgn|tidak|tak|batal|urungkan|kalau|jika|bila|seandainya|andaikan|sebelum|setelah|atau|mungkin|seharusnya|misalnya|contoh|bagaimana)\b",re.I)
SEPARATOR=re.compile(r",?\s+(?:lalu|kemudian|terus)\s+|,\s+(?=(?:buka|bukain|jalankan|fokus|fokuskan|alihkan|minimize|kecilkan|perkecil|maximize|besarkan|perbesar|restore|pulihkan|kembalikan|cari)\b)",re.I)
CANONICAL={"focus":"Fokus ke","minimize":"Minimize","maximize":"Maximize","restore":"Restore"}


@dataclass(frozen=True)
class Plan:
    steps: tuple[Intent,...]


def compile_plan(text):
    """All-or-nothing compilation of explicit clauses, with plan-local references.

    No prior conversation/window guess. Only registered app launch/window and
    final browser navigation. A browser delivery is not a verified page.
    """
    if type(text) is not str or not 8<=len(text)<=700 or any(ord(c)<32 or ord(c)==127 for c in text):
        return None
    if any(c in text for c in ('?','"',"'","“","”","‘","’",";","(",")")) or GUARD.search(text):
        return None
    t=re.sub(r"^(?:capri,? )?(?:tolong )?", "",text.strip(),flags=re.I)
    parts=SEPARATOR.split(t)
    if not 2<=len(parts)<=MAX_STEPS:
        return None
    steps=[]
    last_app=None
    for index,part in enumerate(parts):
        part=part.strip().rstrip(".!")
        # A final homepage + explicit search can be one navigation, rather
        # than claiming the homepage loaded and then sending a second request.
        combined=re.fullmatch(r"buka (youtube|google) dan cari (.+)",part,re.I)
        if combined:
            part=f"Cari {combined[2]} di {combined[1]}"
        browser=preview_browser(part)
        if browser is not None:
            if index!=len(parts)-1:
                return None
            if re.search(r"\b(dan|klik|putar|kirim|hapus|unduh|download|login|submit)\b",browser.query or "",re.I):
                return None
            if browser.browser=="default" and last_app in BROWSERS and not re.search(r"\bbrowser\b",part,re.I):
                inherited=followup(part,Context(last_app,None,0))
                if inherited is None:
                    return None
                steps.append(inherited)
            else:
                steps.append(request(BROWSER_TOOL,part))
            continue
        # Explicit in-plan reference: never infer an app from desktop focus.
        ref=re.fullmatch(r"(.+?) (?:jendela\s*nya|jindala\s*nya|aplikasi\s*nya)",part,re.I)
        if ref:
            if last_app is None:
                return None
            part=ref[1]+" "+last_app
        window=window_parse(part)
        if window:
            op,name=window
            steps.append(request(REGISTERED_WINDOW_TOOL,CANONICAL[op]+" "+name))
            last_app=name
            continue
        name=launch_target(part)
        if name is None:
            return None
        # No legacy slot or built-in fallback inside this new plan.
        steps.append(request(REGISTERED_LAUNCH_TOOL,"Buka "+name))
        last_app=name
    if len(set(steps))!=len(steps):
        return None
    return Plan(tuple(steps))


def clarify_unparsed(text):
    """Recognize unsupported compound commands without granting execution."""
    if type(text) is not str or not 8<=len(text)<=700 or any(ord(c)<32 or ord(c)==127 for c in text):
        return None
    if not SEPARATOR.search(text) or not re.match(r"^(?:capri,? )?(?:tolong |coba )?(?:buka|bukain|jalankan|minimize|maximize|restore|kecilkan|perkecil|besarkan|perbesar|fokus|fokuskan|pulihkan|kembalikan)\s+",text.strip(),re.I):
        return None
    if compile_plan(text) is None:
        return "Aku belum memahami seluruh urutannya. Periksa nama aplikasi dan langkahnya; belum ada tindakan."
    return None


def classify_plan(text):
    plan=compile_plan(text)
    return request(TOOL,text) if plan else None


def preflight(settings,plan,*,root,permission):
    """Check all current approvals before first dispatch; no OS or network."""
    if type(plan) is not Plan or not 2<=len(plan.steps)<=MAX_STEPS:
        return False
    from satou.tools.capri_local_tool_consent_h36c7b import group_granted
    from satou.tools.ciae_browser_receipt_h41 import persisted_receipt
    from satou.tools.agent_desktop_suite_adapter_h36 import validate_intent
    for index,step in enumerate(plan.steps):
        if type(step) is not Intent or step.tool_id not in (REGISTERED_LAUNCH_TOOL,REGISTERED_WINDOW_TOOL,BROWSER_TOOL):
            return False
        if not validate_intent(step) or permission(step) is not True:
            return False
        if step.tool_id==BROWSER_TOOL:
            browser=preview_browser(step.args[0])
            if index!=len(plan.steps)-1 or browser is None:
                return False
            if browser.browser!="default" and persisted_receipt(settings,browser.browser,root=root) is None:
                return False
        else:
            if step.tool_id==REGISTERED_LAUNCH_TOOL and index<len(plan.steps)-1 and not group_granted(settings,"discovery",root=root):
                return False
            name=launch_target(step.args[0]) if step.tool_id==REGISTERED_LAUNCH_TOOL else window_parse(step.args[0])[1]
            entry=select(settings,name,root=root)
            if entry is None or entry.kind!="app":
                return False
    return True


def run(settings,text,*,root,authorize,cancelled,permission,dispatch,check,clock=time.monotonic,progress=None):
    """Dispatch through the existing gateway, never via direct native calls.

    Stop on any nonverified intermediate result. One final response, no retry.
    """
    def result(ok,reason,message):
        return {"ok":ok,"reason":reason,"message":message}
    plan=compile_plan(text)
    if plan is None:
        return result(False,"invalid_request","Urutan belum dapat dipahami secara utuh.")
    deadline=clock()+MAX_SECONDS
    def stopped():
        return cancelled() or clock()>=deadline or authorize() is not True
    def denied():
        return stopped() or not preflight(settings,plan,root=root,permission=permission)
    if denied():
        return result(False,"cancelled","Izin atau target salah satu langkah belum siap. Belum ada tindakan.")
    total=len(plan.steps)
    verified=0
    for index,step in enumerate(plan.steps,1):
        if denied():
            return result(False,"cancelled",f"Urutan dihentikan sebelum langkah {index}/{total}. Terverifikasi: {verified}.")
        if callable(progress):
            try:
                progress(index,total,step.tool_id)
            except Exception:
                pass  # display cannot grant or block a desktop action
        if denied():
            return result(False,"cancelled",f"Urutan dihentikan sebelum langkah {index}/{total}. Terverifikasi: {verified}.")
        try:
            started=clock()
            data=check(step.tool_id,dispatch(step,denied))
            print(f"[CIAE-PLAN] step={index}/{total}; tool={step.tool_id}; result={data['reason'] if data else 'invalid'}; ms={(clock()-started)*1000:.0f}")
        except (PermissionError,ValueError,TypeError,RuntimeError,OSError):
            data=None
        if stopped():
            return result(False,"cancelled",f"Urutan dihentikan pada langkah {index}/{total}. Terverifikasi: {verified}.")
        if data is None or not data["ok"]:
            detail= data["message"][:350] if data else "Hasil langkah tidak tersedia."
            return result(False,"execution_failed",f"Urutan berhenti pada langkah {index}/{total}. Terverifikasi: {verified}. {detail}")
        if data["reason"]!="verified":
            if index==total and data["reason"]=="unverified":
                return result(True,"unverified",f"{verified} langkah terverifikasi. Perintah terakhir sudah dikirim.")
            detail="Jendela belum siap dalam batas pemeriksaan." if step.tool_id==REGISTERED_LAUNCH_TOOL else "Keadaan akhir belum terverifikasi."
            return result(False,"execution_failed",f"Langkah {index}/{total}: {detail} Langkah berikutnya tidak dijalankan.")
        verified+=1
    return result(True,"verified",f"Semua {total} langkah sudah terverifikasi.")
