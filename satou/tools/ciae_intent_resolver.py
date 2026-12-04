"""Local model intent review contract, not an executor.

A model may propose 1–4 typed actions or abstain. Every nonempty proposal
must round-trip through existing local parsers. Unknown language is never
automatically authorized. This module has no model transport or OS calls.
"""
from __future__ import annotations
from dataclasses import dataclass
import json
import re

from satou.tools.ciae_action_registry import signature,proposal_schema
from satou.tools.ciae_task_plan import compile_plan,CANONICAL,GUARD
from satou.tools.ciae_registered_launch import launch_target
from satou.tools.ciae_registered_window import parse
from satou.tools.ciae_application_preview_h41 import preview_browser

ACTIONS=("launch","focus","minimize","maximize","restore")
BROWSERS=("default","firefox","chrome","msedge")
SITES=("youtube","google")
REVIEW_BLOCK=re.compile(r"\b(?:aku|saya)\s+(?:ingin|mau|pengen|pengin)\b|\b(?:yang tadi|yang itu|nanti|hapus|kirim|powershell|cmd|password)\b",re.I)


@dataclass(frozen=True)
class Review:
    status: str
    command: str | None = None


def schema():
    result=proposal_schema()
    result["properties"]["steps"]["minItems"]=0
    return result


def _unique(pairs):
    out={}
    for key,value in pairs:
        if key in out:
            raise ValueError("duplicate_key")
        out[key]=value
    return out


def _bad_number(_):
    raise ValueError("invalid_number")


def _single(text):
    browser=preview_browser(text)
    if browser:
        return [{"action":"navigate","browser":browser.browser,"site":browser.site,"query":browser.query}]
    win=parse(text)
    if win:
        return [{"action":win[0],"app":win[1]}]
    app=launch_target(text)
    if app:
        return [{"action":"launch","app":app}]
    return None


def local_signature(text):
    plan=compile_plan(text)
    return signature(plan) if plan else _single(text)


def decode(raw):
    """Strict JSON -> semantic rows and canonical owner-review command."""
    if type(raw) is not str or not 2<=len(raw)<=4096:
        raise ValueError("invalid_response")
    try:
        body=json.loads(raw,object_pairs_hook=_unique,parse_constant=_bad_number)
    except (ValueError,TypeError,RecursionError,UnicodeError):
        raise ValueError("invalid_response") from None
    if type(body) is not dict or set(body)!={"steps"} or type(body["steps"]) is not list or len(body["steps"])>4:
        raise ValueError("invalid_response")
    steps=body["steps"]
    clauses=[]
    for index,row in enumerate(steps):
        if type(row) is not dict or type(row.get("action")) is not str:
            raise ValueError("invalid_action")
        op=row["action"]
        if op in ACTIONS:
            if set(row)!={"action","app"} or type(row["app"]) is not str:
                raise ValueError("invalid_action")
            app=row["app"]
            if launch_target("Buka "+app)!=app:
                raise ValueError("invalid_app")
            clause="Buka "+app if op=="launch" else CANONICAL[op]+" "+app
        elif op=="navigate":
            if set(row)!={"action","browser","site","query"} or index!=len(steps)-1:
                raise ValueError("invalid_navigation")
            browser,site,query=row["browser"],row["site"],row["query"]
            if browser not in BROWSERS or site not in SITES:
                raise ValueError("invalid_navigation")
            if query is not None and (type(query) is not str or not 1<=len(query)<=300 or
                    any(ord(c)<32 or ord(c)==127 for c in query) or
                    re.search(r"\b(dan|klik|putar|kirim|hapus|unduh|download|login|submit)\b",query,re.I)):
                raise ValueError("invalid_query")
            label="browser" if browser=="default" else browser
            clause=f"Buka {site} di {label}" if query is None else f"Cari {query} di {site} di {label}"
        else:
            raise ValueError("invalid_action")
        clauses.append(clause)
    if not clauses:
        return [],None
    command=" lalu ".join(clauses)
    if local_signature(command)!=steps:
        raise ValueError("roundtrip_mismatch")
    return steps,command


def review(owner_text,raw):
    """Return a suggestion only. A new owner command is required to act."""
    if type(owner_text) is not str or not 4<=len(owner_text)<=700 or any(ord(c)<32 or ord(c)==127 for c in owner_text):
        return Review("invalid_input")
    try:
        steps,command=decode(raw)
    except ValueError:
        return Review("invalid_proposal")
    if not steps:
        return Review("abstained")
    if GUARD.search(owner_text) or REVIEW_BLOCK.search(owner_text) or owner_text.rstrip().endswith("?"):
        return Review("blocked")
    baseline=local_signature(owner_text)
    if baseline is not None and baseline!=steps:
        return Review("mismatch")
    # Even a matched proposal has no authorization or execution handle.
    return Review("matched" if baseline==steps else "review_required",command)
