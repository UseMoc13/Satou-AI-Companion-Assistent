"""Trusted local typed routing, suggestions and natural result formatting."""
from __future__ import annotations
import re
import sqlite3
import threading
import time

from satou.tools.capri_natural_intent_h36c7a import classify_natural_intent, IntentPreview
from satou.tools.agent_desktop_inventory_h36d2 import TOOL_ID
from satou.tools.agent_desktop_suite_catalog_h36 import SPECS as SUITE_SPECS, classify as classify_suite, classify_browser
from satou.tools.capri_local_tool_consent_h36c7b import GRANTS, mode, granted, execute, safe_result, group_granted, adaptive_granted, ADAPTIVE_VERSION
from satou.tools.agent_desktop_readonly_h36 import capri_agent_desktop_enabled

_REQUEST = re.compile(r"chat-[A-Za-z0-9_-]{1,40}")
_LABEL = {TOOL_ID: "hitung aplikasi GUI dan jendela terbuka", "system_status": "cek status sistem", "agent_desktop_status": "cek kesiapan Agent Desktop",
          "agent_desktop_notepad_summary": "hitung elemen UI Notepad", "pc_control": "buka Settings PC Control"}
_REASONS = {
    "notepad_missing": "Notepad belum terbuka.",
    "ambiguous_notepad": "Ada lebih dari satu jendela Notepad. Sisakan satu jendela.",
    "desktop_input_busy": "Desktop sedang digunakan oleh kontrol lain.",
    "unsupported_platform": "Fitur ini belum mendukung platform tersebut.",
    "not_installed": "Agent Desktop belum terpasang.",
    "timeout": "Pemeriksaan melewati batas waktu.",
}


def natural_result(tool, data, *, intent=None):
    data = safe_result(tool, data)
    if data is None:
        raise ValueError("invalid_result")
    if tool in SUITE_SPECS:
        from satou.tools.ciae_action_feedback import format_action
        return format_action(tool,data,intent) if intent is not None else data["message"]
    if tool == TOOL_ID and data["ok"]:
        return (f"Agent Desktop menemukan {data['app_count']} aplikasi GUI dan "
                f"{data['window_count']} jendela. Aku hanya menghitungnya, tanpa menampilkan nama atau judul.")
    if tool == "system_status":
        return (f"Komputermu menggunakan {data['os']} {data['release']}, "
                f"dengan arsitektur {data['architecture']} dan Python {data['python']}.")
    if tool == "agent_desktop_status" and data["ready"]:
        return "Agent Desktop sudah siap digunakan untuk fitur yang diizinkan."
    if tool == "agent_desktop_notepad_summary" and data["ok"]:
        return (f"Aku menemukan {data['element_count']} elemen antarmuka Notepad. "
                "Aku hanya menghitung elemen UI, bukan membaca isi dokumennya.")
    return "Pemeriksaan belum berhasil. " + _REASONS.get(
        data["reason"], "Agent Desktop belum dapat menyelesaikan pemeriksaan ini.")


def _classify_inventory(text):
    if (type(text) is not str or not 8 <= len(text) <= 120
            or text != text.strip()
            or any(ord(ch) < 32 or ord(ch) > 126 for ch in text)):
        return None
    candidate = text.casefold()
    if candidate.endswith((".", "?", "!")):
        candidate = candidate[:-1]
    for prefix in ("capri, ", "capri "):
        if candidate.startswith(prefix):
            candidate = candidate[len(prefix):]
            break
    for prefix in ("tolong coba ", "tolong ", "coba "):
        if candidate.startswith(prefix):
            candidate = candidate[len(prefix):]
            break
    if candidate in {
        "hitung aplikasi dan jendela", "hitung aplikasi dan jendela terbuka",
        "hitung jumlah aplikasi dan jendela", "cek jumlah aplikasi dan jendela",
        "berapa jumlah aplikasi dan jendela terbuka", "berapa aplikasi dan jendela yang terbuka",
    }:
        return IntentPreview("inventory", TOOL_ID, _LABEL[TOOL_ID])
    return classify_natural_intent(text)


