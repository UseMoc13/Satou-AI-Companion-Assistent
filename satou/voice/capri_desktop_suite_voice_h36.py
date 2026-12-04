"""Confirmed microphone path for the integrated local tool suite.

The existing VoiceEngine owner creates and confirms the transcript worker.
F8 is review of the command, not a permission grant. No cloud/model call.
"""
from __future__ import annotations
import sqlite3

from satou.tools.agent_desktop_suite_catalog_h36 import SPECS
from satou.tools.capri_tool_capability_h36c7a1 import capability_answer
from satou.tools.capri_local_tool_consent_h36c7b import mode, group_granted, execute
from satou.voice.capri_local_tool_routing_h36c7b import (
    runtime_intent, runtime_with_context, can_run, reserve_budget, _available, natural_result, result_feedback,
)


def recognize(settings, text, *, context=None):
    if getattr(settings, "character_id", "") != "capri":
        return None
    capability = capability_answer(settings,"chat-suite-voice",text,
                                   trusted_gui=True,research=False)
    if capability is not None:
        return ("explain",capability)
    from satou.voice.capri_avatar_command_ace01 import command_addressed, resolve_avatar_intent, PREFIX_REMINDER
    intent,suggestion,adaptive,contextual = runtime_with_context(settings,text,context)
    if not command_addressed(text) and ((intent is not None and not suggestion) or resolve_avatar_intent(text,detect_only=True) is not None):
        return ("explain",PREFIX_REMINDER)
    if intent is not None:
        if intent.tool_id not in SPECS and getattr(settings, "capri_suite_voice", "off") != "h36-suite-v1":
            return None
        return ("suggest" if suggestion else "context_run" if contextual else "adaptive_run" if adaptive else "run",intent)
    from satou.tools.ciae_working_context import clarification, VERSION as CONTEXT_VERSION
    if getattr(settings,"capri_context_route","off")==CONTEXT_VERSION:
        question=clarification(text)
        if question is not None:
            return ("explain",question)
    if type(text) is str and text.casefold().startswith("jangan ") and runtime_intent(settings,text[7:])[0] is not None:
        return ("explain","Baik, aku tidak akan menjalankan tool itu.")
    from satou.voice.ciae_task_status import is_query
    if is_query(text):
        return ("last_task",None)
    from satou.voice.ciae_intent_review_runtime import candidate
    if candidate(settings,text):
        return ("intent_review",text)
    from satou.tools.ciae_task_plan import clarify_unparsed, VERSION as PLAN_VERSION
    if getattr(settings,"capri_suite_task_plan","off")==PLAN_VERSION:
        message=clarify_unparsed(text)
        if message is not None:
            return ("explain",message)
    return None


def respond(engine, recognized, cancel, *, confirmed, feed, progress=None):
    """Return (display, speech). Unreviewed transcripts can never execute."""
    if confirmed is not True or cancel.is_set() or engine._cancel is not cancel:
        return None
    settings = engine.settings
    if (getattr(settings,"character_id","") != "capri"
            or getattr(settings,"voice_confirmation",True) is not True
            or feed is None or feed is not engine._visual_feed
            or getattr(feed,"_closed",True) is not False):
        return None
    engine._ciae_context=None
    kind,item = recognized
    if kind=="last_task":
        from satou.voice.ciae_task_status import last_answer
        message=last_answer(engine)
        return message,message
    if kind=="intent_review":
        from satou.voice.ciae_intent_review_runtime import review_text
        def allowed():
            return (not cancel.is_set() and engine._cancel is cancel and engine.settings is settings
                    and _available(engine,feed,idle=False) and group_granted(settings,"voice"))
        if not allowed():
            return "Izin suara atau resolver belum aktif.","Izin suara atau resolver belum aktif."
        message=review_text(settings,item,allowed=allowed)
        if not allowed():
            return None
        return message,"Hasil peninjauan perintah ada di chat. Belum ada tindakan."
    if kind == "explain":
        return item, item if len(item) <= 350 else "Penjelasan tool sudah aku tampilkan di chat."
    tool = item.tool_id
    if kind == "suggest":
        message = "Tool yang cocok adalah " + tool + ". " + item.description + ". Belum aku jalankan."
        return message,message
    if kind not in ("run","adaptive_run","context_run"):
        return None
    adaptive = kind == "adaptive_run"
    contextual = kind == "context_run"
    def permitted():
        if contextual:
            return can_run(settings,item,contextual=True)
        return can_run(settings,item,adaptive=True) if adaptive else can_run(settings,item)
    if not group_granted(settings,"voice") or mode(settings) != "auto" or not permitted():
        message = ("Aku belum bisa menjalankan urutan itu. Periksa nama aplikasi pada transkrip, daftar Generic Launch, dan izin setiap langkah di PC Control." if tool=="agent_desktop_task_plan" else
                   "Aku mengenali tool " + tool + ", tetapi izin suara atau kategori tool belum aktif. Atur di PC Control.")
        return message,message
    def revoked():
        return (cancel.is_set() or engine._cancel is not cancel or engine.settings is not settings
                or not _available(engine,feed,idle=False)
                or not group_granted(settings,"voice") or not permitted())
    if revoked() or not reserve_budget(engine,item):
        message = "Tool belum dapat dijalankan karena kontrol lain aktif, izin berubah atau batas penggunaan."
        return message,message
    try:
        engine.assistant.memory.audit_tool(tool,"proposed")
        engine.assistant.memory.audit_tool(tool,"approved")
        kwargs = {"adaptive":True} if adaptive else {}
        if contextual:
            kwargs["contextual"]=True
        if tool=="agent_desktop_task_plan" and callable(progress):
            kwargs["progress"]=progress
        from satou.voice.capri_sfx import task_cue, task_result_cues, LaunchAppearanceCue
        task_cue(engine,settings,"task-prepare",cancel,lambda:not revoked())
        appearance=None
        if tool=="agent_desktop_launch":
            appearance=LaunchAppearanceCue(engine,settings,cancel,lambda:not revoked())
            kwargs["on_window_visible"]=appearance
        data = execute(settings,tool,cancelled=revoked,intent=item,**kwargs)
        task_result_cues(engine,settings,tool,data,cancel,lambda:not revoked(),appearance=appearance)
        if revoked():
            return None
        message = natural_result(tool,data,intent=item)
        engine.assistant.memory.audit_tool(tool,"failed" if tool in SPECS and not data["ok"] else "completed")
    except (AttributeError,ValueError,TypeError,RuntimeError,OSError,sqlite3.Error):
        if revoked():
            return None
        message = "Tool lokal belum berhasil. Periksa aplikasi sebelum mencoba lagi."
        return message,message
    if tool in SPECS:
        from satou.tools.ciae_working_context import remember
        remember(engine,item,data)
        from satou.voice.ciae_task_status import remember as remember_task
        remember_task(engine,tool,data,intent=item)
    print("[H36-SUITE] confirmed voice result=" + tool + ("; reason="+data["reason"] if tool in SPECS else ""))
    # UI, clipboard, notifications, screenshots and sequence results may contain
    # private data. Keep them visible in local chat rather than speaking aloud.
    return result_feedback(tool, message, ok=data.get("ok", data.get("ready", True)),
                           reason=data.get("reason"))
