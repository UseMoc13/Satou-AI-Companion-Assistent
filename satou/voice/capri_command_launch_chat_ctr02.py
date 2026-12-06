"""CTR-02D3D: trusted chat-to-owner continuation for registered app launch."""
from __future__ import annotations

from satou.tools.capri_command_launch_runtime_ctr02 import (
    prepare_registered_launch, dispatch_registered_launch,
)
from satou.voice.capri_local_tool_routing_h36c7b import _reply, natural_result


def begin_chat_launch(engine, request_id: str, text: str, feed) -> bool:
    """Begin an explicit one-app launch approval without dispatching on the chat worker."""
    if (feed is None or feed is not getattr(engine, "_visual_feed", None)
            or getattr(engine.settings, "character_id", "") != "capri"
            or getattr(engine.settings, "assistant_enabled", False) is not True
            or getattr(engine, "_capri_command_launch_pending", None) is not None):
        _reply(feed, request_id, "Peluncuran aplikasi belum tersedia. Tidak ada aplikasi yang dibuka.", error=True)
        return True
    command = prepare_registered_launch(text, source="text", request_id=request_id)
    if command is None:
        _reply(feed, request_id, "Target aplikasi tidak cocok dengan daftar aplikasi bawaan yang diizinkan. Tidak ada aplikasi yang dibuka.", error=True)
        return True
    bridge = getattr(engine, "_capri_command_approval_bridge", None)
    root = getattr(feed, "project_root", None)
    if bridge is None or root is None:
        _reply(feed, request_id, "Dialog persetujuan lokal tidak tersedia. Tidak ada aplikasi yang dibuka.", error=True)
        return True
    try:
        engine.assistant.memory.audit_tool("agent_desktop_launch", "proposed")
    except (AttributeError, ValueError, OSError):
        _reply(feed, request_id, "Audit izin lokal gagal. Tidak ada aplikasi yang dibuka.", error=True)
        return True
    engine._capri_command_launch_begin_request = request_id
    try:
        approval_id = engine._begin_capri_command_approval(
            request_id=request_id, tool_id="agent_desktop_launch",
            scope=command.scope, ttl_seconds=30,
        )
    finally:
        engine._capri_command_launch_begin_request = None
    if approval_id is None:
        _reply(feed, request_id, "Dialog persetujuan tidak dapat dibuka. Tidak ada aplikasi yang dijalankan.", error=True)
        return True
    engine._capri_command_launch_pending = (
        request_id, command, feed, engine.settings, approval_id,
    )
    _reply(
        feed, request_id,
        "Aku meminta izin untuk membuka " + command.app_name.capitalize()
        + ". Konfirmasi melalui dialog Capri di desktop. Belum ada aplikasi yang dibuka.",
    )
    return True


def handle_approval_decision(engine, decision, feed) -> str:
    """Defer a fast UI decision until the chat worker has returned to owner idle."""
    pending = getattr(engine, "_capri_command_launch_pending", None)
    if pending is None or feed is not getattr(engine, "_visual_feed", None):
        return "unavailable"
    if engine.phase.name != "IDLE" or (
            engine._worker is not None and engine._worker.is_alive()):
        engine._capri_command_launch_decision_pending = (decision, feed)
        return "deferred"
    return _finish_decision(engine, decision, feed)


def finish_deferred_decision(engine) -> str | None:
    item = getattr(engine, "_capri_command_launch_decision_pending", None)
    if item is None:
        return None
    if engine.phase.name != "IDLE" or (
            engine._worker is not None and engine._worker.is_alive()):
        return None
    engine._capri_command_launch_decision_pending = None
    decision, feed = item
    return _finish_decision(engine, decision, feed)


def _finish_decision(engine, decision, feed) -> str:
    pending = getattr(engine, "_capri_command_launch_pending", None)
    bridge = getattr(engine, "_capri_command_approval_bridge", None)
    if pending is None or bridge is None or feed is not getattr(engine, "_visual_feed", None):
        return "unavailable"
    request_id, command, expected_feed, settings, approval_id = pending
    if expected_feed is not feed or getattr(feed, "_closed", True) is not False:
        _cancel(engine, request_id)
        return "unavailable"
    if getattr(decision, "approval_id", None) != approval_id:
        return "unavailable"
    status = bridge.decide(decision, feed=feed)
    if status != "recorded":
        engine._capri_command_launch_pending = None
        if status == "denied":
            _reply(feed, request_id, "Kamu membatalkan izin. Tidak ada aplikasi yang dibuka.")
            try:
                engine.assistant.memory.audit_tool("agent_desktop_launch", "denied")
            except Exception:
                pass
        else:
            _reply(feed, request_id, "Persetujuan tidak berlaku atau kedaluwarsa. Tidak ada aplikasi yang dibuka.", error=True)
        return status
    handle = engine._take_capri_command_approval(request_id)
    if handle is None:
        engine._capri_command_launch_pending = None
        _reply(feed, request_id, "Persetujuan tidak dapat digunakan lagi. Tidak ada aplikasi yang dibuka.", error=True)
        return "unavailable"
    from satou.settings import ROOT
    try:
        engine.assistant.memory.audit_tool("agent_desktop_launch", "approved")
    except Exception:
        from satou.tools.capri_command_approval_ctr02 import revoke_approval
        revoke_approval(handle, root=ROOT)
        engine._capri_command_launch_pending = None
        _reply(feed, request_id, "Audit persetujuan gagal. Tidak ada aplikasi yang dibuka.", error=True)
        return "unavailable"
    if (engine.settings is not settings or getattr(settings, "character_id", "") != "capri"
            or getattr(settings, "assistant_enabled", False) is not True
            or engine.phase.name != "IDLE"
            or (engine._worker is not None and engine._worker.is_alive())):
        from satou.tools.capri_command_approval_ctr02 import revoke_approval
        revoke_approval(handle, root=ROOT)
        engine._capri_command_launch_pending = None
        _reply(feed, request_id, "Sesi berubah sebelum peluncuran. Tidak ada aplikasi yang dibuka.", error=True)
        return "unavailable"
    try:
        outcome = dispatch_registered_launch(
            command, request_id=request_id, source="text",
            approval_handle=handle,
            settings_provider=lambda: engine.settings, root=ROOT,
        )
    except Exception:
        outcome = None
    engine._capri_command_launch_pending = None
    if outcome is None or outcome.status != "dispatched":
        try:
            engine.assistant.memory.audit_tool("agent_desktop_launch", "failed")
        except Exception:
            pass
        _reply(feed, request_id, "Izin atau pemeriksaan target gagal. Aplikasi tidak dilaporkan berhasil dibuka.", error=True)
        return "denied"
    try:
        message = natural_result("agent_desktop_launch", outcome.data, intent=command.intent)
        engine.assistant.memory.audit_tool(
            "agent_desktop_launch",
            "completed" if outcome.data.get("ok") else "failed",
        )
    except Exception:
        _reply(feed, request_id, "Executor memberikan hasil yang tidak dapat diverifikasi.", error=True)
        return "failed"
    _reply(feed, request_id, message, error=not outcome.data.get("ok", False))
    return "dispatched"


def _cancel(engine, request_id: str) -> None:
    cancel = getattr(engine, "_cancel_capri_command_approval", None)
    if callable(cancel):
        cancel(request_id)
    engine._capri_command_launch_pending = None
    engine._capri_command_launch_decision_pending = None


def revoke_chat_launch(engine) -> None:
    pending = getattr(engine, "_capri_command_launch_pending", None)
    if pending is not None:
        _cancel(engine, pending[0])
    else:
        engine._capri_command_launch_decision_pending = None