def route_intent(text):
    if type(text) is not str:
        return None, False
    for prefix in ("tool apa untuk ", "tool apa yang cocok untuk ", "sarankan tool untuk "):
        if text.casefold().startswith(prefix):
            tail = text[len(prefix):]
            for inflected, plain in (("mengecek ", "cek "), ("memeriksa ", "periksa "),
                                     ("menghitung ", "hitung "), ("membuka ", "buka "),
                                     ("membaca ", "baca "), ("melihat ", "lihat "),
                                     ("menampilkan ", "tampilkan "), ("memindahkan ", "pindahkan "),
                                     ("mencari ", "cari "), ("menulis ", "tulis "),
                                     ("memfokuskan ", "fokus ke ")):
                if tail.casefold().startswith(inflected):
                    tail = plain + tail[len(inflected):]
                    break
            return classify_browser(tail) or classify_suite(tail) or _classify_inventory(tail), True
    return classify_browser(text) or classify_suite(text) or _classify_inventory(text), False


def runtime_intent(settings, text):
    """Legacy routes retain precedence; only new bounded variants use adaptive opt-in.

    Startup receipt controls recognition. Revoked live receipt still recognizes
    the expanded command, so it is denied locally rather than sent to a model.
    """
    if getattr(settings,"character_id","")=="capri":
        from satou.tools.ciae_task_plan import classify_plan, VERSION as PLAN_VERSION
        if getattr(settings,"capri_suite_task_plan","off")==PLAN_VERSION:
            item=classify_plan(text)
            if item is not None:
                return item,False,False
        from satou.tools.agent_desktop_suite_catalog_h36 import classify_registered_window
        item=classify_registered_window(text)
        if item is not None:
            return item,False,False
    intent,suggestion = route_intent(text)
    if intent is not None or suggestion:
        return intent,suggestion,False
    if getattr(settings,"character_id","") != "capri":
        return None,False,False
    if getattr(settings,"capri_adaptive_route","off") == ADAPTIVE_VERSION:
        from satou.tools.ciae_adaptive_router_h40 import route, fast_scope
        candidate = route(text)
        if candidate.lane == "fast_candidate" and fast_scope(candidate.intent):
            return candidate.intent,False,True
    from satou.tools.agent_desktop_suite_catalog_h36 import APP_LAUNCH_VERSION, classify_registered
    if getattr(settings,"capri_suite_app_launch","off")==APP_LAUNCH_VERSION:
        return classify_registered(text),False,False
    return None,False,False


def runtime_with_context(settings,text,context=None):
    from satou.tools.ciae_working_context import followup
    from satou.tools.ciae_task_plan import compile_plan, VERSION as PLAN_VERSION
    # Preserve site-first search ("di YouTube, cari ...") and legacy context.
    if (getattr(settings,"capri_suite_task_plan","off")==PLAN_VERSION
            and compile_plan(text) is not None):
        intent,suggestion,adaptive=runtime_intent(settings,text)
        return intent,suggestion,adaptive,False
    if getattr(settings,"character_id","")=="capri" and context is not None:
        item=followup(text,context)
        if item is not None:
            return item,False,False,True
    intent,suggestion,adaptive=runtime_intent(settings,text)
    return intent,suggestion,adaptive,False


def can_run(settings, intent, *, adaptive=False, contextual=False):
    if contextual:
        from satou.tools.ciae_working_context import context_enabled
        from satou.settings import ROOT
        if not context_enabled(settings,root=ROOT):
            return False
    if adaptive and not adaptive_granted(settings,intent):
        return False
    tool = intent.tool_id
    if not granted(settings, tool):
        return False
    from satou.tools.agent_desktop_suite_catalog_h36 import REGISTERED_WINDOW_TOOL, TASK_PLAN_TOOL
    if tool in (REGISTERED_WINDOW_TOOL,TASK_PLAN_TOOL):
        from satou.tools.capri_local_tool_consent_h36c7b import request_granted
        return request_granted(settings,intent)
    if tool == "agent_desktop_sequence":
        return all(granted(settings, step.tool_id) for step in intent.args)
    return True


