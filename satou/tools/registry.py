"""Catalog and dispatch for the existing read-only tool allowlist."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path, PureWindowsPath
import json
import platform

from satou.tools.contracts import BaseTool, PermissionTier, ToolContract, ToolSpec, ToolValidationError
from satou.tools.pc import read_text
from satou.tools.agent_desktop_readonly_h36 import DESKTOP_READONLY_HANDLERS
from satou.tools.agent_desktop_inventory_h36d2 import AgentDesktopInventory


def _object_schema(properties, *, required=None):
    return {"type": "object", "properties": properties,
            "required": list(properties) if required is None else required,
            "additionalProperties": False}


class _SystemStatus(BaseTool):
    contract = ToolContract(
        tool_id="system_status", description="Baca sistem operasi dan versi Python",
        category="system", permission_tier=PermissionTier.LOCAL_READ,
        parameter_schema=_object_schema({}),
        result_schema=_object_schema({key: {"type": "string"} for key in
                                      ("os", "release", "python", "architecture")}),
        side_effects=(), parameter_summary="tidak ada",
    )

    def run(self, workspace, args):
        return {"os": platform.system(), "release": platform.release(),
                "python": platform.python_version(), "architecture": platform.machine()}


class _WorkspaceFiles(BaseTool):
    contract = ToolContract(
        tool_id="workspace_files", description="Daftar berkas dalam workspace yang diizinkan",
        category="workspace", permission_tier=PermissionTier.LOCAL_READ,
        parameter_schema=_object_schema({}),
        result_schema=_object_schema({"files": {"type": "array", "items": {"type": "string"},
                                               "maxItems": 100},
                                      "truncated": {"type": "boolean"}}, required=["files"]),
        side_effects=(), parameter_summary="tidak ada",
    )

    def run(self, workspace, args):
        if not workspace.is_dir():
            return {"files": []}
        files = sorted(
            entry.name for entry in workspace.iterdir()
            if entry.is_file() and not entry.is_symlink()
            and entry.suffix.lower() in {".txt", ".md", ".py", ".json", ".csv", ".log"}
        )
        return {"files": files[:100], "truncated": len(files) > 100}


class _ReadWorkspaceFile(BaseTool):
    contract = ToolContract(
        tool_id="read_workspace_file", description="Baca berkas teks di dalam workspace",
        category="workspace", permission_tier=PermissionTier.LOCAL_READ,
        parameter_schema=_object_schema({"path": {"type": "string", "minLength": 1, "maxLength": 300}}),
        result_schema=_object_schema({"path": {"type": "string"}, "content": {"type": "string"}}),
        side_effects=(), parameter_summary="path (relatif)",
    )

    def validate(self, args):
        super().validate(args)
        path = args["path"]
        if not isinstance(path, str) or not path.strip() or len(path) > 300:
            raise ToolValidationError("path harus teks relatif (maksimum 300 karakter)")
        candidate = Path(path)
        windows_path = PureWindowsPath(path)
        if (candidate.is_absolute() or windows_path.drive or windows_path.root
                or ".." in candidate.parts or ".." in windows_path.parts):
            raise ToolValidationError("Hanya path relatif dalam workspace")

    def run(self, workspace, args):
        path = args["path"]
        # The existing reader rechecks containment and file restrictions.
        return {"path": path, "content": read_text(path, workspace)}


_HANDLERS = (_SystemStatus(), _WorkspaceFiles(), _ReadWorkspaceFile())
_TOOLS = {tool.contract.tool_id: tool for tool in _HANDLERS}
if len(_TOOLS) != len(_HANDLERS) or any(
        tool.contract.permission_tier != PermissionTier.LOCAL_READ or tool.contract.side_effects
        for tool in _HANDLERS):
    raise RuntimeError("The legacy registry requires unique, read-only tools without side effects")

SPECS: tuple[ToolSpec, ...] = tuple(tool.contract.summary() for tool in _TOOLS.values())


def _registered_tools(enable_agent_desktop: bool, enable_inventory: bool = False) -> dict:
    if type(enable_agent_desktop) is not bool or type(enable_inventory) is not bool:
        raise TypeError("Trusted Agent Desktop tool flag required")
    tools = dict(_TOOLS)
    if enable_agent_desktop:
        for tool in (*DESKTOP_READONLY_HANDLERS, *((AgentDesktopInventory(),) if enable_inventory else ())):
            if (tool.contract.tool_id in tools
                    or tool.contract.permission_tier != PermissionTier.LOCAL_READ
                    or tool.contract.side_effects):
                raise RuntimeError("Agent Desktop tools must be unique and read-only")
            tools[tool.contract.tool_id] = tool
    return tools


def describe_registered_contracts(*, enable_agent_desktop: bool = False, enable_inventory: bool = False) -> tuple[ToolContract, ...]:
    """Metadata only: no workspace resolution, probe, handler execution or grant."""
    return tuple(deepcopy(tool.contract)
                 for tool in _registered_tools(enable_agent_desktop, enable_inventory).values())


class SafeToolRegistry:
    """Single allowlist. Authorization stays with the existing callers."""

    def __init__(self, workspace: Path, *, enable_agent_desktop: bool = False, enable_inventory: bool = False):
        self._tools = _registered_tools(enable_agent_desktop, enable_inventory)
        self.workspace = Path(workspace).resolve()

    def list_tools(self) -> tuple[ToolSpec, ...]:
        return tuple(tool.contract.summary() for tool in self._tools.values())

    def list_contracts(self) -> tuple[ToolContract, ...]:
        # Give clients independent schema copies so browsing cannot change validation.
        return tuple(deepcopy(tool.contract) for tool in self._tools.values())

    def _resolve(self, name: str) -> BaseTool:
        if name not in self._tools:
            raise ToolValidationError(f"Tool tidak dikenal atau tidak diizinkan: {name}")
        return self._tools[name]

    def validate(self, name: str, args: dict | None = None) -> None:
        """Validate a proposal without performing the read."""
        self._resolve(name).validate(args)

    def execute(self, name: str, args: dict | None = None) -> dict:
        args = {} if args is None else args
        self.validate(name, args)
        return self._resolve(name).run(self.workspace, args)


def parse_explicit_tool_command(command: str) -> tuple[str, dict]:
    """Parse /tool NAME [JSON], without eval or support for shell syntax."""
    parts = command.strip().split(maxsplit=2)
    if len(parts) < 2 or parts[0] != "/tool":
        raise ToolValidationError("Format: /tool NAMA [JSON_PARAMETERS]")
    name = parts[1]
    if len(parts) == 2:
        return name, {}
    try:
        args = json.loads(parts[2])
    except (ValueError, TypeError) as exc:
        raise ToolValidationError("Parameter tidak valid; gunakan JSON object") from exc
    if not isinstance(args, dict):
        raise ToolValidationError("Parameter harus JSON object")
    return name, args
