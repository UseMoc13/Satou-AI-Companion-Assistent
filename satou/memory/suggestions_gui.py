"""S13-D2C2: strict GUI review protocol for local memory suggestions.

A Settings GUI may LIST pending drafts or explicitly APPROVE/DISMISS one
already displayed snapshot. LLM messages and tools cannot invoke this API.
"""
import json
import re

REQUEST_ID = re.compile(r"^suggestions-[A-Za-z0-9_-]{1,40}$")
CHARACTERS = frozenset(("satou", "capri"))
ACTIONS = frozenset(("list", "approve", "dismiss"))
MAX_REQUEST_BYTES = 4096
MAX_CONTENT = 280


def _unique_dict(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError("Duplicate JSON key")
        data[key] = value
    return data


def validate_suggestions_payload(data):
    """Return a sanitized payload or None, never coerce bool into an ID."""
    if type(data) is not dict:
        return None
    if type(data.get("character")) is not str or type(data.get("action")) is not str:
        return None
    if data["character"] not in CHARACTERS or data["action"] not in ACTIONS:
        return None
    action = data["action"]
    if action == "list":
        return dict(data) if set(data) == {"character", "action"} else None
    if set(data) != {"character", "action", "suggestion_id", "expected_content"}:
        return None
    ident, snapshot = data["suggestion_id"], data["expected_content"]
    if (type(ident) is not int or not 1 <= ident <= 2_147_483_647
            or type(snapshot) is not str or not 2 <= len(snapshot) <= MAX_CONTENT
            or not snapshot.strip() or any(ord(c) < 32 for c in snapshot)
            or any(0xD800 <= ord(c) <= 0xDFFF for c in snapshot)):
        return None
    return dict(data)


def validate_suggestions_request(line):
    if type(line) is not str:
        return None
    try:
        if len(line.encode("utf-8")) > MAX_REQUEST_BYTES:
            return None
        packet = json.loads(line, object_pairs_hook=_unique_dict)
        if (type(packet) is not dict or set(packet) != {"version", "type", "request_id", "payload"}
                or type(packet["version"]) is not int or packet["version"] != 1
                or packet["type"] != "suggestions.request"
                or type(packet["request_id"]) is not str
                or REQUEST_ID.fullmatch(packet["request_id"]) is None):
            return None
        payload = validate_suggestions_payload(packet["payload"])
        return (packet["request_id"], payload) if payload is not None else None
    except (TypeError, ValueError, RecursionError, UnicodeError, OverflowError):
        return None