def reserve_budget(engine, intent):
    tool = intent.tool_id
    suite = tool in SUITE_SPECS
    counter = "_capri_suite_runs" if suite else "_capri_local_tool_runs"
    last = "_capri_suite_last" if suite else "_capri_local_tool_last"
    if tool == "agent_desktop_task_plan":
        from satou.tools.ciae_task_plan import compile_plan
        plan=compile_plan(intent.args[0]) if len(intent.args)==1 else None
        if plan is None:
            return False
        cost=len(plan.steps)
    else:
        cost = len(intent.args) if tool == "agent_desktop_sequence" else 1
    limit, delay = (120, 0.5) if suite else (20, 2)
    now = time.monotonic()
    if getattr(engine, counter, 0) + cost > limit or now - getattr(engine, last, -1e9) < delay:
        return False
    setattr(engine, counter, getattr(engine, counter, 0) + cost)
    setattr(engine, last, now)
    return True


def _available(engine, feed, *, idle):
    return (feed is not None and feed is getattr(engine, "_visual_feed", None)
            and getattr(feed, "_closed", True) is False
            and getattr(engine, "_voice_ready", False) is True
            and getattr(getattr(engine, "_managed_gesture_session", None), "session_id", None) is None
            and getattr(getattr(engine, "_pc_session", None), "state", "unknown") == "off"
            and all(getattr(engine, name, None) is None for name in (
                "_pc_action_preparing", "_pc_action_pending", "_pc_action_running",
                "_avatar_tool", "_planner_auto_running", "_planner_gui_running",
                "_planner_gui_review", "_planner_gui_delivery"))
            and (not idle or engine._workspace_idle()))


def _reply(feed, ident, message, *, error=False):
    feed.publish_chat_backend(ident, "local")
    feed.publish_result(ident, message, error=error)


