"""Small local task status, not an action target or persistent memory."""
from __future__ import annotations
import time

LABELS={"agent_desktop_registered_launch":"Membuka aplikasi dan memeriksa kesiapan",
        "agent_desktop_registered_window":"Mengatur jendela",
        "agent_desktop_browser_navigate":"Mengirim navigasi browser"}
PLAN="agent_desktop_task_plan"
TTL=90.0
QUERY=frozenset(("apa hasil tugas terakhir","hasil tugas terakhir","status tugas terakhir"))
STOP=frozenset(("hentikan tugas","batalkan tugas","stop tugas","stop task"))


def is_query(text):
    return type(text) is str and text.strip().casefold().rstrip(".!?") in QUERY


def is_stop(text):
    return type(text) is str and text.strip().casefold().rstrip(".!") in STOP


def progress_message(index,total,tool):
    if type(index) is int and type(total) is int and 1<=index<=total<=4 and tool in LABELS:
        return f"Langkah {index}/{total} · {LABELS[tool]}..."
    return None


def remember(engine,tool,data,*,intent=None):
    if tool!=PLAN:
        return
    from satou.tools.capri_local_tool_consent_h36c7b import safe_result,granted
    checked=safe_result(tool,data)
    if checked is None or not granted(engine.settings,tool):
        return
    reason=checked["reason"]
    status=("Tugas terakhir selesai dan semua langkah terverifikasi." if checked["ok"] and reason=="verified" else
            "Tugas terakhir mengirim langkah terakhir; hasil akhir belum terverifikasi." if checked["ok"] and reason=="unverified" else
            "Tugas terakhir tidak selesai. Rincian langkah ada di chat sebelumnya.")
    # Only a completed task's requested final target/action. Do not infer
    # current foreground, retain search terms, raw owner text or paths.
    if checked["ok"] and getattr(intent,"tool_id",None)==PLAN:
        from satou.tools.ciae_task_plan import compile_plan
        from satou.tools.ciae_action_registry import signature
        plan=compile_plan(intent.args[0])
        if plan is not None:
            final=signature(plan)[-1]
            if final["action"]=="navigate":
                status+=" Permintaan terakhir: "+final["site"]+" melalui "+final["browser"]+"."
            else:
                action={"launch":"buka","focus":"fokus","minimize":"minimize",
                        "maximize":"maximize","restore":"restore"}[final["action"]]
                status+=" Permintaan terakhir: "+action+" "+final["app"]+"."
    engine._ciae_last_task=(engine.settings,getattr(engine,"_visual_feed",None),time.monotonic()+TTL,status)


def last_answer(engine):
    from satou.tools.capri_local_tool_consent_h36c7b import granted
    saved=getattr(engine,"_ciae_last_task",None)
    if (type(saved) is tuple and len(saved)==4 and saved[0] is engine.settings
            and saved[1] is getattr(engine,"_visual_feed",None)
            and saved[2]>time.monotonic() and granted(engine.settings,PLAN)):
        return saved[3]
    engine._ciae_last_task=None
    return "Aku belum punya hasil tugas terakhir yang masih tersedia di sesi ini."
