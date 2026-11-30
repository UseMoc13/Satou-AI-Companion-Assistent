"""H36-C6C: Python-owned GUI planner review -> Groq proposal -> display.

This is ONLY a bridge for an explicit, fixed /plan GUI intent. It cannot
execute tools or grant approval. Model output is an untrusted enum and must
later be separately reviewed by the existing GUI ToolPermissionGateway.
No source window, UI tree, screenshot, private chat, memory or file is read.
"""
from __future__ import annotations

import threading
import time
import uuid

from satou.desktop_bridge.planner_gui_h36c6c import (
    PlannerPacket, OwnerReview, _TTL_SECONDS,
)
from satou.tools.capri_groq_planner_shadow_h36c6a import synthetic_expected
from satou.tools.capri_reviewed_intent_h36c6b import (
    ReviewedIntent, reviewed_messages, validate_reviewed_proposal,
)


def _flags(settings) -> bool:
    return (
        getattr(settings, "character_id", "") == "capri"
        and getattr(settings, "assistant_enabled", False) is True
        and getattr(settings, "capri_groq_planner_shadow_enabled", False) is True
        and getattr(settings, "capri_groq_reviewed_shadow_enabled", False) is True
        and getattr(settings, "capri_groq_gui_planner_enabled", False) is True
    )


def _available(engine, feed, *, require_idle: bool) -> bool:
    if (feed is None or feed is not getattr(engine, "_visual_feed", None)
            or getattr(feed, "_closed", True)
            or not _flags(engine.settings)
            or getattr(getattr(engine, "_managed_gesture_session", None),
                       "session_id", None) is not None
            or getattr(engine, "_pc_action_preparing", None) is not None
            or getattr(engine, "_pc_action_pending", None) is not None
            or getattr(engine, "_pc_action_running", None) is not None
            or getattr(engine, "_avatar_tool", None) is not None
            or getattr(engine, "_planner_auto_running", None) is not None):
        return False
    if require_idle:
        return (getattr(engine, "_voice_ready", False) is True
                and engine._workspace_idle())
    return True


def _tool_available(settings, intent: str) -> bool:
    from satou.core.capri_tool_shadow_cli_h36c6a import _catalog
    try:
        return synthetic_expected(intent) in _catalog(settings)
    except (TypeError, ValueError, OSError, RuntimeError):
        return False


def _preview_intent(intent: str) -> str:
    # Exact source-owned canonical text; no literal GUI or user text is used
    # to form this provider payload.
    return reviewed_messages(ReviewedIntent(
        "ready", intent, "closed_grammar"))[-1]["content"]


def _publish_error(feed, request_id: str, state: str):
    feed.publish_planner_review(request_id, state)


def handle_gui_planner(engine, payload):
    """Runs ONLY on VoiceEngine's authoritative single owner event loop."""
    if (type(payload) is not tuple or len(payload) != 2
            or type(payload[0]) is not PlannerPacket):
        return
    event, feed = payload
    if feed is None or feed is not getattr(engine, "_visual_feed", None):
        return
    if event.kind == "review":
        existing = getattr(engine, "_planner_gui_review", None)
        if existing is not None and time.monotonic() >= existing[0].expires_at:
            engine._planner_gui_review = None
            feed.publish_planner_proposal(existing[0].request_id, "cancelled")
        if not _flags(engine.settings):
            _publish_error(feed, event.request_id, "off")
            return
        if (getattr(engine, "_planner_gui_review", None) is not None
                or getattr(engine, "_planner_gui_running", None) is not None
                or not _available(engine, feed, require_idle=True)):
            _publish_error(feed, event.request_id, "busy")
            return
        if not _tool_available(engine.settings, event.intent):
            _publish_error(feed, event.request_id, "off")
            return
        from satou.tools.capri_cloud_tool_consent_h36c6d import is_preapproved
        from satou.voice.capri_standing_auto_h36c6d import budget_available
        if (is_preapproved(engine.settings, event.intent)
                and budget_available(engine)):
            _start_groq(engine, event.request_id, event.intent,
                        feed, engine.settings, standing=True)
            return
        try:
            canonical = _preview_intent(event.intent)
            token = uuid.uuid4().hex
            pending = OwnerReview(
                event.request_id, token, event.intent,
                time.monotonic() + _TTL_SECONDS)
        except (ValueError, TypeError, PermissionError):
            _publish_error(feed, event.request_id, "invalid")
            return
        engine._planner_gui_review = (pending, feed, engine.settings)
        if not feed.publish_planner_review(
                event.request_id, "ready", intent=event.intent,
                token=token, canonical=canonical):
            engine._planner_gui_review = None
        return

    if event.kind != "decision":
        return
    saved = getattr(engine, "_planner_gui_review", None)
    if saved is None:
        # No matching pending user-reviewed request: never infer approval.
        return
    review, old_feed, settings = saved
    if review.request_id != event.request_id or old_feed is not feed:
        return
    engine._planner_gui_review = None  # single-use even if token is wrong
    if not review.valid(
            now=time.monotonic(), request_id=event.request_id,
            token=event.token):
        feed.publish_planner_proposal(event.request_id, "rejected")
        return
    if not event.accepted:
        feed.publish_planner_proposal(event.request_id, "cancelled")
        return
    if (engine.settings is not settings
            or not _available(engine, feed, require_idle=True)
            or not _tool_available(settings, review.intent)):
        feed.publish_planner_proposal(event.request_id, "rejected")
        return
    _start_groq(engine, review.request_id, review.intent, feed,
                settings, standing=False)


