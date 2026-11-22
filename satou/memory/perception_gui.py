"""S13-D2D2B: strict local-only GUI review wire protocol for perceptions.

Only the settings UI may list or explicitly dismiss a shown, bounded
snapshot. No LLM, remote API, or chat output can invoke this protocol.
"""
import json
import re

from satou.memory.perception_signals import SUPPORTED_KEYS

REQUEST_ID = re.compile(r"^perception-[A-Za-z0-9_-]{1,40}$")
CHARACTERS = frozenset(("satou", "capri"))
ACTIONS = frozenset(("list", "dismiss"))
DAY = re.compile(r"^20[0-9]{2}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12][0-9]|3[01])$")
MAX_REQUEST_BYTES = 2048


def _unique_dict(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("Duplicate JSON key")
        out[key] = value
    return out


def validate_perception_payload(data):
    if (type(data) is not dict
            or type(data.get("character")) is not str
            or type(data.get("action")) is not str):
        return None
    if data["character"] not in CHARACTERS or data["action"] not in ACTIONS:
        return None
    if data["action"] == "list":
        return dict(data) if set(data) == {"character", "action"} else None
    if set(data) != {"character", "action", "perception_id",
                     "expected_last_day", "expected_mentions"}:
        return None
    key = data["perception_id"]
    stamp = data["expected_last_day"]
    mentions = data["expected_mentions"]
    if (type(key) is not str or key not in SUPPORTED_KEYS
            or type(stamp) is not str or DAY.fullmatch(stamp) is None
            or type(mentions) is not int or not 1 <= mentions <= 12):
        return None
    return dict(data)


def validate_perception_request(line):
    if type(line) is not str:
        return None
    try:
        if len(line.encode("utf-8")) > MAX_REQUEST_BYTES:
            return None
        packet = json.loads(line, object_pairs_hook=_unique_dict)
        if (type(packet) is not dict
                or set(packet) != {"version", "type", "request_id", "payload"}
                or type(packet["version"]) is not int or packet["version"] != 1
                or packet["type"] != "perception.request"
                or type(packet["request_id"]) is not str
                or REQUEST_ID.fullmatch(packet["request_id"]) is None):
            return None
        data = validate_perception_payload(packet["payload"])
        return (packet["request_id"], data) if data is not None else None
    except (TypeError, ValueError, UnicodeError, RecursionError, OverflowError):
        return None
