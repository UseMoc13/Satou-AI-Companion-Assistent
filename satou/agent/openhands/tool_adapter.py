"""Fail-closed adapter from OpenHands proposals to Satou's read-only registry.

This module deliberately does not import OpenHands. SDK-specific tool definitions
can call this adapter, while Satou remains the authority for approval and execution.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Callable

from satou.tools.registry import SafeToolRegistry


_ALLOWED_READ_TOOLS = frozenset({
    "system_status",
    "workspace_files",
    "read_workspace_file",
})


class ToolApprovalRequired(PermissionError):
    """Raised when Satou has not explicitly approved a proposed tool call."""


@dataclass(frozen=True)
class ToolApprovalRequest:
    tool_id: str
    arguments: dict[str, Any]
    permission_tier: str
    side_effects: tuple[str, ...]


ApprovalCallback = Callable[[ToolApprovalRequest], bool]


class SatouToolAdapter:
    """Expose only approved read-only Satou tools to a trusted SDK-side caller.

    The adapter is not an approval UI. The application must inject a callback
    that obtains an explicit decision from Satou's permission/approval layer.
    Missing callbacks, non-True decisions, unknown tools, and non-read-only
    contracts all fail closed.
    """

    def __init__(
        self,
        registry: SafeToolRegistry,
        *,
        approve: ApprovalCallback | None,
        allowed_tools: frozenset[str] = _ALLOWED_READ_TOOLS,
    ) -> None:
        if not isinstance(registry, SafeToolRegistry):
            raise TypeError("A SafeToolRegistry instance is required")
        if approve is not None and not callable(approve):
            raise TypeError("approve must be callable or None")
        if not isinstance(allowed_tools, frozenset) or not allowed_tools:
            raise ValueError("allowed_tools must be a non-empty frozenset")
        if not allowed_tools.issubset(_ALLOWED_READ_TOOLS):
            raise ValueError("Only the initial Satou read-only allowlist is supported")
        self._registry = registry
        self._approve = approve
        self._allowed_tools = allowed_tools

    def list_tools(self) -> tuple[dict[str, Any], ...]:
        """Return bounded metadata only; never expose executable handlers."""
        result = []
        for contract in self._registry.list_contracts():
            if contract.tool_id not in self._allowed_tools:
                continue
            if str(contract.permission_tier) != "local_read" or contract.side_effects:
                continue
            result.append({
                "tool_id": contract.tool_id,
                "description": contract.description,
                "category": contract.category,
                "parameter_schema": deepcopy(contract.parameter_schema),
                "parameter_summary": contract.parameter_summary,
            })
        return tuple(result)

    def execute(self, tool_id: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Validate, request explicit approval, then execute through Satou registry."""
        if not isinstance(tool_id, str) or tool_id not in self._allowed_tools:
            raise PermissionError("Tool tidak termasuk allowlist OpenHands-Satou")
        if self._approve is None:
            raise ToolApprovalRequired("Tidak ada approval callback Satou; eksekusi ditolak")

        contracts = {item.tool_id: item for item in self._registry.list_contracts()}
        contract = contracts.get(tool_id)
        if contract is None:
            raise PermissionError("Tool tidak terdaftar pada SafeToolRegistry")
        if str(contract.permission_tier) != "local_read" or contract.side_effects:
            raise PermissionError("Hanya tool local_read tanpa side effect yang diizinkan")

        safe_arguments = {} if arguments is None else deepcopy(arguments)
        self._registry.validate(tool_id, deepcopy(safe_arguments))
        request = ToolApprovalRequest(
            tool_id=tool_id,
            arguments=deepcopy(safe_arguments),
            permission_tier=str(contract.permission_tier),
            side_effects=tuple(contract.side_effects),
        )
        if self._approve(request) is not True:
            raise ToolApprovalRequired(f"Satou belum menyetujui tool: {tool_id}")

        # Validate again after approval so callback-side mutation cannot bypass schema.
        self._registry.validate(tool_id, deepcopy(safe_arguments))
        result = self._registry.execute(tool_id, deepcopy(safe_arguments))
        if not isinstance(result, dict):
            raise TypeError("SafeToolRegistry returned a non-object tool result")
        return result