def _start_groq(engine, request_id, intent, feed, settings, *,
                standing: bool) -> None:
    from satou.voice.engine import VoicePhase
    cancel = threading.Event()
    engine._cancel = cancel
    engine.phase = VoicePhase.PROCESSING
    engine._planner_gui_running = (
        request_id, intent, cancel, feed, settings, standing)
    engine._planner_gui_delivery = None
    engine._worker = threading.Thread(
        target=_groq_proposal_worker,
        args=(engine, request_id, intent, feed, settings, cancel),
        daemon=True, name="capri-reviewed-groq-proposal")
    engine._worker.start()


def _groq_proposal_worker(engine, request_id: str, intent: str,
                          feed, settings, cancel: threading.Event):
    stage = "error"
    tool_id = ""
    try:
        if not cancel.is_set():
            from satou.providers.groq_reviewed_shadow_h36c6b import (
                request_reviewed_shadow,
            )
            expected = synthetic_expected(intent)
            review = ReviewedIntent("ready", intent, "closed_grammar")
            data = request_reviewed_shadow(
                review, (expected,), feature_opt_in=True,
                per_request_consent=True)
            if not cancel.is_set():
                outcome, proposed, _ = validate_reviewed_proposal(
                    review, data, (expected,))
                stage = outcome if outcome in {
                    "suggested", "no_proposal", "rejected"} else "rejected"
                tool_id = proposed if stage == "suggested" else ""
    except (ValueError, TypeError, PermissionError, OSError, RuntimeError):
        # Provider errors and malformed proposals are not sent to GUI or
        # local tools; only fixed generic status is returned.
        stage, tool_id = "error", ""
    finally:
        engine.events.put(("gui_planner_complete",
                           (request_id, intent, stage, tool_id,
                            feed, settings, cancel)))
        engine.events.put(("done", cancel))


def finish_gui_planner(engine, payload):
    """Owner event-loop callback; never approve or execute a tool."""
    if type(payload) is not tuple or len(payload) != 7:
        return
    request_id, intent, stage, tool_id, feed, settings, cancel = payload
    pending = getattr(engine, "_planner_gui_running", None)
    if (pending is None or pending != (
            request_id, intent, cancel, feed, settings, pending[5])
            or engine._cancel is not cancel or cancel.is_set()):
        return
    standing = pending[5]
    engine._planner_gui_running = None
    if (engine.settings is not settings
            or not _available(engine, feed, require_idle=False)):
        engine._planner_gui_delivery = (
            request_id, intent, "rejected", "", feed, settings,
            cancel, standing)
        return
    if (stage not in {"suggested", "no_proposal", "rejected", "error"}
            or stage == "suggested" and (
                tool_id != synthetic_expected(intent)
                or not _tool_id_in_current_registry(settings, tool_id))
            or stage != "suggested" and tool_id):
        stage, tool_id = "rejected", ""
    engine._planner_gui_delivery = (
        request_id, intent, stage, tool_id, feed, settings,
        cancel, standing)


def _tool_id_in_current_registry(settings, tool_id: str) -> bool:
    from satou.core.capri_tool_shadow_cli_h36c6a import _catalog
    try:
        return tool_id in _catalog(settings)
    except (ValueError, TypeError, RuntimeError, OSError):
        return False


def deliver_gui_planner(engine):
    """Publish only once, after VoiceEngine has returned to IDLE."""
    pending = getattr(engine, "_planner_gui_delivery", None)
    engine._planner_gui_delivery = None
    if pending is None:
        return
    request_id, intent, stage, tool_id, feed, settings, cancel, standing = pending
    if (engine._cancel is not cancel or cancel.is_set()
            or engine.settings is not settings
            or getattr(engine.phase, "value", None) != "idle"
            or not _available(engine, feed, require_idle=False)):
        return
    if stage == "suggested" and (
            tool_id != synthetic_expected(intent)
            or not _tool_id_in_current_registry(settings, tool_id)):
        stage, tool_id = "rejected", ""
    if standing and stage == "suggested":
        from satou.voice.capri_standing_auto_h36c6d import start_auto_read
        if start_auto_read(
                engine, request_id=request_id, intent=intent, feed=feed,
                settings=settings, cancel=cancel):
            return
        feed.publish_planner_proposal(request_id, "rejected")
        return
    feed.publish_planner_proposal(request_id, stage, tool_id)


def revoke_gui_planner(engine):
    """Cancel an unconfirmed review or in-flight proposal on STOP/takeover."""
    review = getattr(engine, "_planner_gui_review", None)
    engine._planner_gui_review = None
    if review is not None:
        token, feed, _ = review
        if feed is getattr(engine, "_visual_feed", None):
            feed.publish_planner_proposal(token.request_id, "cancelled")
    running = getattr(engine, "_planner_gui_running", None)
    engine._planner_gui_running = None
    if running is not None:
        ident, _intent, cancel, feed, _settings, _standing = running
        cancel.set()
        if feed is getattr(engine, "_visual_feed", None):
            feed.publish_planner_proposal(ident, "cancelled")
    engine._planner_gui_delivery = None
