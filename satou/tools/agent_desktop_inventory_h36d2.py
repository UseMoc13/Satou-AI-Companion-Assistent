"""D2A: count running GUI apps and windows, never disclose names or titles."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys

from satou.tools.contracts import BaseTool, PermissionTier, ToolContract
from satou.tools.agent_desktop_readonly_h36 import _PROBE_CODES

TOOL_ID = "agent_desktop_inventory"
GRANT_KEY = "SATOU_CAPRI_LOCAL_TOOL_INVENTORY"
GRANT_VERSION = "h36-d2-v1"
REASONS = _PROBE_CODES | {"unsupported_platform", "desktop_input_busy", "observation_failed"}
_LIMIT = 500
_MAX_OUTPUT = 512_000


def _failure(reason):
    return {"ok": False, "app_count": 0, "window_count": 0, "reason": reason}


def count_inventory(*, locate=shutil.which, runner=subprocess.run):
    """Fixed no-argument list commands. Do not retain or return private rows."""
    binary = locate("agent-desktop")
    if type(binary) is not str or not binary:
        return _failure("not_installed")
    counts = []
    for command in ("list-apps", "list-windows"):
        try:
            result = runner([binary, command], capture_output=True, text=True,
                            encoding="utf-8", errors="strict", timeout=10,
                            check=False, shell=False)
        except subprocess.TimeoutExpired:
            return _failure("timeout")
        except (OSError, ValueError, UnicodeError):
            return _failure("spawn_failed")
        if result.returncode != 0:
            return _failure("command_failed")
        raw = result.stdout
        if type(raw) is not str or len(raw.encode("utf-8")) > _MAX_OUTPUT:
            return _failure("invalid_output")
        try:
            envelope = json.loads(raw)
        except (ValueError, TypeError):
            return _failure("invalid_output")
        if (type(envelope) is not dict or envelope.get("ok") is not True
                or envelope.get("command") != command):
            return _failure("invalid_output")
        rows = envelope.get("data")
        if command == "list-apps" and type(rows) is dict:
            if (not set(rows) <= {"apps", "complete", "skipped"}
                    or rows.get("complete", True) is not True
                    or rows.get("skipped", []) != []):
                return _failure("invalid_output")
            rows = rows.get("apps")
        if (type(rows) is not list or len(rows) > _LIMIT
                or not all(type(row) is dict for row in rows)):
            return _failure("invalid_output")
        counts.append(len(rows))
        del rows, envelope, raw, result
    return {"ok": True, "app_count": counts[0], "window_count": counts[1],
            "reason": "read_only_ok"}


def validated_result(data):
    if (type(data) is not dict or set(data) != {"ok", "app_count", "window_count", "reason"}
            or type(data["ok"]) is not bool
            or any(type(data[k]) is not int or not 0 <= data[k] <= _LIMIT
                   for k in ("app_count", "window_count"))
            or type(data["reason"]) is not str or data["reason"] not in REASONS
            or data["ok"] != (data["reason"] == "read_only_ok")
            or not data["ok"] and (data["app_count"] or data["window_count"])):
        return None
    return dict(data)


class AgentDesktopInventory(BaseTool):
    contract = ToolContract(
        tool_id=TOOL_ID,
        description="Hitung aplikasi GUI dan jendela yang dilaporkan Agent Desktop, tanpa nama atau judul",
        category="desktop",
        permission_tier=PermissionTier.LOCAL_READ,
        parameter_schema={"type": "object", "properties": {}, "required": [],
                          "additionalProperties": False},
        result_schema={"type": "object", "properties": {
            "ok": {"type": "boolean"}, "app_count": {"type": "integer"},
            "window_count": {"type": "integer"}, "reason": {"type": "string"}},
            "required": ["ok", "app_count", "window_count", "reason"],
            "additionalProperties": False},
        side_effects=(), parameter_summary="tidak ada",
    )

    def run(self, workspace, args):
        if sys.platform != "win32":
            return _failure("unsupported_platform")
        from satou.control.desktop_input_lock_g7 import InputLockDenied, run_with_input_lock
        try:
            return run_with_input_lock(count_inventory)
        except InputLockDenied:
            return _failure("desktop_input_busy")
        except (OSError, ValueError, RuntimeError, PermissionError):
            return _failure("observation_failed")
