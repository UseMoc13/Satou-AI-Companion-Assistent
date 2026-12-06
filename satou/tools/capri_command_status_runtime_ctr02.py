"""CTR-02D3A: owner-side, read-only system-status command adapter.

This is the first narrow runtime adapter. It accepts only an explicit Capri
prefix and a fixed status phrase, then passes through the existing CTR-02D
authorization gate. It does not handle arbitrary desktop commands, targets,
model proposals, gestures, or workflows.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from satou.tools.capri_command_envelope_ctr02 import parse_command_envelope
from satou.tools.capri_command_permission_ctr02 import (
    CommandGrantEvidence,
    LegacyGrantEvidence,
    PermissionContext,
)
from satou.tools.capri_command_policy_ctr02 import policy_for
from satou.tools.capri_command_runtime_ctr02 import (
    CommandDispatchReceipt,
    dispatch_authorized_command,
)

TOOL_ID = "system_status"
_STATUS_PHRASES = frozenset({
    "cek status sistem",
    "periksa status sistem",
    "cek kondisi sistem",
})


@dataclass(frozen=True)
class _SystemStatusIntent:
    """Closed canonical intent; no model-controlled arguments or target."""
    tool_id: str = TOOL_ID


@dataclass(frozen=True)
class StatusCommandOutcome:
    status: str
    reason: str
    request_id: str
    data: object | None = None


def dispatch_status_command(
    text: object,
    *,
    source: str,
    request_id: str,
    settings_provider: Callable[[], object],
    root: str | Path,
) -> StatusCommandOutcome:
    """Dispatch one explicit read-only status request through CTR-02D.

    source, request_id, and settings_provider must be supplied by the trusted
    local owner adapter, never copied from model-generated arguments. The
    provider is called again while building permission context and immediately
    before the local registry dispatch.
    """
    if not callable(settings_provider):
        return StatusCommandOutcome("denied", "settings_provider_unavailable", request_id)

    try:
        envelope = parse_command_envelope(
            text, source=source, request_id=request_id,
        )
    except (TypeError, ValueError):
        return StatusCommandOutcome("abstained", "invalid_command_envelope", request_id)
    if envelope is None:
        return StatusCommandOutcome("abstained", "not_an_explicit_capri_command", request_id)
    if envelope.command_text not in _STATUS_PHRASES:
        return StatusCommandOutcome("abstained", "command_outside_d3a_allowlist", request_id)

    intent = _SystemStatusIntent()
    policy = policy_for(TOOL_ID)
    if policy is None or policy.scope_kind != "none" or policy.approval_mode != "standing_grant":
        return StatusCommandOutcome("denied", "status_policy_mismatch", request_id)

    def current_settings():
        try:
            return settings_provider()
        except Exception:
            return None

    def context_provider() -> PermissionContext:
        from satou.tools.capri_local_tool_consent_h36c7b import (
            MODE, TERMS, VERSION, command_granted, granted, live_preferences, mode,
        )
        settings = current_settings()
        live = live_preferences(Path(root))
        live_ok = bool(
            settings is not None
            and live is not None
            and live.get(MODE) == "auto"
            and live.get(TERMS) == VERSION
            and mode(settings, root=Path(root)) == "auto"
        )
        legacy_ok = settings is not None and granted(settings, TOOL_ID, root=Path(root))
        command_ok = settings is not None and command_granted(settings, TOOL_ID, root=Path(root))
        return PermissionContext(
            source=source,
            request_id=request_id,
            live=live_ok,
            legacy_consent=LegacyGrantEvidence(
                legacy_ok, policy.legacy_grant_group,
            ),
            command_grant=CommandGrantEvidence(
                command_ok, policy.command_grant_key,
                policy.command_grant_version,
            ),
            scope=None,
        )

    def dispatch(_intent: object) -> object:
        from satou.tools.capri_local_tool_consent_h36c7b import (
            command_granted, execute, granted,
        )
        settings = current_settings()
        if settings is None:
            raise PermissionError("settings_unavailable")
        if not granted(settings, TOOL_ID, root=Path(root)):
            raise PermissionError("legacy_consent_revoked")
        if not command_granted(settings, TOOL_ID, root=Path(root)):
            raise PermissionError("command_grant_revoked")
        return execute(settings, TOOL_ID, root=Path(root))

    receipt: CommandDispatchReceipt = dispatch_authorized_command(
        intent,
        request_id=request_id,
        source=source,
        scope=None,
        context_provider=context_provider,
        dispatch=dispatch,
        root=Path(root),
    )
    return StatusCommandOutcome(
        receipt.status, receipt.reason, receipt.request_id, receipt.result,
    )
