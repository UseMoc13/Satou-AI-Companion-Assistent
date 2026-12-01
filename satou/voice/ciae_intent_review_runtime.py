"""CIAE Phase 1 final: opt-in local interpreter, preview only.

No dispatch, no cloud, no chat history, no raw model response in GUI.
Explicit known commands always retain the deterministic fast path.
"""
from __future__ import annotations
import re
import threading
import time

KEY="SATOU_CAPRI_INTENT_REVIEW"
VERSION="ciae-review-v1"
TOOL="ciae_intent_review"
PREFIX=re.compile(r"^(?:capri,? )?(?:tolong |coba )?(?:munculin|munculkan|bukain|buka|jalankan|alihkan|pindahin|pindahkan|fokuskan|fokus|bikin|besarkan|perbesar|kecilkan|perkecil|sembunyikan|pulihkan|kembalikan|minimize|maximize|restore)\b",re.I)
BLOCK=re.compile(r"\b(?:kata sandi|password|token|api key|credential|hapus|kirim|install|instal|unduh|download|login|submit)\b|[:\\/@]",re.I)
DESKTOP_HINT=re.compile(r"\b(?:aplikasi|jendela|browser|taskbar|firefox|chrome|edge|msedge|discord|steam|notepad|kalkulator|calculator|paint|youtube|google)\b",re.I)
GUARD=re.compile(r"\b(?:jangan|jgn|tidak|tak|batal|kalau|jika|bila|mungkin|seandainya|atau|nanti|misalnya|contoh|bagaimana|yang tadi|yang itu)\b",re.I)
BUSY="Aku sedang meninjau perintah lain. Belum ada tindakan."
CANCELLED="Peninjauan dibatalkan. Belum ada tindakan."
FAIL="Aku belum bisa memahami perintah itu. Coba sebutkan aplikasi dan tindakannya secara langsung."


def candidate(settings,text):
    return (getattr(settings,"character_id","")=="capri"
            and getattr(settings,"capri_intent_review","off")==VERSION
            and type(text) is str and 4<=len(text)<=700
            and not any(ord(c)<32 or ord(c)==127 for c in text)
            and not any(c in text for c in ('?','"',"'",';','(',')'))
            and not GUARD.search(text) and not BLOCK.search(text)
            and PREFIX.match(text.strip()) is not None and DESKTOP_HINT.search(text) is not None
            and not re.match(r"^(?:capri,? )?(?:tolong |coba )?bikin (?:puisi|cerita|kode|program|gambar|surat|tulisan)\b",text.strip(),re.I))


def enabled(settings,*,root=None):
    from satou.settings import ROOT
    from satou.tools.capri_local_tool_consent_h36c7b import live_preferences,mode,TERMS,VERSION as TERMS_VERSION
    from satou.tools.agent_desktop_readonly_h36 import capri_agent_desktop_enabled
    root=ROOT if root is None else root
    if (getattr(settings,"capri_intent_review","off")!=VERSION or
            mode(settings,root=root) not in ("auto","suggest") or not capri_agent_desktop_enabled(settings)):
        return False
    live=live_preferences(root)
    return bool(live and live.get(KEY)==VERSION and live.get(TERMS)==TERMS_VERSION
                and getattr(settings,"capri_local_tool_terms","")==TERMS_VERSION)


def review_text(settings,text,*,allowed,propose_fn=None,root=None):
    if not candidate(settings,text) or not allowed() or not enabled(settings,root=root):
        return CANCELLED
    from satou.tools.ciae_intent_resolver import review
    if propose_fn is None:
        from satou.providers.ciae_intent_review_pilot import propose
        propose_fn=propose
    try:
        raw=propose_fn(text,opt_in=True,profile="no-think-256",timeout=30)
        if not allowed() or not enabled(settings,root=root):
            return CANCELLED
        verdict=review(text,raw)
        if verdict.command is None:
            return FAIL
        if not allowed() or not enabled(settings,root=root):
            return CANCELLED
        # Only fixed canonical parser output is shown. Never execute it,
        # never reuse a prior confirmation as consent for this new command.
        return ("Maksudmu: "+verdict.command+"? Belum aku jalankan. "
                "Jika sesuai, kirim perintah tersebut.")
    except (ValueError,TypeError,PermissionError,RuntimeError,OSError):
        return FAIL


def progress(feed,ident,message):
    try:
        feed.publish_voice_text("voice.partial",ident,message)
    except (AttributeError,RuntimeError,OSError):
        pass


def begin(engine,ident,text,feed):
    """Called exclusively by validated owner chat route, before model chat."""
    from satou.voice.capri_local_tool_routing_h36c7b import _available,_reply
    from satou.voice.engine import VoicePhase
    settings=engine.settings
    if not candidate(settings,text):
        return False
    if not enabled(settings):
        _reply(feed,ident,"Izin Intelligent Intent Review belum aktif. Belum ada tindakan.")
        return True
    if (not _available(engine,feed,idle=True) or getattr(engine,"_capri_local_tool_pending",None) is not None
            or time.monotonic()-getattr(engine,"_ciae_review_last",-1e9)<1):
        _reply(feed,ident,BUSY,error=True)
        return True
    engine._ciae_review_last=time.monotonic()
    engine._capri_recent_model_answer=None
    engine._capri_guided_speech_pending=None
    engine._desktop_groq_turn=None
    engine._publish_guided_options(feed=feed)
    cancel=threading.Event()
    engine._cancel=cancel
    engine._capri_local_tool_pending=(ident,TOOL,cancel,feed,settings)
    engine.phase=VoicePhase.PROCESSING
    def worker():
        def allowed():
            return (not cancel.is_set() and engine._cancel is cancel and engine.settings is settings
                    and _available(engine,feed,idle=False))
        try:
            message=review_text(settings,text,allowed=allowed)
            engine.events.put(("capri_local_tool_complete",(ident,TOOL,cancel,feed,settings,message)))
        finally:
            engine.events.put(("done",cancel))
    engine._worker=threading.Thread(target=worker,daemon=True,name="ciae-intent-review")
    progress(feed,ident,"Capri sedang memahami perintah...")
    try:
        engine._worker.start()
    except RuntimeError:
        engine._capri_local_tool_pending=None
        engine._worker=None
        engine.phase=VoicePhase.IDLE
        _reply(feed,ident,FAIL,error=True)
    return True
