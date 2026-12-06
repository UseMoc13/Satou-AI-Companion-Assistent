"""C7B/C7C: closed, local, versioned consent for three bounded read tools.

Never a cloud grant, arbitrary desktop observation, or permission for actions.
New permissions require restart; revocation and mode changes are checked live.
"""
from __future__ import annotations

from pathlib import Path

from satou.settings import ROOT
from satou.tools.agent_desktop_readonly_h36 import capri_agent_desktop_enabled, _OBSERVE_CODES
from satou.tools.capri_cloud_tool_consent_h36c6d import _safe_result
from satou.tools.contracts import PermissionTier
from satou.tools.registry import SafeToolRegistry
from satou.tools.agent_desktop_inventory_h36d2 import TOOL_ID, GRANT_KEY, GRANT_VERSION, validated_result
from satou.tools.agent_desktop_suite_catalog_h36 import SPECS as SUITE_SPECS, GROUPS as SUITE_GROUPS, VERSION as SUITE_VERSION, PREFIX as SUITE_PREFIX, group_version
from satou.tools.agent_desktop_suite_adapter_h36 import validated_result as suite_result, execute as execute_suite

VERSION = "h36-c7b-v1"
MODE = "SATOU_CAPRI_LOCAL_TOOL_MODE"
TERMS = "SATOU_CAPRI_LOCAL_TOOL_TERMS"
ADAPTIVE_KEY = "SATOU_CAPRI_ADAPTIVE_ROUTE"
ADAPTIVE_VERSION = "h40-adaptive-v1"
GRANTS = {
    "system_status": ("SATOU_CAPRI_LOCAL_TOOL_SYSTEM", "capri_local_tool_system"),
    "agent_desktop_status": ("SATOU_CAPRI_LOCAL_TOOL_AGENT", "capri_local_tool_agent"),
    "agent_desktop_notepad_summary": ("SATOU_CAPRI_LOCAL_TOOL_NOTEPAD", "capri_local_tool_notepad"),
}
_NO_ARGS = {"type": "object", "properties": {}, "required": [], "additionalProperties": False}


def live_preferences(root: Path) -> dict[str, str] | None:
    path = Path(root) / ".env"
    allowed = {MODE: {"off", "suggest", "auto"}, TERMS: {"off", VERSION}}
    allowed.update({key: {"true", "false"} for key, _ in GRANTS.values()})
    required = set(allowed)
    allowed[ADAPTIVE_KEY] = {"off", ADAPTIVE_VERSION}
    allowed["SATOU_CAPRI_INTENT_REVIEW"] = {"off", "ciae-review-v1"}
    from satou.tools.ciae_working_context import KEY as CONTEXT_KEY, VERSION as CONTEXT_VERSION
    allowed[CONTEXT_KEY] = {"off", CONTEXT_VERSION}
    from satou.tools.ciae_browser_receipt_h41 import KEYS as BROWSER_KEYS, valid_receipt
    browser_keys = {key for key, _ in BROWSER_KEYS.values()}
    allowed.update({key: None for key in browser_keys})
    from satou.tools.capri_command_policy_ctr02 import CATALOG, POLICY_VERSION
    allowed.update({policy.command_grant_key: {"off", POLICY_VERSION}
                    for policy in CATALOG.values()})
    from satou.tools.ciae_registered_launch import SLOTS, valid_slot
    allowed.update({key: None for key in SLOTS})
    allowed[GRANT_KEY] = {"off", GRANT_VERSION}
    for group, (suffix, _) in SUITE_GROUPS.items():
        allowed[SUITE_PREFIX + suffix] = {"off", group_version(group)}
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 256 * 1024:
            return None
        with path.open("rb") as stream:
            raw = stream.read(256 * 1024 + 1)
        if len(raw) > 256 * 1024:
            return None
        text = raw.decode("utf-8")
    except (OSError, UnicodeError, ValueError):
        return None
    found = {}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if not sep or key not in allowed:
            continue
        if key in found or (not valid_slot(value) if key in SLOTS else not valid_receipt(value) if key in browser_keys else value not in allowed[key]):
            return None
        found[key] = value
    return found if required <= set(found) else None


