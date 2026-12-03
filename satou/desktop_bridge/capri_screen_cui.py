"""CUI strict local screen request/result wire, no screenshot or OCR content."""
from __future__ import annotations
from dataclasses import dataclass
import json
import re

_ID = re.compile(r"cuiscreen-[a-f0-9]{32}")
_FILE = re.compile(r"satou-(?:screen|crop|window)-[a-f0-9]{32}\.png")
_RISK = re.compile(r"\b(?:lalu|kemudian|setelah itu|klik|click|hapus|delete|kirim|send|upload|ketik|paste|jalankan|execute|salin|copy|buka)\b", re.I)
_STATES = frozenset(("saved", "read", "found", "not_found", "disabled",
                     "busy", "cancelled", "unavailable", "error",
                     "open_requested", "folder_requested", "no_screenshot", "no_folder"))


def valid_id(value):
    return type(value) is str and _ID.fullmatch(value) is not None


def unique(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("duplicate")
        result[k] = v
    return result


@dataclass(frozen=True, repr=False)
class ScreenRequest:
    request_id: str
    action: str
    scope: str
    query: str


def valid_fields(action, scope, query):
    if type(action) is not str or type(scope) is not str or type(query) is not str:
        return False
    if action == "open":
        return scope in ("latest", "folder") and query == ""
    if action not in ("capture", "read", "find") or scope not in ("screen", "window", "crop"):
        return False
    if scope == "crop" and action != "capture":
        return False
    if action != "find":
        return query == ""
    return (2 <= len(query) <= 80 and query == query.strip()
            and not any(ord(c) < 32 or ord(c) == 127 or c in ";!?" for c in query)
            and not _RISK.search(query)
            and query.casefold() not in ("ini", "itu", "tersebut"))


def validate_request(line):
    if type(line) is not str or len(line) > 1024:
        return None
    try:
        obj = json.loads(line, object_pairs_hook=unique)
    except (ValueError, RecursionError):
        return None
    if (type(obj) is not dict or set(obj) != {"version", "type", "request_id", "payload"}
            or type(obj["version"]) is not int or obj["version"] != 1
            or obj["type"] != "capri.screen.request" or not valid_id(obj["request_id"])):
        return None
    p = obj["payload"]
    if (type(p) is not dict or set(p) != {"action", "scope", "query", "approved"}
            or p["approved"] is not True
            or not valid_fields(p["action"], p["scope"], p["query"])):
        return None
    return ScreenRequest(obj["request_id"], p["action"], p["scope"], p["query"])


def result(state, *, file="", count=0, source=""):
    return {"state": state, "file": file, "count": count, "source": source}


def validate_result(value):
    if type(value) is not dict or set(value) != {"state", "file", "count", "source"}:
        return None
    state, file, count, source = (value[k] for k in ("state", "file", "count", "source"))
    if (type(state) is not str or state not in _STATES or type(file) is not str
            or type(count) is not int or type(source) is not str):
        return None
    if state in ("saved", "open_requested"):
        return value if _FILE.fullmatch(file) and count == 0 and not source else None
    if file:
        return None
    if state == "found":
        return value if 1 <= count <= 20 and source in ("uia", "ocr", "hybrid") else None
    return value if count == 0 and not source else None


def allowed(settings, req):
    # Opening existing files does not grant capture/OCR permission.
    if req.action == "open":
        return req.scope in ("latest", "folder") and req.query == ""
    if getattr(settings, "screen_capture_enabled", False) is not True:
        return False
    if req.action in ("read", "find") and getattr(settings, "screen_ocr_enabled", False) is not True:
        return False
    if (req.scope == "window" or req.action == "find") and getattr(
            settings, "window_inspection_enabled", False) is not True:
        return False
    return True