def try_route(engine, ident, text, feed, *, research):
    settings = engine.settings
    if (research or feed is None or feed is not getattr(engine, "_visual_feed", None)
            or getattr(feed, "_closed", True) is not False
            or type(ident) is not str or not _REQUEST.fullmatch(ident)
            or ident.startswith(("chat-ws-", "chat-voice-"))):
        return False
    from satou.voice.ciae_task_status import is_query,last_answer
    if getattr(settings,"character_id","")=="capri" and is_query(text):
        _reply(feed,ident,last_answer(engine))
        return True
    from satou.tools.ciae_working_context import current as current_context, clarification, VERSION as CONTEXT_VERSION
    context=current_context(engine)
    intent, suggestion, adaptive, contextual = runtime_with_context(settings,text,context)
    if (getattr(settings,"character_id","")=="capri" and intent is not None and not suggestion):
        from satou.voice.capri_avatar_command_ace01 import command_addressed, PREFIX_REMINDER
        if not command_addressed(text):
            _reply(feed,ident,PREFIX_REMINDER)
            return True
    if (intent is None and getattr(settings,"character_id","")=="capri"
            and getattr(settings,"capri_context_route","off")==CONTEXT_VERSION):
        question=clarification(text)
        if question is not None:
            _reply(feed,ident,question)
            return True
    engine._ciae_context=None
    if intent is None:
        # An explicit negation of a known request is a local no-op, not a
        # new instruction for the model or desktop executor.
        if (getattr(settings, "character_id", "") == "capri"
                and type(text) is str and text.casefold().startswith("jangan ")
                and runtime_intent(settings,text[7:])[0] is not None):
            _reply(feed, ident, "Baik, aku tidak akan menjalankan tool itu.")
            return True
        from satou.voice.ciae_intent_review_runtime import begin
        if begin(engine,ident,text,feed):
            return True
        from satou.tools.ciae_task_plan import clarify_unparsed, VERSION as PLAN_VERSION
        if getattr(settings,"character_id","")=="capri" and getattr(settings,"capri_suite_task_plan","off")==PLAN_VERSION:
            question=clarify_unparsed(text)
            if question is not None:
                _reply(feed,ident,question)
                return True
        return False
    current = mode(settings)
    if current == "off":
        # A revoked/corrupt receipt in an already active session must not
        # silently fall through to a cloud answer pretending to inspect PC.
        if (getattr(settings, "character_id", "") == "capri"
                and getattr(settings, "assistant_enabled", False) is True
                and (getattr(settings, "capri_local_tool_mode", "off") in ("suggest", "auto")
                     or intent.tool_id in SUITE_SPECS)):
            _reply(feed, ident, "Izin atau mode tool lokal sudah nonaktif. Belum ada tool yang dijalankan.")
            return True
        return False
    tool = intent.tool_id
    engine._capri_recent_model_answer = None
    engine._capri_guided_speech_pending = None
    engine._desktop_groq_turn = None
    engine._publish_guided_options(feed=feed)
    label = SUITE_SPECS[tool].description if tool in SUITE_SPECS else _LABEL[tool]
    if tool not in (*GRANTS, TOOL_ID, *SUITE_SPECS):
        _reply(feed, ident, "Untuk " + label +
               ", gunakan Settings > Assistant Tools > PC Control. "
               "Navigasi dan aksi PC belum dijalankan lewat jalur natural ini.")
        return True
    if tool != "system_status" and not capri_agent_desktop_enabled(settings):
        _reply(feed, ident, "Aku bisa memakai tool " + chr(96) + tool + chr(96) +
               " untuk " + label + ", tetapi Agent Desktop read-only masih nonaktif.")
        return True
    if contextual and not can_run(settings,intent,contextual=True):
        _reply(feed,ident,"Konteks browser atau izin navigasinya sudah tidak aktif. Belum aku jalankan.")
        return True
    if adaptive and not adaptive_granted(settings,intent):
        _reply(feed, ident, "Aku mengenali perintah ini, tetapi izin Adaptive Routing atau kategori tool belum aktif. Belum aku jalankan.")
        return True
    if suggestion or current != "auto" or not can_run(settings, intent):
        if tool in SUITE_SPECS:
            spec = SUITE_SPECS[tool]
            message = "Tool yang cocok adalah " + chr(96) + tool + chr(96) + ". " + spec.description + ". Belum aku jalankan."
            if can_run(settings, intent):
                message += " Kamu bisa meminta aku menjalankannya: " + spec.example
            else:
                message += " Aktifkan izin kategori " + spec.group + " dan izin tiap langkah bila memakai urutan, di Settings > Assistant Tools > PC Control."
            _reply(feed, ident, message)
            return True
        if tool == TOOL_ID:
            _reply(feed, ident, "Untuk menghitung aplikasi dan jendela, gunakan " + chr(96) + tool + chr(96) +
                   ". Tool ini hanya mengembalikan jumlah, bukan nama atau judul. Belum aku jalankan. "
                   "Aktifkan izin inventory dan mode Otomatis di Settings > Assistant Tools > PC Control, "
                   "lalu minta aku menghitungnya.")
            return True
        _reply(feed, ident, "Tool yang cocok untuk " + label + " adalah " +
               chr(96) + tool + chr(96) + ". Belum aku jalankan. "
               "Gunakan menu / untuk izin sekali pakai, atau Settings > Assistant Tools > "
               "PC Control > Izin Tool Lokal untuk penggunaan berulang.")
        return True
    # CTR-02D3B: route only the fixed read-only system-status command
    # through the newer command envelope + per-command authorization gate.
    # Keep all other legacy tool routes unchanged in this slice.
    if tool == "system_status":
        from satou.tools.capri_command_envelope_ctr02 import parse_command_envelope
        try:
            status_envelope = parse_command_envelope(
                text, source="text", request_id=ident,
            )
        except (TypeError, ValueError):
            status_envelope = None
        d3a_status_phrases = {
            "cek status sistem", "periksa status sistem", "cek kondisi sistem",
        }
        if (status_envelope is not None
                and status_envelope.command_text in d3a_status_phrases):
            if (not _available(engine, feed, idle=True)
                    or getattr(engine, "_capri_local_tool_pending", None) is not None
                    or not reserve_budget(engine, intent)):
                _reply(feed, ident, "Pemeriksaan status sedang tidak tersedia. Coba lagi setelah sesi lain selesai.", error=True)
                return True
            try:
                from satou.settings import ROOT
                from satou.tools.capri_command_status_runtime_ctr02 import dispatch_status_command
                outcome = dispatch_status_command(
                    text,
                    source="text",
                    request_id=ident,
                    settings_provider=lambda: engine.settings,
                    root=ROOT,
                )
            except Exception:
                _reply(feed, ident, "Pemeriksaan status lokal gagal ditangani. Belum ada hasil yang dapat diverifikasi.", error=True)
                return True
            if outcome.status == "dispatched":
                try:
                    message = natural_result(tool, outcome.data)
                except (TypeError, ValueError, KeyError):
                    message = "Pemeriksaan status selesai dipanggil, tetapi hasilnya tidak dapat diverifikasi."
                    _reply(feed, ident, message, error=True)
                    return True
                _reply(feed, ident, message)
            elif outcome.status == "abstained":
                _reply(feed, ident, "Perintah status tidak cocok dengan format eksplisit Capri. Tidak ada pemeriksaan yang dijalankan.")
            else:
                _reply(feed, ident, "Izin pemeriksaan status tidak aktif atau tidak cocok. Tidak ada pemeriksaan yang dijalankan.")
            return True
    # CTR-02D3D: registered-app launches always require the existing local
    # one-shot approval bridge; never fall through to legacy standing grants.
    if tool == "agent_desktop_launch":
        from satou.tools.capri_command_launch_runtime_ctr02 import prepare_registered_launch
        command = prepare_registered_launch(text, source="text", request_id=ident)
        if command is None:
            _reply(feed, ident, "Aku hanya dapat membuka Notepad, Kalkulator, atau Paint melalui perintah Capri yang eksplisit. Tidak ada aplikasi yang dibuka.", error=True)
            return True
        from satou.tools.capri_local_tool_consent_h36c7b import command_granted
        if not command_granted(settings, tool):
            _reply(feed, ident, "Izin khusus untuk membuka aplikasi belum aktif di Settings > Assistant Tools > PC Control. Tidak ada aplikasi yang dibuka.", error=True)
            return True
        if (not _available(engine, feed, idle=True)
                or getattr(engine, "_capri_command_launch_pending", None) is not None
                or getattr(engine, "_capri_local_tool_pending", None) is not None
                or not reserve_budget(engine, intent)):
            _reply(feed, ident, "Peluncuran aplikasi sedang tidak tersedia. Selesaikan sesi lain lalu coba lagi.", error=True)
            return True
        from satou.voice.capri_command_launch_chat_ctr02 import begin_chat_launch
        return begin_chat_launch(engine, ident, text, feed)
    if (not _available(engine, feed, idle=True)
            or getattr(engine, "_capri_local_tool_pending", None) is not None
            or not reserve_budget(engine, intent)):
        _reply(feed, ident, "Tool sedang tidak tersedia. Selesaikan sesi kontrol lain "
               "atau coba lagi setelah batas penggunaan memungkinkan.", error=True)
        return True
    try:
        engine.assistant.memory.audit_tool(tool, "proposed")
        engine.assistant.memory.audit_tool(tool, "approved")
    except (AttributeError, ValueError, OSError, sqlite3.Error):
        _reply(feed, ident, "Izin tidak dapat diverifikasi melalui audit lokal.", error=True)
        return True
    from satou.voice.engine import VoicePhase
    cancel = threading.Event()
    engine._cancel = cancel
    engine._capri_local_tool_pending = (ident, tool, cancel, feed, settings)
    engine._capri_local_suite_intent = intent if tool in SUITE_SPECS else None
    engine._capri_local_adaptive = adaptive
    engine._capri_local_contextual = contextual
    engine.phase = VoicePhase.PROCESSING
    engine._worker = threading.Thread(target=_worker, args=(engine, ident, tool, cancel, feed, settings, intent, adaptive, contextual),
                                      daemon=True, name="capri-local-tool")
    try:
        engine._worker.start()
    except RuntimeError:
        engine._capri_local_tool_pending = None
        engine._capri_local_suite_intent = None
        engine._capri_local_adaptive = False
        engine._capri_local_contextual = False
        engine._worker = None
        engine.phase = VoicePhase.IDLE
        _reply(feed, ident, "Tool lokal gagal dimulai.", error=True)
    return True