def mode(settings, *, root: Path = ROOT) -> str:
    if (getattr(settings, "character_id", "") != "capri"
            or getattr(settings, "assistant_enabled", False) is not True):
        return "off"
    saved = getattr(settings, "capri_local_tool_mode", "off")
    if saved not in ("suggest", "auto"):
        return "off"
    live = live_preferences(root)
    if not live or live[MODE] == "off":
        return "off"
    return "auto" if saved == live[MODE] == "auto" else "suggest"


def granted(settings, tool_id: str, *, root: Path = ROOT) -> bool:
    if type(tool_id) is not str or tool_id not in (*GRANTS, TOOL_ID, *SUITE_SPECS):
        return False
    if mode(settings, root=root) != "auto":
        return False
    if tool_id != "system_status" and not capri_agent_desktop_enabled(settings):
        return False
    live = live_preferences(root)
    if tool_id in SUITE_SPECS:
        group = SUITE_SPECS[tool_id].group
        key = SUITE_PREFIX + SUITE_GROUPS[group][0]
        return bool(live and live[MODE] == "auto" and live[TERMS] == VERSION
                    and live.get(key) == group_version(group)
                    and getattr(settings, "capri_local_tool_terms", "") == VERSION
                    and getattr(settings, "capri_suite_" + group, "off") == group_version(group))
    if tool_id == TOOL_ID:
        return bool(live and live[MODE] == "auto" and live[TERMS] == VERSION
                    and live.get(GRANT_KEY) == GRANT_VERSION
                    and getattr(settings, "capri_local_tool_terms", "") == VERSION
                    and getattr(settings, "capri_local_tool_inventory", "off") == GRANT_VERSION)
    key, attr = GRANTS[tool_id]
    return bool(live and live[MODE] == "auto" and live[TERMS] == VERSION
                and live[key] == "true"
                and getattr(settings, "capri_local_tool_terms", "") == VERSION
                and getattr(settings, attr, False) is True)


def group_granted(settings, group: str, *, root: Path = ROOT) -> bool:
    if group not in SUITE_GROUPS or mode(settings, root=root) != "auto":
        return False
    live = live_preferences(root)
    return bool(live and live[MODE] == "auto" and live[TERMS] == VERSION
                and live.get(SUITE_PREFIX + SUITE_GROUPS[group][0]) == group_version(group)
                and getattr(settings, "capri_local_tool_terms", "") == VERSION
                and getattr(settings, "capri_suite_" + group, "off") == group_version(group))


def request_granted(settings, intent, *, root: Path = ROOT):
    tool = getattr(intent, "tool_id", None)
    if not granted(settings, tool, root=root):
        return False
    from satou.tools.agent_desktop_suite_catalog_h36 import REGISTERED_WINDOW_TOOL, TASK_PLAN_TOOL
    if tool == TASK_PLAN_TOOL:
        from satou.tools.ciae_task_plan import compile_plan,preflight
        from satou.tools.agent_desktop_suite_adapter_h36 import validate_intent
        if not validate_intent(intent) or not group_granted(settings,"orchestration",root=root):
            return False
        return preflight(settings,compile_plan(intent.args[0]),root=root,
                         permission=lambda step:request_granted(settings,step,root=root))
    if tool == REGISTERED_WINDOW_TOOL:
        return all(group_granted(settings,g,root=root) for g in ("windows","discovery","app_launch"))
    if tool == "agent_desktop_sequence":
        from satou.tools.agent_desktop_suite_adapter_h36 import validate_intent
        return validate_intent(intent) and all(granted(settings, step.tool_id, root=root) for step in intent.args)
    return True


def adaptive_granted(settings, intent, *, root: Path = ROOT):
    """Additional versioned opt-in for expanded recognition; not a new tool grant."""
    if getattr(settings, "capri_adaptive_route", "off") != ADAPTIVE_VERSION:
        return False
    live = live_preferences(root)
    if not live or live.get(ADAPTIVE_KEY) != ADAPTIVE_VERSION:
        return False
    from satou.tools.ciae_adaptive_router_h40 import fast_scope
    return fast_scope(intent) and request_granted(settings, intent, root=root)



