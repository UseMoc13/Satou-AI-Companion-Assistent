"""CIAE shared action metadata and shadow intent proposal contract.

The registry is descriptive; the existing local consent gateway is authoritative.
No model transport, execution, executable paths, window handles or private content.
"""
from __future__ import annotations
from dataclasses import dataclass
import json

from satou.tools.agent_desktop_suite_catalog_h36 import (
    SPECS, BROWSER_TOOL, REGISTERED_LAUNCH_TOOL, REGISTERED_WINDOW_TOOL, TASK_PLAN_TOOL, group_version,
)
from satou.tools.ciae_task_plan import compile_plan
from satou.tools.ciae_registered_launch import launch_target
from satou.tools.ciae_registered_window import parse
from satou.tools.ciae_application_preview_h41 import preview_browser


@dataclass(frozen=True)
class Capability:
    tool_id: str
    scope: str
    version: str
    description: str
    proposal_only: bool


def catalog():
    """Unified projection of desktop suite and scoped local reads."""
    from satou.tools.ciae_tool_catalog_h40 import catalog as legacy_projection
    from satou.tools.capri_local_tool_consent_h36c7b import GRANTS, VERSION
    from satou.tools.agent_desktop_inventory_h36d2 import TOOL_ID, GRANT_VERSION
    proposals={item.tool_id for item in legacy_projection()}
    rows=[Capability(s.tool_id,s.group,group_version(s.group),s.description,s.tool_id in proposals)
          for s in SPECS.values()]
    descriptions={"system_status":"Status sistem lokal",
                  "agent_desktop_status":"Status Agent Desktop",
                  "agent_desktop_notepad_summary":"Jumlah elemen Notepad lokal"}
    rows.extend(Capability(k,"local_read",VERSION,descriptions[k],False) for k in GRANTS)
    rows.append(Capability(TOOL_ID,"local_inventory",GRANT_VERSION,"Jumlah aplikasi dan jendela lokal",False))
    return tuple(rows)


def signature(plan):
    """Structured semantic representation, never a permission or dispatch token."""
    steps=[]
    for step in plan.steps:
        if step.tool_id==REGISTERED_LAUNCH_TOOL:
            steps.append({"action":"launch","app":launch_target(step.args[0])})
        elif step.tool_id==REGISTERED_WINDOW_TOOL:
            op,name=parse(step.args[0])
            steps.append({"action":op,"app":name})
        elif step.tool_id==BROWSER_TOOL:
            p=preview_browser(step.args[0])
            steps.append({"action":"navigate","browser":p.browser,"site":p.site,"query":p.query})
        else:
            raise ValueError("unsupported_action")
    return steps


def proposal_schema():
    # For shadow evaluation only; live provider input stays disabled.
    app={"type":"string","minLength":1,"maxLength":80}
    return {"type":"object","additionalProperties":False,"required":["steps"],
            "properties":{"steps":{"type":"array","minItems":2,"maxItems":4,"items":{"oneOf":[
                {"type":"object","additionalProperties":False,"required":["action","app"],
                 "properties":{"action":{"enum":["launch","focus","minimize","maximize","restore"]},"app":app}},
                {"type":"object","additionalProperties":False,"required":["action","browser","site","query"],
                 "properties":{"action":{"const":"navigate"},"browser":{"enum":["default","firefox","chrome","msedge"]},
                               "site":{"enum":["youtube","google"]},"query":{"type":["string","null"],"maxLength":300}}}
            ]}}}}


def match_proposal(owner_text,raw):
    """Independent owner binding; exact order and fields, no execution.

    An unmatched paraphrase is NOT authorized by a plausible model response.
    """
    if type(raw) is not str or len(raw)>4096:
        return "invalid"
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:
                raise ValueError("duplicate")
            out[k]=v
        return out
    try:
        value=json.loads(raw,object_pairs_hook=unique)
    except (ValueError,TypeError,RecursionError):
        return "invalid"
    if type(value) is not dict or set(value)!={"steps"} or type(value["steps"]) is not list or not 2<=len(value["steps"])<=4:
        return "invalid"
    for row in value["steps"]:
        if type(row) is not dict or type(row.get("action")) is not str:
            return "invalid"
        if row["action"] in ("launch","focus","minimize","maximize","restore"):
            if set(row)!={"action","app"} or type(row["app"]) is not str or not 1<=len(row["app"])<=80:
                return "invalid"
        elif row["action"]=="navigate":
            if (set(row)!={"action","browser","site","query"} or row["browser"] not in ("default","firefox","chrome","msedge")
                    or row["site"] not in ("youtube","google") or
                    (row["query"] is not None and (type(row["query"]) is not str or len(row["query"])>300))):
                return "invalid"
        else:
            return "invalid"
    plan=compile_plan(owner_text)
    if plan is None:
        return "review"
    return "matched" if value["steps"]==signature(plan) else "mismatch"
