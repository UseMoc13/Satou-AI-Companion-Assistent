"""CTR-02E: chat launch uses the explicit per-command Settings grant.

No per-invocation approval dialog is shown. The runtime adapter re-reads the
live local-tool consent, legacy category grant, and exact command grant before
dispatch, and the executor validates the registered target again.
"""
from __future__ import annotations

from satou.tools.capri_command_launch_runtime_ctr02 import (
    prepare_registered_launch, dispatch_registered_launch,
)
from satou.voice.capri_local_tool_routing_h36c7b import _reply, natural_result


def begin_chat_launch(engine, request_id: str, text: str, feed) -> bool:
    """Dispatch one explicit registered-app request under the saved Settings grant."""
    if (feed is None or feed is not getattr(engine, "_visual_feed", None)
            or getattr(engine.settings, "character_id", "") != "capri"
            or getattr(engine.settings, "assistant_enabled", False) is not True):
        _reply(feed, request_id, "Peluncuran aplikasi belum tersedia. Tidak ada aplikasi yang dibuka.", error=True)
        return True

    command = prepare_registered_launch(text, source="text", request_id=request_id)
    if command is None:
        _reply(feed, request_id, "Target aplikasi tidak cocok dengan daftar aplikasi bawaan yang diizinkan. Tidak ada aplikasi yang dibuka.", error=True)
        return True

    try:
        engine.assistant.memory.audit_tool("agent_desktop_launch", "proposed")
    except Exception:
        _reply(feed, request_id, "Audit izin lokal gagal. Tidak ada aplikasi yang dibuka.", error=True)
        return True

    from satou.settings import ROOT
    try:
        outcome = dispatch_registered_launch(
            command,
            request_id=request_id,
            source="text",
            settings_provider=lambda: engine.settings,
            root=ROOT,
        )
    except Exception:
        outcome = None

    if outcome is None or outcome.status != "dispatched":
        try:
            engine.assistant.memory.audit_tool("agent_desktop_launch", "denied")
        except Exception:
            pass
        _reply(
            feed, request_id,
            "Izin belum aktif atau pemeriksaan target gagal. Aktifkan izin 'agent_desktop_launch' di Settings dan pastikan Local Tool Mode aktif. Tidak ada aplikasi yang dijalankan.",
            error=True,
        )
        return True

    try:
        message = natural_result("agent_desktop_launch", outcome.data, intent=command.intent)
        engine.assistant.memory.audit_tool(
            "agent_desktop_launch",
            "completed" if outcome.data.get("ok") else "failed",
        )
    except Exception:
        _reply(feed, request_id, "Executor memberikan hasil yang tidak dapat diverifikasi.", error=True)
        return True

    _reply(feed, request_id, message, error=not outcome.data.get("ok", False))
    return True


def handle_approval_decision(engine, decision, feed) -> str:
    """Legacy bridge decisions are not used for Settings-granted app launch."""
    return "unavailable"


def finish_deferred_decision(engine) -> str | None:
    """No approval continuation is pending for standing Settings grants."""
    return None


def revoke_chat_launch(engine) -> None:
    """Compatibility no-op: Settings grant revocation is checked at dispatch."""
    engine._capri_command_launch_pending = None
    engine._capri_command_launch_decision_pending = None
