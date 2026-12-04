"""Metadata and handler interface shared by registered desktop tools."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any, ClassVar


class ToolValidationError(ValueError):
    pass


class PermissionTier(StrEnum):
    LOCAL_READ = "local_read"
    LOCAL_WRITE = "local_write"
    SCREEN_CAPTURE = "screen_capture"
    WEB_OUTBOUND = "web_outbound"
    EXTERNAL_WRITE = "external_write"
    APP_ACTION = "app_action"


@dataclass(frozen=True)
class ToolSpec:
    """Legacy CLI-facing summary."""

    name: str
    description: str
    parameter: str
    read_only: bool = True


@dataclass(frozen=True)
class ToolContract:
    tool_id: str
    description: str
    category: str
    permission_tier: PermissionTier
    parameter_schema: dict[str, Any]
    result_schema: dict[str, Any]
    side_effects: tuple[str, ...]
    parameter_summary: str

    def summary(self) -> ToolSpec:
        return ToolSpec(self.tool_id, self.description, self.parameter_summary,
                        read_only=self.permission_tier == PermissionTier.LOCAL_READ)


class BaseTool(ABC):
    """Stateless handler. Callers remain responsible for permission and approval."""

    contract: ClassVar[ToolContract]

    def validate(self, args: dict[str, Any]) -> None:
        """Validate the exact keys for current tools, which use closed schemas."""
        if not isinstance(args, dict):
            raise ToolValidationError("Parameter tool harus JSON object")
        allowed = set(self.contract.parameter_schema["required"])
        if set(args) != allowed:
            expected = ", ".join(sorted(allowed)) or "tanpa parameter"
            raise ToolValidationError(f"Parameter tidak cocok: diharapkan {expected}")

    @abstractmethod
    def run(self, workspace: Path, args: dict[str, Any]) -> dict[str, Any]:
        """Run one operation with validated arguments and return its local result."""