def _worker(engine, ident, tool, cancel, feed, settings, intent=None, adaptive=False, contextual=False):
    data = None
    try:
        if not cancel.is_set():
            kwargs = {"adaptive":True} if adaptive else {}
            if contextual:
                kwargs["contextual"]=True
            if tool=="agent_desktop_task_plan":
                from satou.voice.ciae_task_status import progress_message
                from satou.voice.ciae_intent_review_runtime import progress
                def update(index,total,step):
                    message=progress_message(index,total,step)
                    if message and not cancel.is_set() and engine._cancel is cancel and engine.settings is settings and _available(engine,feed,idle=False):
                        progress(feed,ident,message)
                kwargs["progress"]=update
            from satou.voice.capri_sfx import task_cue, task_result_cues, LaunchAppearanceCue
            def still_owned():
                return (_available(engine,feed,idle=False) and granted(settings,tool))
            task_cue(engine,settings,"task-prepare",cancel,still_owned)
            appearance=None
            if tool=="agent_desktop_launch":
                appearance=LaunchAppearanceCue(engine,settings,cancel,still_owned)
                kwargs["on_window_visible"]=appearance
            data = execute(settings, tool, cancelled=cancel.is_set, intent=intent, **kwargs)
            task_result_cues(engine,settings,tool,data,cancel,still_owned,appearance=appearance)
    except (ValueError, TypeError, PermissionError, RuntimeError, OSError):
        pass
    finally:
        engine.events.put(("capri_local_tool_complete", (ident, tool, cancel, feed, settings, data)))
        engine.events.put(("done", cancel))


