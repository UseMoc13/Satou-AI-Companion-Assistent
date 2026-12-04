"""Capri screen owner: dedicated local worker, never a chat/LLM tool."""
from __future__ import annotations
import json
from pathlib import Path
import subprocess
import sys
import threading
import time

from satou.desktop_bridge.capri_screen_cui import (
    ScreenRequest, allowed, result, valid_id, valid_fields, validate_result, unique,
)

MAX_SECONDS = 120


def run_worker(req, settings, cancel):
    # Intentional, disclosed target-selection interval; ESC can cancel
    # before any screen operation. No repeated or automatic capture.
    if cancel.wait(0 if req.action == "open" else 3):
        return result("cancelled")
    mode = getattr(settings, "screen_search_mode", "fallback")
    if mode not in ("fallback", "combined"):
        return result("disabled")
    payload = json.dumps(dict(action=req.action, scope=req.scope, query=req.query,
                              workspace=str(settings.workspace), mode=mode)) + "\n"
    proc = None
    try:
        proc = subprocess.Popen([sys.executable, "-m", "satou.tools.capri_screen_worker_cui"],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                                shell=False, cwd=Path(__file__).resolve().parents[2])
        deadline = time.monotonic() + MAX_SECONDS
        pending = payload
        while True:
            if cancel.is_set() or time.monotonic() >= deadline:
                return result("cancelled")
            try:
                output, _ = proc.communicate(input=pending, timeout=.2)
                if cancel.is_set():
                    return result("cancelled")
                if proc.returncode != 0 or len(output) > 512:
                    return result("error")
                return validate_result(json.loads(output, object_pairs_hook=unique)) or result("error")
            except subprocess.TimeoutExpired:
                pending = None
    except Exception:
        return result("unavailable")
    finally:
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                proc.communicate(timeout=2)
            except Exception:
                try:
                    proc.kill()
                    proc.communicate(timeout=2)
                except Exception:
                    pass


def handle_screen_event(engine, action, payload):
    active = getattr(engine, "_cui_screen_active", None)
    if active is not None and action in (
            "esc", "f9", "f12", "quit", "character_switch", "gui_gesture_disconnect",
            "gui_gesture_session", "gui_pc_session", "gui_chat", "gui_research",
            "gui_voice_control", "gui_tool_prepare", "workspace_change"):
        active[1].set()
        if action in ("esc", "f9", "f12"):
            return True
    if action == "gui_capri_screen_complete":
        if (type(payload) is not tuple or len(payload) != 4 or active is None
                or payload[0] != active[0] or payload[1] is not active[1]
                or payload[2] is not engine._visual_feed):
            return True
        req_id, cancel, feed, output = payload
        engine._cui_screen_active = None
        engine._worker = None
        engine.phase = type(engine.phase)("idle")
        if cancel.is_set():
            output = result("cancelled")
        engine._visual("publish_capri_screen_result", req_id, validate_result(output) or result("error"))
        return True
    if action != "gui_capri_screen":
        return False
    if (type(payload) is not tuple or len(payload) != 2 or engine._visual_feed is None
            or payload[1] is not engine._visual_feed):
        return True
    req, feed = payload
    if (type(req) is not ScreenRequest or not valid_id(req.request_id)
            or not valid_fields(req.action, req.scope, req.query)):
        return True
    seen = getattr(engine, "_cui_screen_seen", None)
    if seen is None:
        seen = engine._cui_screen_seen = set()
    if req.request_id in seen or len(seen) >= 256:
        return True
    seen.add(req.request_id)
    def reject(state):
        engine._visual("publish_capri_screen_result", req.request_id, result(state))
    if (getattr(engine.settings, "character_id", "") != "capri"
            or not engine._voice_ready or sys.platform != "win32"):
        reject("unavailable")
        return True
    if not allowed(engine.settings, req):
        reject("disabled")
        return True
    if (active is not None or engine.phase.value != "idle" or engine._stream is not None
            or engine._managed_gesture_session.session_id is not None
            or engine._pc_session.state != "off"
            or (engine._worker is not None and engine._worker.is_alive())):
        reject("busy")
        return True
    cancel = threading.Event()
    engine._cancel = cancel
    engine._cui_screen_active = (req.request_id, cancel)
    engine.phase = type(engine.phase)("processing")

    def job():
        output = run_worker(req, engine.settings, cancel)
        engine.events.put(("gui_capri_screen_complete", (req.request_id, cancel, feed, output)))

    engine._worker = threading.Thread(target=job, name="capri-local-screen", daemon=True)
    engine._worker.start()
    return True
