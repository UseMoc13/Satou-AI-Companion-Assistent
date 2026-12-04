"""H36-C3B: exact Capri-local PC action messages over private managed IPC.

Only focus_notepad with zero arguments; a session start, transcript, model text
or saved preference cannot authorize execution. Token is a private one-shot
challenge returned to the trusted desktop child, never cloud/model context.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re

_ID = re.compile(r"pca-[a-f0-9]{32}\Z")
_SESSION = re.compile(r"[a-f0-9]{32}\Z")
_NONCE = re.compile(r"[a-f0-9]{64}\Z")
_TOKEN = re.compile(r"[a-f0-9]{32}\Z")
MAX_BYTES = 512


@dataclass(frozen=True)
class PcActionEvent:
    kind: str
    request_id: str
    session_id: str
    generation: int
    token: str | None = None
    accepted: bool = False


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate_key")
        obj[key] = value
    return obj


def validate_pc_action_packet(line: str, *, expected_nonce: str | None) -> PcActionEvent | None:
    if (type(line) is not str or type(expected_nonce) is not str
            or not _NONCE.fullmatch(expected_nonce)):
        return None
    try:
        if len(line.encode("utf-8", "strict")) > MAX_BYTES:
            return None
        obj = json.loads(line, object_pairs_hook=_unique)
    except (TypeError, ValueError, UnicodeError):
        return None
    if (type(obj) is not dict or set(obj) !=
            {"version", "type", "request_id", "payload"}
            or type(obj["version"]) is not int or obj["version"] != 1
            or obj["type"] not in ("pc.action.prepare", "pc.action.decision")
            or type(obj["request_id"]) is not str
            or not _ID.fullmatch(obj["request_id"])):
        return None
    p = obj["payload"]
    if type(p) is not dict:
        return None
    common = {"character", "nonce", "session_id", "generation"}
    extra = ({"action", "arguments"} if obj["type"] == "pc.action.prepare"
             else {"token", "accepted"})
    if set(p) != common | extra:
        return None
    sid, gen = p["session_id"], p["generation"]
    if (p["character"] != "capri" or type(p["nonce"]) is not str
            or p["nonce"] != expected_nonce or type(sid) is not str
            or not _SESSION.fullmatch(sid) or type(gen) is not int
            or not 1 <= gen <= 2**53-1):
        return None
    if obj["type"] == "pc.action.prepare":
        if (type(p["action"]) is not str or p["action"] != "focus_notepad"
                or type(p["arguments"]) is not dict or p["arguments"] != {}):
            return None
        return PcActionEvent("prepare", obj["request_id"], sid, gen)
    if (type(p["token"]) is not str or not _TOKEN.fullmatch(p["token"])
            or type(p["accepted"]) is not bool):
        return None
    return PcActionEvent("decision", obj["request_id"], sid, gen,
                         p["token"], p["accepted"])