def spoken_result(tool, message, *, ok=True, reason=None):
    # Keep local document text, titles, OCR, clipboard, and notifications
    # visible in Chat only; acknowledge them without reading private content.
    group = SUITE_SPECS[tool].group if tool in SUITE_SPECS else ""
    if group == "task_plan":
        return ("Urutan belum selesai. Detailnya ada di chat." if not ok else
                "Semua langkah sudah terverifikasi." if reason=="verified" else
                "Langkah terakhir sudah kukirim. Rinciannya ada di chat.")
    if not ok:
        return ("Urutan belum selesai. Detailnya ada di chat." if group == "orchestration"
                else "Tool belum berhasil. Detail kendalanya ada di chat.")
    if tool == "agent_desktop_clipboard_clear" and reason == "verified":
        return "Clipboard teks aktif sudah kosong. Riwayat Windows tetap tersimpan."
    if tool == "agent_desktop_clipboard_set" and reason == "verified":
        return "Teks sudah tersalin dan terverifikasi."
    if reason == "unverified":
        from satou.tools.agent_desktop_suite_catalog_h36 import BROWSER_TOOL, REGISTERED_LAUNCH_TOOL, REGISTERED_WINDOW_TOOL
        if tool in (BROWSER_TOOL,REGISTERED_LAUNCH_TOOL,REGISTERED_WINDOW_TOOL) and len(message)<=180:
            return message
        return "Perintah sudah dikirim, tetapi hasilnya belum bisa kupastikan."
    if group in {"discovery", "observe", "clipboard", "notifications", "capture", "orchestration"} or len(message) > 350:
        return "Hasil tool sudah aku tampilkan di chat."
    return message


def result_feedback(tool, message, *, ok=True, reason=None):
    """Single display/speech pair. Sensitive details stay in local chat."""
    spoken = spoken_result(tool, message, ok=ok, reason=reason)
    if not spoken or spoken == message:
        return message, spoken
    return spoken + "\n\n" + message, spoken


def _start_result_audio(engine, ident, tool, spoken, cancel, feed, settings, *, ok=True, reason=None):
    from satou.voice.capri_chat_speech_h39ne1f6 import plan_capri_chat_speech
    speak = getattr(engine, "_speak_gui_answer", None)
    if not callable(speak) or cancel.is_set() or engine._cancel is not cancel:
        return
    spoken, _ = plan_capri_chat_speech(settings, spoken)
    if not spoken:
        return
    # Owner has already accepted and published the result. Use a new
    # cancellation token so the completed executor's queued done event
    # cannot reset the phase while speech is in progress.
    audio_cancel = threading.Event()
    previous_worker = engine._worker
    def play():
        try:
            if (not audio_cancel.is_set() and engine.settings is settings
                    and granted(settings, tool)
                    and _available(engine, feed, idle=False)
                    and engine._await_confirmation_audio_idle()
                    and not audio_cancel.is_set()
                    and granted(settings, tool)):
                from satou.voice.ciae_action_audio import speak_action
                if not ((not ok or reason in ("verified","unverified")) and speak_action(
                        tool,spoken,settings,audio_cancel,
                        on_speaking=lambda:engine.events.put(("speaking",None)))):
                    speak(ident, spoken, audio_cancel, feed, force_full=True)
        except Exception:
            if not audio_cancel.is_set():
                engine.events.put(("warning", "TTS hasil tool lokal gagal. Hasil teks tetap tersedia."))
        finally:
            engine.events.put(("done", audio_cancel))
    engine._cancel = audio_cancel
    engine._worker = threading.Thread(target=play, daemon=True, name="capri-local-tool-audio")
    try:
        engine._worker.start()
    except RuntimeError:
        engine._cancel = cancel
        engine._worker = previous_worker


