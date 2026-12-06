"""CTR-02C1: canonical per-command policy metadata.

This catalog is descriptive policy, not a grant or approval token. Existing
versioned local consent remains a prerequisite; later runtime integration must
also require the command-specific grant and approval mode declared here.
"""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping


POLICY_VERSION = "ctr02-command-policy-v1"
TEXT_SOURCES = frozenset({"voice", "text", "dock"})


@dataclass(frozen=True)
class CommandPolicy:
    tool_id: str
    risk_tier: str
    allowed_sources: frozenset[str]
    legacy_grant_group: str
    command_grant_key: str
    command_grant_version: str
    scope_kind: str
    approval_mode: str


@dataclass(frozen=True)
class PolicyCheck:
    accepted: bool
    reason: str
    policy: CommandPolicy | None = None


def _slug(tool_id: str) -> str:
    return tool_id.upper().replace("-", "_")


def _policy(tool_id: str, group: str, *, risk: str = "read_only",
            scope: str = "none", approval: str = "standing_grant",
            sources: frozenset[str] = TEXT_SOURCES) -> CommandPolicy:
    return CommandPolicy(
        tool_id=tool_id,
        risk_tier=risk,
        allowed_sources=sources,
        legacy_grant_group=group,
        command_grant_key="SATOU_CAPRI_COMMAND_" + _slug(tool_id),
        command_grant_version=POLICY_VERSION,
        scope_kind=scope,
        approval_mode=approval,
    )


def _build_catalog() -> dict[str, CommandPolicy]:
    from satou.tools.agent_desktop_inventory_h36d2 import TOOL_ID
    from satou.tools.agent_desktop_suite_catalog_h36 import SPECS

    catalog: dict[str, CommandPolicy] = {}
    for tool_id, spec in SPECS.items():
        group = spec.group
        risk, scope, approval = "sensitive", "unknown", "fresh"

        if group == "discovery":
            risk, scope, approval = "read_only", "local_inventory", "standing_grant"
        elif group == "windows":
            risk, scope, approval = "reversible", "registered_app", "standing_grant"
        elif group == "registered_window":
            risk, scope, approval = "reversible", "registered_app_window", "standing_grant"
        elif group == "app_launch":
            risk, scope, approval = "reversible", "registered_app", "one_shot"
        elif group == "interaction":
            risk, scope, approval = "sensitive", "registered_app_element", "one_shot"
        elif group == "observe":
            risk, scope, approval = "sensitive", "registered_app_element", "one_shot"
        elif group == "capture":
            risk, scope, approval = "sensitive", "registered_app_window", "one_shot"
        elif group == "clipboard":
            risk, scope, approval = "sensitive", "clipboard_text", "one_shot"
        elif group == "notifications":
            risk, scope, approval = "sensitive", "notification_item", "one_shot"
        elif group == "physical":
            risk, scope, approval = "sensitive", "registered_app_element", "one_shot"
        elif group == "browser":
            risk, scope, approval = "sensitive", "allowlisted_browser_destination", "one_shot"
        elif group in {"orchestration", "task_plan"}:
            risk, scope, approval = "sensitive", "bounded_workflow", "plan"

        catalog[tool_id] = _policy(
            tool_id, group, risk=risk, scope=scope, approval=approval
        )

    # Group membership alone is not enough to infer the command's risk.
    # These overrides prevent a broad "windows" grant from treating close or
    # app launch as equivalent to reversible window presentation controls.
    overrides = {
        "agent_desktop_launch": ("reversible", "registered_app", "standing_grant"),
        "agent_desktop_close_app": ("sensitive", "registered_app", "one_shot"),
        "agent_desktop_open_system_surface": ("reversible", "system_surface", "one_shot"),
        "agent_desktop_read_notepad": ("sensitive", "registered_app_content", "one_shot"),
        "agent_desktop_get": ("sensitive", "registered_app_element_content", "one_shot"),
        "agent_desktop_snapshot": ("sensitive", "registered_app_ui", "one_shot"),
    }
    for tool_id, (risk, scope, approval) in overrides.items():
        if tool_id in catalog:
            catalog[tool_id] = _policy(
                tool_id, catalog[tool_id].legacy_grant_group,
                risk=risk, scope=scope, approval=approval
            )

    legacy = {
        "system_status": ("system_status", "read_only", "none", "standing_grant"),
        "agent_desktop_status": ("agent", "read_only", "local_inventory", "standing_grant"),
        "agent_desktop_notepad_summary": ("notepad", "read_only", "registered_app", "standing_grant"),
        TOOL_ID: ("inventory", "read_only", "local_inventory", "standing_grant"),
    }
    for tool_id, (group, risk, scope, approval) in legacy.items():
        catalog[tool_id] = _policy(
            tool_id, group, risk=risk, scope=scope, approval=approval
        )
    return catalog


CATALOG: Mapping[str, CommandPolicy] = MappingProxyType(_build_catalog())


def policy_for(tool_id: object) -> CommandPolicy | None:
    if type(tool_id) is not str:
        return None
    return CATALOG.get(tool_id)


def check_source(intent: object, source: object) -> PolicyCheck:
    """Check known command + modality only; never claims consent or approval."""
    tool_id = getattr(intent, "tool_id", None)
    policy = policy_for(tool_id)
    if policy is None:
        return PolicyCheck(False, "unknown_command")
    if type(source) is not str or source not in policy.allowed_sources:
        return PolicyCheck(False, "source_not_allowed", policy)
    return PolicyCheck(True, "policy_metadata_resolved", policy)