def command_granted(settings, tool_id: str, *, root: Path = ROOT) -> bool:
    """Check the exact CTR-02 command grant; this is not legacy consent or approval."""
    from satou.tools.capri_command_policy_ctr02 import policy_for, POLICY_VERSION
    policy = policy_for(tool_id)
    if policy is None or mode(settings, root=root) != "auto":
        return False
    if getattr(settings, "capri_local_tool_terms", "") != VERSION:
        return False
    live = live_preferences(root)
    return bool(
        live and live.get(MODE) == "auto" and live.get(TERMS) == VERSION
        and live.get(policy.command_grant_key) == POLICY_VERSION
    )


def registry_for(settings, tool_id: str, *, root: Path = ROOT):
    # Suite actions never enter the legacy read-only registry.
    if tool_id in SUITE_SPECS or not granted(settings, tool_id, root=root):
        return None
    registry = SafeToolRegistry(settings.workspace,
                                enable_agent_desktop=capri_agent_desktop_enabled(settings),
                                enable_inventory=tool_id == TOOL_ID)
    contract = next((c for c in registry.list_contracts() if c.tool_id == tool_id), None)
    if (contract is None or contract.permission_tier != PermissionTier.LOCAL_READ
            or contract.side_effects != () or contract.parameter_schema != _NO_ARGS):
        return None
    registry.validate(tool_id, {})
    return registry


def safe_result(tool_id: str, data: dict) -> dict | None:
    if tool_id in SUITE_SPECS:
        return suite_result(data)
    if tool_id == TOOL_ID:
        return validated_result(data)
    if tool_id in ("system_status", "agent_desktop_status"):
        checked = _safe_result(tool_id, data)
        if (checked is not None and tool_id == "agent_desktop_status"
                and checked["ready"] != (checked["reason"] == "read_only_ok")):
            return None
        return checked
    if (tool_id != "agent_desktop_notepad_summary" or type(data) is not dict
            or set(data) != {"ok", "element_count", "reason"}
            or type(data["ok"]) is not bool
            or type(data["element_count"]) is not int
            or not 0 <= data["element_count"] <= 20000
            or type(data["reason"]) is not str
            or data["reason"] not in (_OBSERVE_CODES | {
                "unsupported_platform", "desktop_input_busy", "observation_failed"})
            or data["ok"] != (data["reason"] == "read_only_ok")
            or (not data["ok"] and data["element_count"] != 0)):
        return None
    return dict(data)


