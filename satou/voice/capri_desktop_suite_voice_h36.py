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
    route_intent, can_run, reserve_budget, _available, natural_result,
)


def recognize(settings, text):
    if getattr(settings, "character_id", "") != "capri":
        return None
    capability = capability_answer(settings,"chat-suite-voice",text,
                                   trusted_gui=True,research=False)
    if capability is not None:
        return ("explain",capability)
    intent,suggestion = route_intent(text)
    if intent is not None:
        if intent.tool_id not in SPECS and getattr(settings, "capri_suite_voice", "off") != "h36-suite-v1":
            return None
        return ("suggest" if suggestion else "run",intent)
    if type(text) is str and text.casefold().startswith("jangan ") and route_intent(text[7:])[0] is not None:
        return ("explain","Baik, aku tidak akan menjalankan tool itu.")
    return None


def respond(engine, recognized, cancel, *, confirmed, feed):
    """Return (display, speech). Unreviewed transcripts can never execute."""
    if confirmed is not True or cancel.is_set() or engine._cancel is not cancel:
        return None
    settings = engine.settings
    if (getattr(settings,"character_id","") != "capri"
            or getattr(settings,"voice_confirmation",True) is not True
            or feed is None or feed is not engine._visual_feed
            or getattr(feed,"_closed",True) is not False):
        return None
    kind,item = recognized
    if kind == "explain":
        return item, item if len(item) <= 350 else "Penjelasan tool sudah aku tampilkan di chat."
    tool = item.tool_id
    if kind == "suggest":
        message = "Tool yang cocok adalah " + tool + ". " + item.description + ". Belum aku jalankan."
        return message,message
    if not group_granted(settings,"voice") or mode(settings) != "auto" or not can_run(settings,item):
        message = "Aku mengenali tool " + tool + ", tetapi izin suara atau kategori tool belum aktif. Atur di PC Control."
        return message,message
    def revoked():
        return (cancel.is_set() or engine._cancel is not cancel or engine.settings is not settings
                or not _available(engine,feed,idle=False)
                or not group_granted(settings,"voice") or not can_run(settings,item))
    if revoked() or not reserve_budget(engine,item):
        message = "Tool belum dapat dijalankan karena kontrol lain aktif, izin berubah atau batas penggunaan."
        return message,message
    try:
        engine.assistant.memory.audit_tool(tool,"proposed")
        engine.assistant.memory.audit_tool(tool,"approved")
        data = execute(settings,tool,cancelled=revoked,intent=item)
        if revoked():
            return None
        message = natural_result(tool,data)
        engine.assistant.memory.audit_tool(tool,"failed" if tool in SPECS and not data["ok"] else "completed")
    except (AttributeError,ValueError,TypeError,RuntimeError,OSError,sqlite3.Error):
        if revoked():
            return None
        message = "Tool lokal belum berhasil. Periksa aplikasi sebelum mencoba lagi."
        return message,message
    print("[H36-SUITE] confirmed voice result=" + tool)
    # UI, clipboard, notifications, screenshots and sequence results may contain
    # private data. Keep them visible in local chat rather than speaking aloud.
    group = SPECS[tool].group if tool in SPECS else ""
    spoken = ("Hasil tool sudah aku tampilkan di chat." if group in
              {"discovery","observe","clipboard","notifications","capture","orchestration"}
              or len(message)>350 else message)
    return message,spoken
