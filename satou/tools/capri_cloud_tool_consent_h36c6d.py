"""H36-C6D: standing, per-tool human consent for LOW-RISK local-only reads.

This is *not* blanket cloud agent access. Only explicit Capri GUI /plan
requests can lead to execution; model text never chooses arguments or grants
permissions. The owner accepts versioned terms locally in Settings and may
revoke them by editing .env without restarting. Newly granted rights require
a Python restart so the immutable Settings snapshot remains a second gate.

Cloud receives ONLY the already-reviewed source-owned canonical sentence
and selected function enum. Tool results NEVER go to Groq.
"""
from __future__ import annotations

from pathlib import Path
import json
import re
import stat
import time

from satou.settings import ROOT
from satou.tools.registry import SafeToolRegistry

TERMS_VERSION = "h36-c6d-v1"
_TERMS = "SATOU_CAPRI_CLOUD_TOOL_TERMS"
_FLAGS = {
    "system_status": "SATOU_CAPRI_CLOUD_TOOL_SYSTEM_STATUS",
    "agent_desktop_status": "SATOU_CAPRI_CLOUD_TOOL_AGENT_STATUS",
}
_INTENTS = {
    "system": "system_status",
    "agent": "agent_desktop_status",
}
_ALLOWED = frozenset(_FLAGS)
_MAX_ENV_BYTES = 256 * 1024


def _truth(value: object) -> bool:
    return value is True


def _live_approval(root: Path) -> dict[str, str] | None:
    """Parse ONLY our grant fields from the local .env; fail on duplicates.

    No secrets from the rest of .env are read into logs, prompts or IPC.
    A missing/symlink/oversized .env is NOT a persistent consent receipt.
    """
    path = Path(root) / ".env"
    try:
        if path.is_symlink() or not path.is_file():
            return None
        if path.stat().st_size > _MAX_ENV_BYTES:
            return None
        raw = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError, ValueError):
        return None
    found: dict[str, str] = {}
    required = frozenset({_TERMS, *_FLAGS.values()})
    for line in raw.splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key not in required:
            continue
        if key in found:
            return None
        value = value.strip()
        if value not in {TERMS_VERSION, "true", "false", "off"}:
            return None
        found[key] = value
    return found if required <= found.keys() else None


def is_preapproved(settings, intent: str, *,
                   root: Path = ROOT) -> bool:
    """Must be called on owner loop BEFORE and AFTER the cloud request."""
    if type(intent) is not str or intent not in _INTENTS:
        return False
    tool_id = _INTENTS[intent]
    if (getattr(settings, "character_id", "") != "capri"
            or not _truth(getattr(settings, "assistant_enabled", False))
            or not _truth(getattr(settings, "capri_groq_planner_shadow_enabled", False))
            or not _truth(getattr(settings, "capri_groq_reviewed_shadow_enabled", False))
            or not _truth(getattr(settings, "capri_groq_gui_planner_enabled", False))
            or getattr(settings, "capri_cloud_tool_terms", "") != TERMS_VERSION):
        return False
    opt_in_attr = {
        "system_status": "capri_cloud_tool_system_status",
        "agent_desktop_status": "capri_cloud_tool_agent_status",
    }[tool_id]
    if not _truth(getattr(settings, opt_in_attr, False)):
        return False
    if tool_id == "agent_desktop_status" and not _truth(
            getattr(settings, "capri_agent_desktop_tools_enabled", False)):
        return False
    local = _live_approval(root)
    if (local is None or local.get(_TERMS) != TERMS_VERSION
            or local.get(_FLAGS[tool_id]) != "true"):
        return False
    return True


def validated_auto_registry(settings, intent: str, *,
                            root: Path = ROOT) -> SafeToolRegistry | None:
    """Require exact known no-argument, read-only side-effect-free contract."""
    if not is_preapproved(settings, intent, root=root):
        return None
    from satou.tools.contracts import PermissionTier
    tool_id = _INTENTS[intent]
    try:
        registry = SafeToolRegistry(
            settings.workspace,
            enable_agent_desktop=tool_id == "agent_desktop_status")
        contract = next(
            (item for item in registry.list_contracts()
             if item.tool_id == tool_id), None)
        if (contract is None
                or contract.permission_tier != PermissionTier.LOCAL_READ
                or contract.side_effects != ()
                or contract.parameter_schema != {
                    "type": "object", "properties": {},
                    "required": [], "additionalProperties": False,
                }):
            return None
        registry.validate(tool_id, {})
        return registry
    except (ValueError, TypeError, OSError, RuntimeError):
        return None


def _safe_result(tool_id: str, output: dict) -> dict | None:
    """Allow only fixed, tiny, non-private result fields to GUI."""
    if type(output) is not dict:
        return None
    if tool_id == "system_status":
        if set(output) != {"os", "release", "python", "architecture"}:
            return None
        if any(type(v) is not str or
               re.fullmatch(r"[A-Za-z0-9._ -]{1,48}", v) is None
               for v in output.values()):
            return None
        return dict(output)
    if tool_id == "agent_desktop_status":
        if set(output) != {"ready", "reason"} or type(output["ready"]) is not bool:
            return None
        from satou.tools.agent_desktop_readonly_h36 import _PROBE_CODES
        if (type(output["reason"]) is not str or
                output["reason"] not in (_PROBE_CODES | {"unsupported_platform"})):
            return None
        return dict(output)
    return None


def execute_preapproved(settings, intent: str, *,
                        root: Path = ROOT) -> tuple[str, dict]:
    """One local read; fail closed before registry dispatch.

    Caller must also enforce VoiceEngine owner, STOP, idle, audit and session
    limits. An error is generic and never includes private provider data.
    """
    registry = validated_auto_registry(settings, intent, root=root)
    if registry is None:
        raise PermissionError("standing_consent_not_valid")
    tool_id = _INTENTS[intent]
    result = registry.execute(tool_id, {})
    safe = _safe_result(tool_id, result)
    if safe is None:
        raise ValueError("unsafe_result")
    return tool_id, safe


def auto_tool_id(intent: str) -> str:
    return _INTENTS.get(intent, "") if type(intent) is str else ""


def safe_auto_result_packet(request_id: str, tool_id: str,
                            result: dict) -> dict | None:
    """One-way GUI result, never the cloud. Strict closed schema, no prose."""
    if (type(request_id) is not str or
            re.fullmatch(r"plan-[a-f0-9]{32}", request_id) is None
            or type(tool_id) is not str or tool_id not in _ALLOWED):
        return None
    safe = _safe_result(tool_id, result)
    if safe is None:
        return None
    packet = {
        "version": 1, "type": "planner.auto_result",
        "request_id": request_id, "payload": {
            "tool_id": tool_id, "data": safe,
        },
    }
    # No memory/secret/oversized result may cross the display pipe.
    if len(json.dumps(packet, separators=(",", ":"))) > 900:
        return None
    return packet
