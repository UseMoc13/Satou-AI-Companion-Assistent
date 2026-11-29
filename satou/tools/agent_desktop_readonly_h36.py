"""H36: opt-in Capri GUI tools for locally scoped Agent Desktop observation.

No arbitrary apps, UI refs, screenshots, typed text, clipboard, execution,
model planning, or cloud transport. Existing AvatarToolMenu preview/decision
is the only live GUI entry. The default SafeToolRegistry remains unchanged.
"""
from __future__ import annotations

import sys

from satou.tools.contracts import BaseTool, PermissionTier, ToolContract

_PROBE_CODES = frozenset({
    "read_only_ok", "not_installed", "timeout", "spawn_failed",
    "command_failed", "invalid_output",
})
_OBSERVE_CODES = _PROBE_CODES | frozenset({
    "lease_revoked", "incomplete_snapshot",
})


def capri_agent_desktop_enabled(settings) -> bool:
    """Settings flag is not consent: the Avatar tool preview must still be approved."""
    return (getattr(settings, "character_id", "") == "capri"
            and getattr(settings, "assistant_enabled", False) is True
            and getattr(settings, "capri_agent_desktop_tools_enabled", False) is True)


class _AgentDesktopStatus(BaseTool):
    contract = ToolContract(
        tool_id="agent_desktop_status",
        description="Periksa kesiapan Agent Desktop lokal tanpa membaca layar",
        category="desktop",
        permission_tier=PermissionTier.LOCAL_READ,
        parameter_schema={"type": "object", "properties": {},
                          "required": [], "additionalProperties": False},
        result_schema={"type": "object", "properties": {
            "ready": {"type": "boolean"}, "reason": {"type": "string"}},
            "required": ["ready", "reason"], "additionalProperties": False},
        side_effects=(),
        parameter_summary="tidak ada",
    )

    def run(self, workspace, args):
        if sys.platform != "win32":
            return {"ready": False, "reason": "unsupported_platform"}
        from satou.control.agent_desktop_probe_c16 import probe_agent_desktop
        probe = probe_agent_desktop("status")
        reason = probe.reason if probe.reason in _PROBE_CODES else "invalid_output"
        return {"ready": probe.ready is True and reason == "read_only_ok",
                "reason": reason}


class _AgentDesktopNotepadSummary(BaseTool):
    contract = ToolContract(
        tool_id="agent_desktop_notepad_summary",
        description="Baca hanya jumlah elemen UI Notepad lokal (tanpa isi teks)",
        category="desktop",
        permission_tier=PermissionTier.LOCAL_READ,
        parameter_schema={"type": "object", "properties": {},
                          "required": [], "additionalProperties": False},
        result_schema={"type": "object", "properties": {
            "ok": {"type": "boolean"}, "element_count": {"type": "integer"},
            "reason": {"type": "string"}},
            "required": ["ok", "element_count", "reason"], "additionalProperties": False},
        side_effects=(),
        parameter_summary="tidak ada",
    )

    def run(self, workspace, args):
        if sys.platform != "win32":
            return {"ok": False, "element_count": 0, "reason": "unsupported_platform"}
        from satou.control.agent_desktop_observer_c16 import (
            ObservationKind, observe_notepad,
        )
        from satou.control.desktop_input_lock_g7 import (
            InputLockDenied, run_with_input_lock,
        )
        from satou.control.exclusive_modes_c16 import (
            ControlMode, ExclusiveControl, NextStep,
        )

        def one_read():
            owner = ExclusiveControl()
            owner.request(ControlMode.PC)
            lease = owner.acknowledge_started(ControlMode.PC)
            try:
                return observe_notepad(ObservationKind.SNAPSHOT,
                                       control=owner, lease=lease)
            finally:
                if owner.fail_closed() is NextStep.STOP_OLD:
                    owner.acknowledge_stopped(ControlMode.PC)

        try:
            observation = run_with_input_lock(one_read)
        except InputLockDenied:
            return {"ok": False, "element_count": 0, "reason": "desktop_input_busy"}
        except (OSError, ValueError, RuntimeError, PermissionError):
            return {"ok": False, "element_count": 0, "reason": "observation_failed"}

        reason = observation.reason if observation.reason in _OBSERVE_CODES else "invalid_output"
        ok = (observation.ok is True and reason == "read_only_ok"
              and type(observation.count) is int and 0 <= observation.count <= 20_000)
        return {"ok": ok, "element_count": observation.count if ok else 0,
                "reason": reason if reason != "read_only_ok" or ok else "invalid_output"}


DESKTOP_READONLY_HANDLERS = (_AgentDesktopStatus(), _AgentDesktopNotepadSummary())
