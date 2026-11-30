"""H36-C6C: strict, bounded Capri GUI reviewed-planner wire protocol.

Only trusted Capri managed-child IPC, fixed canonical intents, and
human confirmation of a one-shot owner-issued expiring token. This
protocol does not carry raw user text, UIA data, model prose or tool
execution privileges. A model suggestion is only an enum for display.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re

_INTENTS = frozenset({"system", "agent", "notepad", "pc_settings"})
_TOOLS = frozenset({"system_status", "agent_desktop_status",
                    "agent_desktop_notepad_summary", "pc_control"})
_REVIEW_STATES = frozenset({"ready", "off", "busy", "invalid"})
_PROPOSAL_STATES = frozenset({"suggested", "no_proposal", "rejected",
                             "error", "cancelled"})
_ID = re.compile(r"plan-[a-f0-9]{32}\Z")
_TOKEN = re.compile(r"[a-f0-9]{32}\Z")
_TTL_SECONDS = 30.0


@dataclass(frozen=True)
class PlannerPacket:
    kind: str
    request_id: str
    intent: str = ""
    token: str = ""
    accepted: bool = False


@dataclass(frozen=True)
class OwnerReview:
    request_id: str
    token: str
    intent: str
    expires_at: float

    def valid(self, *, now: float, request_id: str, token: str) -> bool:
        return (type(now) is float and now < self.expires_at
                and type(request_id) is str and request_id == self.request_id
                and type(token) is str and token == self.token
                and _ID.fullmatch(self.request_id) is not None
                and _TOKEN.fullmatch(self.token) is not None
                and self.intent in _INTENTS)


def _object_no_duplicates(pairs):
    body = {}
    for key, value in pairs:
        if key in body:
            raise ValueError("duplicate JSON field")
        body[key] = value
    return body


def validate_planner_gui_request(line: str) -> PlannerPacket | None:
    if (type(line) is not str or not 1 <= len(line.encode("utf-8")) <= 512):
        return None
    try:
        obj = json.loads(line, object_pairs_hook=_object_no_duplicates)
    except (ValueError, TypeError, UnicodeError):
        return None
    if (type(obj) is not dict
            or set(obj) != {"version", "type", "request_id", "payload"}
            or type(obj["version"]) is not int or obj["version"] != 1
            or type(obj["request_id"]) is not str
            or _ID.fullmatch(obj["request_id"]) is None
            or type(obj["payload"]) is not dict):
        return None
    kind, data = obj["type"], obj["payload"]
    if kind == "planner.review":
        if (set(data) != {"character", "intent"}
                or data["character"] != "capri"
                or type(data["intent"]) is not str
                or data["intent"] not in _INTENTS):
            return None
        return PlannerPacket("review", obj["request_id"], intent=data["intent"])
    if kind == "planner.decision":
        if (set(data) != {"token", "accepted"}
                or type(data["token"]) is not str
                or _TOKEN.fullmatch(data["token"]) is None
                or type(data["accepted"]) is not bool):
            return None
        return PlannerPacket("decision", obj["request_id"],
                             token=data["token"], accepted=data["accepted"])
    return None


def safe_review_packet(request_id: str, state: str, *,
                       intent: str = "", token: str = "",
                       canonical: str = "") -> dict | None:
    if (type(request_id) is not str or _ID.fullmatch(request_id) is None
            or state not in _REVIEW_STATES
            or any(type(s) is not str for s in (intent, token, canonical))):
        return None
    if state == "ready":
        from satou.tools.capri_reviewed_intent_h36c6b import (
            ReviewedIntent, reviewed_messages,
        )
        if intent not in _INTENTS or _TOKEN.fullmatch(token) is None:
            return None
        source = reviewed_messages(ReviewedIntent(
            "ready", intent, "closed_grammar"))
        if canonical != source[-1]["content"]:
            return None
    elif intent or token or canonical:
        return None
    return {
        "version": 1, "type": "planner.review.result",
        "request_id": request_id,
        "payload": {
            "state": state, "intent": intent, "token": token,
            "canonical": canonical,
        },
    }


def safe_proposal_packet(request_id: str, state: str, tool_id: str = "") -> dict | None:
    if (type(request_id) is not str or _ID.fullmatch(request_id) is None
            or state not in _PROPOSAL_STATES or type(tool_id) is not str):
        return None
    if (state == "suggested" and tool_id not in _TOOLS
            or state != "suggested" and tool_id):
        return None
    return {
        "version": 1, "type": "planner.proposal",
        "request_id": request_id, "payload": {
            "state": state, "tool_id": tool_id,
        },
    }
