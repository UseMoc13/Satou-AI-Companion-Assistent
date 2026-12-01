"""CIAE-04 bounded working context, not a claim about active OS state.

Only last accepted local delivery is remembered; no page text, search query,
profile, credentials or memory database. No background observation.
"""
from __future__ import annotations
from dataclasses import dataclass
import re
import time

from satou.tools.ciae_application_preview_h41 import BrowserPlan, preview_browser, url_for, normalize_name
from satou.tools.agent_desktop_suite_catalog_h36 import BROWSER_TOOL, REGISTERED_LAUNCH_TOOL, request
from satou.tools.ciae_registered_launch import launch_target

KEY="SATOU_CAPRI_CONTEXT_ROUTE"
VERSION="ciae-context-v1"
TTL=90.0
BROWSERS={"firefox","chrome","msedge","default"}


@dataclass(frozen=True)
class Context:
    browser: str
    site: str | None
    expires: float


def context_enabled(settings, *, root):
    from satou.tools.capri_local_tool_consent_h36c7b import live_preferences, mode, granted
    if getattr(settings,"capri_context_route","off")!=VERSION:
        return False
    live=live_preferences(root)
    return bool(live and live.get(KEY)==VERSION and mode(settings,root=root)=="auto"
                and granted(settings,BROWSER_TOOL,root=root))


def remember(engine,intent,data,*,now=None):
    """Remember only successful dispatch, not assumed visible content."""
    from satou.settings import ROOT
    from satou.tools.capri_local_tool_consent_h36c7b import safe_result
    engine._ciae_context=None
    if intent is None or not context_enabled(engine.settings,root=ROOT):
        return
    checked=safe_result(intent.tool_id,data)
    if checked is None or not checked["ok"] or checked["reason"] not in ("verified","unverified"):
        return
    # A completed task may remember only its final delivered browser action.
    from satou.tools.agent_desktop_suite_catalog_h36 import TASK_PLAN_TOOL
    if intent.tool_id==TASK_PLAN_TOOL:
        from satou.tools.ciae_task_plan import compile_plan
        task=compile_plan(intent.args[0])
        if task is None or task.steps[-1].tool_id!=BROWSER_TOOL:
            return
        intent=task.steps[-1]
    plan=preview_browser(intent.args[0]) if intent.tool_id==BROWSER_TOOL else None
    if plan is not None:
        browser,site=plan.browser,plan.site
    elif intent.tool_id==REGISTERED_LAUNCH_TOOL:
        browser,site=launch_target(intent.args[0]),None
        if browser not in BROWSERS-{"default"}:
            return
    else:
        return
    print("[CIAE-CONTEXT] remembered browser="+browser+"; site="+str(site))
    engine._ciae_context=(engine.settings,engine._visual_feed,
                         Context(browser,site,(time.monotonic() if now is None else now)+TTL))


def current(engine, *, now=None):
    from satou.settings import ROOT
    saved=getattr(engine,"_ciae_context",None)
    if saved is None:
        return None
    reason=None
    if type(saved) is not tuple or len(saved)!=3 or type(saved[2]) is not Context:
        reason="invalid"
    elif saved[0] is not engine.settings or saved[1] is not getattr(engine,"_visual_feed",None):
        reason="session_changed"
    elif saved[2].expires <= (time.monotonic() if now is None else now):
        reason="expired"
    elif not context_enabled(engine.settings,root=ROOT):
        reason="permission_changed"
    if reason is not None:
        engine._ciae_context=None
        # Only fixed diagnostics, never original request, paths or queries.
        print("[CIAE-CONTEXT] cleared reason="+reason)
        return None
    return saved[2]


def followup(text, context):
    """Create one canonical local browser request from explicit user wording.

    Never infer a site without a prior site or use context to choose an element.
    Return None for unsupported requests, conditions, questions and ambiguity.
    """
    if type(context) is not Context or context.browser not in BROWSERS or context.site not in (None,"youtube","google"):
        return None
    if type(text) is not str or not 4<=len(text)<=500 or any(ord(c)<32 or ord(c)==127 for c in text):
        return None
    t=text.strip()
    if t.endswith("?"):
        return None
    if t.endswith((".","!")):
        t=t[:-1]
    for prefix in ("capri, ","tolong ","coba "):
        if t.casefold().startswith(prefix):
            t=t[len(prefix):]
    if re.search(r"\b(jangan|batal|tidak|jgn|kalau|jika|setelah|sebelum|lalu|kemudian|dan klik|dan kirim|dan hapus)\b",t,re.I):
        return None
    explicit=preview_browser(text)
    # Inherit the last requested browser only if no browser is stated.
    if explicit is not None:
        if explicit.browser!="default" or context.browser=="default" or re.search(r"\bbrowser\b",t,re.I):
            return None
        plan=BrowserPlan(context.browser,explicit.site,explicit.query)
    else:
        if context.site is None:
            return None
        match=re.fullmatch(r"(?:cari|pencarian) (.+?)(?: (?:lewat|melalui|di) (mozilla firefox|google chrome|microsoft edge|firefox|chrome|edge|msedge|browser))?",t,re.I)
        if not match:
            return None
        query=match[1]
        # Do not reinterpret another explicit but unsupported destination.
        if re.search(r"\b(?:di|lewat|melalui|pada)\b",query,re.I):
            return None
        browser=normalize_name(match[2]) if match[2] else context.browser
        if browser=="browser":
            browser="default"
        plan=BrowserPlan(browser,context.site,query)
    try:
        url_for(plan)
    except ValueError:
        return None
    browser="browser" if plan.browser=="default" else "edge" if plan.browser=="msedge" else plan.browser
    canonical=(f"Buka {plan.site} di {browser}" if plan.query is None
               else f"Cari {plan.query} di {plan.site} di {browser}")
    # Reuse the exact existing parser, not a raw model/tool argument.
    return request(BROWSER_TOOL,canonical) if preview_browser(canonical)==plan else None


def clarification(text):
    """Do not let an unresolved browser search become a fictional cloud action."""
    if type(text) is not str or len(text)>500:
        return None
    t=text.strip().casefold()
    if re.match(r"^setelah (youtube|google),?\s+coba\s+['\"“‘]",t):
        return "Maksudmu mau langsung mencari di situs itu? Beri perintah pencariannya tanpa kutipan."
    if re.fullmatch(r"(?:capri, )?(?:tolong |coba )?(?:cari|pencarian) (?:lagu|musik) .{1,300}[.!]?",t) or re.fullmatch(r"(?:tolong |coba )?(?:cari|pencarian) .{1,300} (?:melalui|lewat|di) (?:firefox|chrome|edge|mozilla firefox|google chrome|microsoft edge)[.!]?",t):
        if not re.search(r"\b(jangan|tidak|jika|kalau|lalu|kemudian|batal)\b",t):
            return "Mau kucari di YouTube atau Google? Aku belum punya konteks situs yang aktif."
    return None
