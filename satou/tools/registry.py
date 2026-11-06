"""Explicit, read-only tool registry for Satou AI Core v4.

V4 stage 1 intentionally does not execute tools from untrusted LLM output or
voice transcripts. Every tool invocation is a visible text CLI command.
No arbitrary shell, network, file mutation, or process launch is available.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json
import platform
import sys

from satou.tools.pc import read_text


class ToolValidationError(ValueError):
    pass


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameter: str
    read_only: bool = True


SPECS = (
    ToolSpec("system_status", "Baca sistem operasi dan versi Python", "tidak ada"),
    ToolSpec("workspace_files", "Daftar berkas dalam workspace yang diizinkan", "tidak ada"),
    ToolSpec("read_workspace_file", "Baca berkas teks di dalam workspace", "path (relatif)"),
)


class SafeToolRegistry:
    """Small allowlist; execute only via an explicit invocation by the user."""

    def __init__(self, workspace: Path):
        self.workspace = Path(workspace).resolve()
        self._specs = {spec.name: spec for spec in SPECS}

    def list_tools(self) -> tuple[ToolSpec, ...]:
        return SPECS

    def execute(self, name: str, args: dict | None = None) -> dict:
        if name not in self._specs:
            raise ToolValidationError(f"Tool tidak dikenal atau tidak diizinkan: {name}")
        if args is None:
            args = {}
        if not isinstance(args, dict):
            raise ToolValidationError("Parameter tool harus JSON object")
        if name == "system_status":
            self._ensure_args(args, set())
            return {
                "os": platform.system(),
                "release": platform.release(),
                "python": platform.python_version(),
                "architecture": platform.machine(),
            }
        if name == "workspace_files":
            self._ensure_args(args, set())
            # Only top-level names, no recursive system traversal.
            if not self.workspace.is_dir():
                return {"files": []}
            files = sorted(
                entry.name for entry in self.workspace.iterdir()
                if entry.is_file() and not entry.is_symlink()
                and entry.suffix.lower() in {".txt", ".md", ".py", ".json", ".csv", ".log"}
            )
            return {"files": files[:100], "truncated": len(files) > 100}
        self._ensure_args(args, {"path"})
        path = args["path"]
        if not isinstance(path, str) or not path.strip() or len(path) > 300:
            raise ToolValidationError("path harus teks relatif (maksimum 300 karakter)")
        if Path(path).is_absolute():
            raise ToolValidationError("Hanya path relatif dalam workspace")
        return {"path": path, "content": read_text(path, self.workspace)}

    @staticmethod
    def _ensure_args(args: dict, allowed: set[str]) -> None:
        if set(args) != allowed:
            raise ToolValidationError(
                f"Parameter tidak cocok: diharapkan {', '.join(sorted(allowed)) or 'tanpa parameter'}"
            )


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
