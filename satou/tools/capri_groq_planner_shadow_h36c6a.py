"""H36-C6A strict Groq *proposal-only* planning contract.

The cloud may see only source-controlled synthetic sample text and a static
bounded enum. No live user chat, UIA tree, screenshot, window title, file,
memory, clipboard, log, locale or device status is ever used here. This
module has NO import/dispatch path to a desktop executor or permission token.
"""
from __future__ import annotations

from dataclasses import dataclass
import json

# Distinct, public, source-owned examples, not a template interpolating
# user text or UI observations. Keep the set intentionally small.
FIXTURES: dict[str, str] = {
    "system": "Synthetic example: suggest a local tool to check OS and Python versions.",
    "agent": "Synthetic example: suggest a tool to check if Agent Desktop is ready.",
    "notepad": "Synthetic example: suggest a tool to count Notepad UI elements without reading text.",
    "pc_settings": "Synthetic example: navigate to PC Control settings to request manual Notepad focus.",
}
# This is a suggestion vocabulary, NOT the desktop executor allowlist.
SHADOW_IDS = frozenset({
    "system_status", "agent_desktop_status",
    "agent_desktop_notepad_summary", "pc_control",
})
_PC_ONLY = "pc_control"
_FUNCTION = "suggest_capri_local_tool"
OUTCOMES = frozenset({"suggested", "no_proposal", "rejected"})


@dataclass(frozen=True)
class ShadowProposal:
    fixture: str
    outcome: str
    tool_id: str = ""
    reason: str = ""

    def report(self) -> str:
        # Never render raw model responses or untrusted function arguments.
        return (f"[H36-C6A] fixture={self.fixture}; outcome={self.outcome}; "
                f"tool={self.tool_id or 'none'}; reason={self.reason or 'none'}; "
                "executed=false; desktop_read=false; ui_uploaded=false")


def permitted_suggestions(registry_ids: set[str],
                          *, agent_opt_in: bool) -> tuple[str, ...]:
    """Independent local registry check; PC result is navigation-only."""
    if type(registry_ids) not in (set, frozenset) or type(agent_opt_in) is not bool:
        raise TypeError("Trusted local catalog and opt-in are required")
    names = set((SHADOW_IDS - {_PC_ONLY}) & registry_ids)
    if agent_opt_in:
        names.add(_PC_ONLY)
    return tuple(sorted(names))


def synthetic_messages(fixture: str) -> list[dict]:
    if type(fixture) is not str or fixture not in FIXTURES:
        raise ValueError("Unknown synthetic fixture")
    # Never insert user-provided content into either message.
    return [
        {"role": "system", "content":
         "You are evaluating a synthetic, proposal-only tool planner. "
         "Suggest at most one tool from the provided enum. "
         "Do not execute tools or claim to have inspected a computer."},
        {"role": "user", "content": FIXTURES[fixture]},
    ]


def synthetic_tool_schema(permitted: tuple[str, ...]) -> list[dict]:
    if (type(permitted) is not tuple or not permitted or
            len(permitted) != len(set(permitted)) or
            any(type(name) is not str or name not in SHADOW_IDS for name in permitted)):
        raise ValueError("Invalid shadow tool enum")
    return [{
        "type": "function",
        "function": {
            "name": _FUNCTION,
            "description": "Suggest one read-only tool ID or Settings-only navigation. "
                           "This is a non-executable shadow recommendation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "tool_id": {"type": "string", "enum": list(permitted)},
                },
                "required": ["tool_id"],
                "additionalProperties": False,
            },
        },
    }]


def _unique_object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("Duplicate JSON key")
        out[key] = value
    return out


def parse_shadow_response(raw: dict, *, fixture: str,
                          permitted: tuple[str, ...]) -> ShadowProposal:
    """Convert an untrusted response into a safe enum-only diagnostic.

    Never treat a tool call, a result or F8 as approval. Never execute a tool.
    Reject duplicate, multiple, malformed, oversized or unpermitted calls.
    """
    if fixture not in FIXTURES:
        raise ValueError("Unknown fixture")
    if type(raw) is not dict or type(permitted) is not tuple:
        return ShadowProposal(fixture, "rejected", reason="invalid_response")
    try:
        choices = raw["choices"]
        if type(choices) is not list or len(choices) != 1:
            raise ValueError("invalid choice count")
        entry = choices[0]
        if type(entry) is not dict:
            raise ValueError("invalid choice")
        message = entry["message"]
        if type(message) is not dict:
            raise ValueError("invalid message")
        calls = message.get("tool_calls")
        finish = entry.get("finish_reason")
        if not calls:
            if finish in ("stop", "length") and calls in (None, []):
                return ShadowProposal(fixture, "no_proposal", reason="model_declined")
            raise ValueError("invalid missing calls")
        if finish != "tool_calls" or type(calls) is not list or len(calls) != 1:
            raise ValueError("not exactly one function")
        call = calls[0]
        if type(call) is not dict or call.get("type") != "function":
            raise ValueError("invalid function call")
        func = call["function"]
        if type(func) is not dict or func.get("name") != _FUNCTION:
            raise ValueError("wrong function")
        encoded = func["arguments"]
        if type(encoded) is not str or len(encoded) > 220:
            raise ValueError("invalid args length")
        arguments = json.loads(encoded, object_pairs_hook=_unique_object)
        if type(arguments) is not dict or set(arguments) != {"tool_id"}:
            raise ValueError("invalid schema")
        selected = arguments["tool_id"]
        if type(selected) is not str or selected not in SHADOW_IDS or selected not in permitted:
            raise ValueError("not permitted")
        return ShadowProposal(fixture, "suggested", tool_id=selected,
                              reason="shadow_only")
    except (KeyError, TypeError, ValueError, IndexError, OverflowError):
        return ShadowProposal(fixture, "rejected", reason="invalid_or_unauthorized")


def synthetic_expected(fixture: str) -> str:
    """QA expectation only; never used as a model answer or execution command."""
    mapping = {
        "system": "system_status",
        "agent": "agent_desktop_status",
        "notepad": "agent_desktop_notepad_summary",
        "pc_settings": "pc_control",
    }
    if fixture not in mapping:
        raise ValueError("Unknown fixture")
    return mapping[fixture]
