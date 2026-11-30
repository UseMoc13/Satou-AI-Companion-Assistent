"""H36-C6D: authorized *local-only* no-argument tool runner.

Separate from Groq Function Calling and tool preview. A versioned owner
grant in .env plus an immutable startup snapshot and strict read-only
contract must all pass; every use is initiated by explicit Capri /plan.
Runs in a worker so STOP/F9/gesture can revoke and discard results.
"""
from __future__ import annotations

import threading
import time

from satou.tools.capri_cloud_tool_consent_h36c6d import (
    auto_tool_id, execute_preapproved, is_preapproved,
)

MAX_AUTO_READS = 20
MIN_AUTO_INTERVAL_SECONDS = 2.0


def budget_available(engine) -> bool:
    return (
        getattr(engine, "_cloud_tool_auto_runs", 0) < MAX_AUTO_READS
        and time.monotonic() - getattr(
            engine, "_cloud_tool_last_run", -1e9) >= MIN_AUTO_INTERVAL_SECONDS
    )


def start_auto_read(engine, *, request_id: str, intent: str,
                    feed, settings, cancel: threading.Event) -> bool:
    """Called only on owner loop after a verified, exact model proposal."""
    if (cancel.is_set() or engine._cancel is not cancel
            or feed is not engine._visual_feed
            or getattr(feed, "_closed", False)
            or getattr(engine.phase, "value", "") != "idle"
            or getattr(engine, "_planner_auto_running", None) is not None
            or not budget_available(engine)
            or not is_preapproved(settings, intent)):
        return False
    tool_id = auto_tool_id(intent)
    if not tool_id:
        return False
    from satou.voice.capri_planner_gui_h36c6c import _available
    if not _available(engine, feed, require_idle=False):
        return False
    import sqlite3
    try:
        # Provenance is explicit standing consent, not a fabricated avatar
        # click. No local tool can run without audit acceptance.
        engine.assistant.memory.audit_tool(tool_id, "proposed")
        engine.assistant.memory.audit_tool(tool_id, "approved")
    except (ValueError, OSError, sqlite3.Error, AttributeError):
        return False
    engine._planner_auto_running = (
        request_id, intent, cancel, feed, settings)
    engine._cloud_tool_auto_runs = getattr(
        engine, "_cloud_tool_auto_runs", 0) + 1
    engine._cloud_tool_last_run = time.monotonic()
    thread = threading.Thread(
        target=_auto_read_worker,
        args=(engine, request_id, intent, cancel, feed, settings),
        daemon=True, name="capri-standing-read-only-tool")
    thread.start()
    return True


def _auto_read_worker(engine, request_id, intent, cancel, feed, settings):
    ok, tool_id, output = False, "", {}
    try:
        if not cancel.is_set() and is_preapproved(settings, intent):
            tool_id, output = execute_preapproved(settings, intent)
            ok = not cancel.is_set()
    except (ValueError, TypeError, PermissionError, RuntimeError, OSError):
        pass
    finally:
        engine.events.put(("gui_planner_auto_complete", (
            request_id, intent, ok, tool_id, output,
            cancel, feed, settings)))


def finish_auto_read(engine, payload) -> None:
    """Owner-loop only: single-use local receipt, with audit and revoke."""
    if type(payload) is not tuple or len(payload) != 8:
        return
    ident, intent, ok, tool, data, cancel, feed, settings = payload
    pending = getattr(engine, "_planner_auto_running", None)
    if pending != (ident, intent, cancel, feed, settings):
        return
    engine._planner_auto_running = None
    from satou.voice.capri_planner_gui_h36c6c import _available
    if (not ok or cancel.is_set() or engine._cancel is not cancel
            or engine.settings is not settings
            or not _available(engine, feed, require_idle=False)
            or getattr(engine.phase, "value", "") != "idle"
            or tool != auto_tool_id(intent)
            or not is_preapproved(settings, intent)):
        # A revoked/grant-mismatched result must never appear as success.
        feed.publish_planner_proposal(ident, "rejected")
        return
    import sqlite3
    try:
        engine.assistant.memory.audit_tool(tool, "completed")
    except (ValueError, OSError, sqlite3.Error, AttributeError):
        feed.publish_planner_proposal(ident, "error")
        return
    if not feed.publish_planner_auto_result(ident, tool, data):
        feed.publish_planner_proposal(ident, "error")


def revoke_auto_read(engine) -> None:
    pending = getattr(engine, "_planner_auto_running", None)
    engine._planner_auto_running = None
    if pending is not None:
        ident, _intent, cancel, feed, _settings = pending
        cancel.set()
        if feed is getattr(engine, "_visual_feed", None):
            feed.publish_planner_proposal(ident, "cancelled")