def execute(settings, tool_id: str, *, root: Path = ROOT, cancelled=lambda: False, intent=None, adaptive=False, contextual=False, planned=False, progress=None, on_window_visible=None) -> dict:
    from satou.tools.ciae_working_context import context_enabled
    from satou.tools.agent_desktop_suite_catalog_h36 import BROWSER_TOOL, REGISTERED_LAUNCH_TOOL, TASK_PLAN_TOOL
    if type(planned) is not bool or (planned and (tool_id!=REGISTERED_LAUNCH_TOOL or
            not granted(settings,TASK_PLAN_TOOL,root=root) or not group_granted(settings,"orchestration",root=root))):
        raise PermissionError("plan_launch_not_granted")
    if type(contextual) is not bool or (contextual and (tool_id != BROWSER_TOOL or not context_enabled(settings,root=root))):
        raise PermissionError("context_route_not_granted")
    if type(adaptive) is not bool or (adaptive and not adaptive_granted(settings, intent, root=root)):
        raise PermissionError("adaptive_route_not_granted")
    if tool_id in SUITE_SPECS:
        if intent is None or getattr(intent, "tool_id", None) != tool_id or not request_granted(settings, intent, root=root) or cancelled():
            raise PermissionError("local_tool_not_granted")
        def authorize():
            return (not cancelled() and request_granted(settings,intent,root=root)
                    and (not adaptive or adaptive_granted(settings,intent,root=root))
                    and (not contextual or context_enabled(settings,root=root))
                    and (not planned or (granted(settings,TASK_PLAN_TOOL,root=root)
                         and group_granted(settings,"orchestration",root=root)
                         and group_granted(settings,"discovery",root=root))))
        from satou.tools.agent_desktop_suite_catalog_h36 import BROWSER_TOOL, REGISTERED_LAUNCH_TOOL, REGISTERED_WINDOW_TOOL, TASK_PLAN_TOOL
        if tool_id == TASK_PLAN_TOOL:
            from satou.tools.ciae_task_plan import run,compile_plan
            final_step=compile_plan(intent.args[0]).steps[-1]
            return run(settings,intent.args[0],root=root,authorize=authorize,cancelled=cancelled,
                       permission=lambda step:request_granted(settings,step,root=root),
                       dispatch=lambda step,stop:execute(settings,step.tool_id,root=root,
                                                         cancelled=stop,intent=step,
                                                         planned=step.tool_id==REGISTERED_LAUNCH_TOOL and
                                                         step!=final_step),
                       check=safe_result,progress=progress)
        if tool_id == REGISTERED_WINDOW_TOOL:
            from satou.tools.agent_desktop_suite_adapter_h36 import validate_intent
            from satou.tools.ciae_registered_window import execute as window_execute
            if not validate_intent(intent):
                raise PermissionError("invalid_registered_window")
            outcome=window_execute(settings,intent.args[0],root=root,authorize=authorize)
            reason=outcome.status if outcome.status in {"verified","unverified","cancelled","unsupported_target",
                     "missing","ambiguous","incomplete","invalid_request","unsupported_platform","desktop_input_busy"} else "execution_failed"
            return {"ok":reason in ("verified","unverified"),"reason":reason,"message":outcome.message}
        if tool_id == REGISTERED_LAUNCH_TOOL:
            from satou.tools.agent_desktop_suite_adapter_h36 import validate_intent
            from satou.tools.ciae_registered_launch import execute_registered
            if not validate_intent(intent):
                raise PermissionError("invalid_registered_launch")
            def observe_authorize():
                return authorize() and group_granted(settings,"discovery",root=root)
            outcome=execute_registered(settings,intent.args[0],root=root,authorize=authorize,
                                       observe_authorize=observe_authorize,**({"planned":True} if planned else {}))
            reason={"delivered_unverified":"unverified","window_verified":"verified",
                    "already_open_verified":"verified","denied":"cancelled",
                    "cancelled_after_dispatch":"cancelled","desktop_busy":"desktop_input_busy",
                    "unsupported_platform":"unsupported_platform","approval_required":"unsupported_target",
                    "identity_mismatch":"unsupported_target","identity_unavailable":"unsupported_target",
                    "intent_mismatch":"invalid_request"}.get(outcome.status,"execution_failed")
            return {"ok":reason in ("verified","unverified"),"reason":reason,"message":outcome.message}
        if tool_id == BROWSER_TOOL:
            from satou.tools.agent_desktop_suite_adapter_h36 import validate_intent
            if not validate_intent(intent):
                raise PermissionError("invalid_browser_request")
            from satou.tools.ciae_application_preview_h41 import preview_browser
            from satou.tools.ciae_browser_receipt_h41 import persisted_receipt, resolve_approval
            plan = preview_browser(intent.args[0]) if type(intent.args) is tuple and len(intent.args)==1 else None
            if plan is not None and plan.browser != "default":
                if intent.args[0].rstrip().endswith("?"):
                    return {"ok":False,"reason":"invalid_request","message":"Perintah browser khusus belum jelas. Belum ada navigasi."}
                saved = persisted_receipt(settings,plan.browser,root=root)
                if saved is not None:
                    def browser_authorize():
                        return authorize() and persisted_receipt(settings,plan.browser,root=root)==saved
                    receipt = resolve_approval(settings,plan.browser,root=root,authorize=browser_authorize)
                    if receipt is not None:
                        return execute_suite(intent,settings.workspace,browser_authorize,browser_receipt=receipt)
                    return {"ok":False,"reason":"unsupported_target","message":"Identitas browser berubah atau tidak unik. Setujui ulang browser di PC Control; belum ada navigasi."}
        if tool_id=="agent_desktop_launch" and callable(on_window_visible):
            return execute_suite(intent,settings.workspace,authorize,on_window_visible=on_window_visible,
                observe_authorize=lambda:authorize() and group_granted(settings,"discovery",root=root))
        return execute_suite(intent, settings.workspace, authorize)
    registry = registry_for(settings, tool_id, root=root)
    if registry is None or cancelled() or not granted(settings, tool_id, root=root):
        raise PermissionError("local_tool_not_granted")
    result = safe_result(tool_id, registry.execute(tool_id, {}))
    if result is None:
        raise ValueError("unsafe_local_result")
    return result
