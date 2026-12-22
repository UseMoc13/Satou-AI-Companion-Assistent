"""Metadata-only permission catalog for CPM-01B.

This module deliberately does not persist grants, approve previews, or execute tools.
Existing permission owners remain authoritative.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from collections.abc import Callable, Mapping


class PermissionCategory(str, Enum):
    LOCAL_INFORMATION = "local_information"
    WORKSPACE = "workspace"
    DESKTOP_OBSERVATION = "desktop_observation"


class PermissionRisk(str, Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


class PermissionKind(str, Enum):
    CAPABILITY_GATE = "capability_gate"
    STANDING_CONSENT = "standing_consent"
    ONE_SHOT_APPROVAL = "one_shot_approval"
    SESSION_CONSENT = "session_consent"


class PermissionAvailability(str, Enum):
    IMPLEMENTED = "implemented"
    CONDITIONAL = "conditional"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True, slots=True)
class PermissionRecord:
    permission_id: str
    title: str
    description: str
    category: PermissionCategory
    risk: PermissionRisk
    permission_kind: PermissionKind
    owner: str
    scope: str
    default_enabled: bool = False
    configurable: bool = False
    availability: PermissionAvailability = PermissionAvailability.IMPLEMENTED
    restart_required_for_grant: bool = False
    bulk_eligible: bool = False


@dataclass(frozen=True, slots=True)
class OwnerPermissionState:
    """A read-only observation supplied by the existing permission owner."""

    configured_enabled: bool
    runtime_available: bool
    restart_required: bool = False

    def __post_init__(self) -> None:
        if type(self.configured_enabled) is not bool:
            raise TypeError("configured_enabled must be bool")
        if type(self.runtime_available) is not bool:
            raise TypeError("runtime_available must be bool")
        if type(self.restart_required) is not bool:
            raise TypeError("restart_required must be bool")


@dataclass(frozen=True, slots=True)
class EffectivePermissionState:
    permission_id: str
    configured_enabled: bool
    runtime_available: bool
    effective_enabled: bool
    restart_required: bool
    state_known: bool


OwnerStateReader = Callable[[], OwnerPermissionState]


# Entries are descriptive mappings to existing owners. No entry is a new grant.
_RECORDS = (
    PermissionRecord(
        "capri.cloud.local.system_status", "Cloud planner: system status",
        "Standing consent for the bounded local system-status read.",
        PermissionCategory.LOCAL_INFORMATION, PermissionRisk.LOW,
        PermissionKind.STANDING_CONSENT,
        "satou.tools.capri_cloud_tool_consent_h36c6d",
        "Capri cloud planner; system_status only",
        configurable=True, restart_required_for_grant=True,
    ),
    PermissionRecord(
        "capri.cloud.local.agent_desktop_status", "Cloud planner: Agent Desktop status",
        "Standing consent for the bounded Agent Desktop readiness check.",
        PermissionCategory.DESKTOP_OBSERVATION, PermissionRisk.LOW,
        PermissionKind.STANDING_CONSENT,
        "satou.tools.capri_cloud_tool_consent_h36c6d",
        "Capri cloud planner; agent_desktop_status only",
        configurable=True, availability=PermissionAvailability.CONDITIONAL,
        restart_required_for_grant=True,
    ),
    PermissionRecord(
        "capri.agent_desktop.readonly", "Capri Agent Desktop read-only tools",
        "Enables the existing bounded Agent Desktop tool palette; each action still needs one-shot approval.",
        PermissionCategory.DESKTOP_OBSERVATION, PermissionRisk.MODERATE,
        PermissionKind.CAPABILITY_GATE,
        "SafeEnvSettings + satou.tools.registry + VoiceEngine",
        "Capri Agent Desktop read-only tool availability only",
        configurable=True, availability=PermissionAvailability.CONDITIONAL,
    ),
    PermissionRecord(
        "satou.tool.local.system_status", "Local system status",
        "One-shot approval for one local system-status preview.",
        PermissionCategory.LOCAL_INFORMATION, PermissionRisk.LOW,
        PermissionKind.ONE_SHOT_APPROVAL, "ToolPermissionGateway",
        "One exact preview; one execution",
    ),
    PermissionRecord(
        "satou.tool.local.workspace_files", "Workspace file listing",
        "One-shot approval for one bounded workspace file-list preview.",
        PermissionCategory.WORKSPACE, PermissionRisk.MODERATE,
        PermissionKind.ONE_SHOT_APPROVAL, "ToolPermissionGateway",
        "One exact preview; one execution",
    ),
    PermissionRecord(
        "satou.tool.local.read_workspace_file", "Read workspace file",
        "One-shot approval for one validated workspace-relative file read.",
        PermissionCategory.WORKSPACE, PermissionRisk.MODERATE,
        PermissionKind.ONE_SHOT_APPROVAL, "ToolPermissionGateway",
        "One exact preview and validated relative path; one execution",
    ),
    PermissionRecord(
        "openhands.tool.local.system_status", "OpenHands: local system status",
        "OpenHands adapter access remains restricted to the existing Satou read-only allowlist and one-shot approval.",
        PermissionCategory.LOCAL_INFORMATION, PermissionRisk.LOW,
        PermissionKind.ONE_SHOT_APPROVAL, "SatouToolAdapter + ToolPermissionGateway",
        "OpenHands session; system_status only",
        availability=PermissionAvailability.CONDITIONAL,
    ),
    PermissionRecord(
        "openhands.tool.local.workspace_files", "OpenHands: workspace file listing",
        "OpenHands adapter access remains restricted to the existing Satou read-only allowlist and one-shot approval.",
        PermissionCategory.WORKSPACE, PermissionRisk.MODERATE,
        PermissionKind.ONE_SHOT_APPROVAL, "SatouToolAdapter + ToolPermissionGateway",
        "OpenHands session; workspace_files only",
        availability=PermissionAvailability.CONDITIONAL,
    ),
    PermissionRecord(
        "openhands.tool.local.read_workspace_file", "OpenHands: read workspace file",
        "OpenHands adapter access remains restricted to the existing Satou read-only allowlist and one-shot approval.",
        PermissionCategory.WORKSPACE, PermissionRisk.MODERATE,
        PermissionKind.ONE_SHOT_APPROVAL, "SatouToolAdapter + ToolPermissionGateway",
        "OpenHands session; validated relative path; one execution",
        availability=PermissionAvailability.CONDITIONAL,
    ),
)


def _validate_records(records: tuple[PermissionRecord, ...]) -> None:
    seen: set[str] = set()
    for record in records:
        if not isinstance(record, PermissionRecord):
            raise TypeError("catalog entries must be PermissionRecord instances")
        if (not record.permission_id or record.permission_id.strip() != record.permission_id
                or any(ch.isspace() for ch in record.permission_id)):
            raise ValueError("permission IDs must be non-empty exact tokens")
        if record.permission_id in seen:
            raise ValueError("duplicate permission ID")
        seen.add(record.permission_id)
        for field_name in ("title", "description", "owner", "scope"):
            value = getattr(record, field_name)
            if type(value) is not str or not value.strip():
                raise ValueError(f"{field_name} must be non-empty text")
        if not isinstance(record.category, PermissionCategory):
            raise TypeError("category must be PermissionCategory")
        if not isinstance(record.risk, PermissionRisk):
            raise TypeError("risk must be PermissionRisk")
        if not isinstance(record.permission_kind, PermissionKind):
            raise TypeError("permission_kind must be PermissionKind")
        if not isinstance(record.availability, PermissionAvailability):
            raise TypeError("availability must be PermissionAvailability")
        if type(record.default_enabled) is not bool or type(record.configurable) is not bool:
            raise TypeError("permission flags must be bool")
        if type(record.restart_required_for_grant) is not bool or type(record.bulk_eligible) is not bool:
            raise TypeError("permission flags must be bool")
        if record.default_enabled:
            raise ValueError("new catalog records must default OFF")
        if record.bulk_eligible:
            raise ValueError("bulk operations are not supported by CPM-01B metadata catalog")
        if record.permission_kind is PermissionKind.ONE_SHOT_APPROVAL and record.configurable:
            raise ValueError("one-shot approvals cannot be configured as standing grants")


class PermissionCatalog:
    """Immutable, exact-ID metadata catalog with fail-closed read-only snapshots."""

    def __init__(
        self,
        records: tuple[PermissionRecord, ...] = _RECORDS,
        state_readers: Mapping[str, OwnerStateReader] | None = None,
    ) -> None:
        frozen_records = tuple(records)
        _validate_records(frozen_records)
        self._records = frozen_records
        self._by_id = MappingProxyType({item.permission_id: item for item in frozen_records})
        readers = dict(state_readers or {})
        if any(key not in self._by_id or not callable(reader)
               for key, reader in readers.items()):
            raise ValueError("state readers must target known IDs and be callable")
        self._state_readers = MappingProxyType(readers)

    def list_permissions(self) -> tuple[PermissionRecord, ...]:
        return self._records

    def get(self, permission_id: str) -> PermissionRecord:
        if type(permission_id) is not str or permission_id not in self._by_id:
            raise KeyError("unknown permission ID")
        return self._by_id[permission_id]

    def snapshot(self) -> tuple[EffectivePermissionState, ...]:
        result = []
        for record in self._records:
            reader = self._state_readers.get(record.permission_id)
            if reader is None:
                result.append(EffectivePermissionState(
                    record.permission_id, False, False, False,
                    record.restart_required_for_grant, False))
                continue
            try:
                state = reader()
                if not isinstance(state, OwnerPermissionState):
                    raise TypeError("invalid owner state")
            except Exception:
                # A broken or unavailable owner never produces an allow decision.
                result.append(EffectivePermissionState(
                    record.permission_id, False, False, False,
                    record.restart_required_for_grant, False))
                continue
            result.append(EffectivePermissionState(
                record.permission_id,
                state.configured_enabled,
                state.runtime_available,
                state.configured_enabled and state.runtime_available,
                state.restart_required or (
                    state.configured_enabled and record.restart_required_for_grant),
                True,
            ))
        return tuple(result)
