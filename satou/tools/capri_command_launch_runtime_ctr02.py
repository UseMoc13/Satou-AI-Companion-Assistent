"""CTR-02E: registered-app launch adapter authorized by an explicit persistent Settings grant.

This module prepares a closed launch intent from explicit Capri chat text and
dispatches it only when the exact per-command Settings grant, legacy consent,
and live local-tool consent are all present. It never displays UI or accepts
model-generated targets.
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
    ValidatedScope,
)
from satou.tools.capri_command_policy_ctr02 import policy_for
from satou.tools.capri_command_runtime_ctr02 import (
    CommandDispatchReceipt,
    dispatch_authorized_command,
)
from satou.tools.agent_desktop_suite_catalog_h36 import (
    APP_ALIASES,
    TEST_APPS,
    classify as classify_suite,
)

TOOL_ID = "agent_desktop_launch"
_ALLOWED_APPS = frozenset({"notepad", "calculator", "paint"})


@dataclass(frozen=True)
class LaunchCommand:
    """Canonical local intent plus its owner-validated registered-app scope."""
    intent: object
    scope: ValidatedScope
    app_name: str


@dataclass(frozen=True)
class LaunchCommandOutcome:
    status: str
    reason: str
    request_id: str
    data: object | None = None


def prepare_registered_launch(text: object, *, source: str,
                              request_id: str) -> LaunchCommand | None:
    """Resolve only an explicit Capri request for one of three built-in apps."""
    try:
        envelope = parse_command_envelope(
            text, source=source, request_id=request_id,
        )
    except (TypeError, ValueError):
        return None
    if envelope is None:
        return None
    # Use the deterministic local parser, never a model-proposed tool or args.
    intent = classify_suite(text, allow_sequence=False)
    if (intent is None or getattr(intent, "tool_id", None) != TOOL_ID
            or type(getattr(intent, "args", None)) is not tuple
            or len(intent.args) != 1
            or type(intent.args[0]) is not str):
        return None
    app = intent.args[0]
    if app not in _ALLOWED_APPS or app not in TEST_APPS:
        return None
    # The catalog alias table is closed; this rejects unexpected target strings.
    if app not in {value[0] for value in APP_ALIASES.values()}:
        return None
    policy = policy_for(TOOL_ID)
    if (policy is None or policy.approval_mode != "standing_grant"
            or policy.scope_kind != "registered_app"):
        return None
    scope = ValidatedScope(
        kind="registered_app",
        key="app:" + app,
        validated=True,
    )
    return LaunchCommand(intent=intent, scope=scope, app_name=app)


def dispatch_registered_launch(
    command: LaunchCommand,
    *,
    request_id: str,
    source: str,
    settings_provider: Callable[[], object],
    root: str | Path,
) -> LaunchCommandOutcome:
    """Consume a matching one-shot approval, recheck live grants, then dispatch.

    approval_handle must come from VoiceEngine._take_capri_command_approval()
    after the trusted local UI bridge records the user's explicit decision.
    This function never asks a model for targets and never creates approval.
    """
    if (not isinstance(command, LaunchCommand)
            or not callable(settings_provider)):
        return LaunchCommandOutcome(
            "denied", "invalid_launch_command", request_id,
        )
    policy = policy_for(TOOL_ID)
    args = getattr(command.intent, "args", None)
    if (policy is None or policy.approval_mode != "standing_grant"
            or command.scope.kind != policy.scope_kind
            or command.app_name not in _ALLOWED_APPS
            or command.scope.key != "app:" + command.app_name
            or getattr(command.intent, "tool_id", None) != TOOL_ID
            or type(args) is not tuple or args != (command.app_name,)):
        return LaunchCommandOutcome("denied", "launch_policy_or_scope_mismatch", request_id)

    def current_settings():
        try:
            return settings_provider()
        except Exception:
            return None

    def context_provider() -> PermissionContext:
        from satou.tools.capri_local_tool_consent_h36c7b import (
            MODE, TERMS, VERSION, command_granted, granted,
            live_preferences, mode,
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
        legacy_ok = (
            settings is not None
            and granted(settings, TOOL_ID, root=Path(root))
        )
        command_ok = (
            settings is not None
            and command_granted(settings, TOOL_ID, root=Path(root))
        )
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
            scope=command.scope,
        )

    def dispatch(_intent: object) -> object:
        from satou.tools.capri_local_tool_consent_h36c7b import (
            command_granted, execute, granted, mode,
        )
        settings = current_settings()
        if settings is None or mode(settings, root=Path(root)) != "auto":
            raise PermissionError("local_tool_mode_revoked")
        if not granted(settings, TOOL_ID, root=Path(root)):
            raise PermissionError("legacy_consent_revoked")
        if not command_granted(settings, TOOL_ID, root=Path(root)):
            raise PermissionError("command_grant_revoked")
        # execute() performs the existing request_granted and live target checks.
        return execute(
            settings, TOOL_ID, root=Path(root), intent=command.intent,
        )

    receipt: CommandDispatchReceipt = dispatch_authorized_command(
        command.intent,
        request_id=request_id,
        source=source,
        scope=command.scope,
        context_provider=context_provider,
        dispatch=dispatch,
        root=Path(root),
    )
    return LaunchCommandOutcome(
        receipt.status, receipt.reason, receipt.request_id, receipt.result,
    )