def finish(engine, payload):
    if type(payload) is not tuple or len(payload) != 6:
        return
    ident, tool, cancel, feed, settings, data = payload
    if getattr(engine, "_capri_local_tool_pending", None) != (ident, tool, cancel, feed, settings):
        return
    engine._capri_local_tool_pending = None
    suite_intent = getattr(engine, "_capri_local_suite_intent", None)
    adaptive = getattr(engine, "_capri_local_adaptive", False)
    contextual = getattr(engine, "_capri_local_contextual", False)
    engine._capri_local_contextual = False
    engine._capri_local_suite_intent = None
    engine._capri_local_adaptive = False
    from satou.voice.ciae_intent_review_runtime import TOOL as REVIEW_TOOL,enabled as review_enabled,CANCELLED,FAIL
    if tool==REVIEW_TOOL:
        if cancel.is_set() or engine._cancel is not cancel or engine.settings is not settings or not _available(engine,feed,idle=False) or not review_enabled(settings):
            _reply(feed,ident,CANCELLED,error=True)
        else:
            _reply(feed,ident,data if type(data) is str else FAIL)
        return
    if (cancel.is_set() or engine._cancel is not cancel or engine.settings is not settings
            or not _available(engine, feed, idle=False) or not granted(settings, tool)
            or (tool in SUITE_SPECS and (suite_intent is None or not can_run(settings, suite_intent, adaptive=adaptive, contextual=contextual)))):
        _reply(feed, ident, "Pemeriksaan dibatalkan atau izin dicabut. Aksi yang sudah terkirim mungkin telah terjadi." if tool in SUITE_SPECS else "Pemeriksaan dibatalkan atau izin dicabut.", error=True)
        return
    try:
        message = natural_result(tool, data, intent=suite_intent)
        engine.assistant.memory.audit_tool(tool, "failed" if tool in SUITE_SPECS and not data["ok"] else "completed")
    except (ValueError, TypeError, AttributeError, OSError, sqlite3.Error):
        _reply(feed, ident, "Pemeriksaan lokal belum berhasil.", error=True)
        return
    display, spoken = result_feedback(tool, message, ok=data.get("ok", data.get("ready", True)),
                                      reason=data.get("reason"))
    if tool in SUITE_SPECS:
        from satou.tools.ciae_working_context import remember
        remember(engine,suite_intent,data)
        from satou.voice.ciae_task_status import remember as remember_task
        remember_task(engine,tool,data,intent=suite_intent)
        _reply(feed, ident, display, error=not data["ok"])
        print("[H36-SUITE] local tool result=" + tool + "; reason=" + data["reason"])
    else:
        _reply(feed, ident, display)
        print("[H36-C7B] local tool result=" + tool)
    _start_result_audio(engine, ident, tool, spoken, cancel, feed, settings,
                        ok=data.get("ok", data.get("ready", True)), reason=data.get("reason"))


def revoke(engine, *, preserve_context=False):
    # A new trusted chat/mic turn cancels workers, not a completed task context.
    if not preserve_context:
        engine._ciae_last_task=None
    if not preserve_context or getattr(engine,"_capri_local_tool_pending",None) is not None:
        if getattr(engine,"_ciae_context",None) is not None:
            print("[CIAE-CONTEXT] cleared reason=control_event")
        engine._ciae_context=None
    engine._capri_local_contextual=False
    pending = getattr(engine, "_capri_local_tool_pending", None)
    engine._capri_local_tool_pending = None
    engine._capri_local_suite_intent = None
    engine._capri_local_adaptive = False
    if pending is not None:
        ident, tool, cancel, feed, _ = pending
        cancel.set()
        if feed is getattr(engine, "_visual_feed", None) and not getattr(feed, "_closed", True):
            if tool=="ciae_intent_review":
                _reply(feed,ident,"Peninjauan dibatalkan. Belum ada tindakan.",error=True)
                return
            _reply(feed, ident, "Pemeriksaan dibatalkan. Aksi yang sudah terkirim mungkin telah terjadi." if tool in SUITE_SPECS else "Pemeriksaan dibatalkan.", error=True)
