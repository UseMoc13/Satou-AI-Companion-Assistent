"""Strict, user-initiated GUI requests for existing companion_facts rows.

This is an administration protocol, not a memory migration or an LLM tool.
"""
import json
import re
import sqlite3

from satou.memory.character_context import CHARACTERS
from satou.memory.extraction import _SENSITIVE

REQUEST_ID = re.compile(r"^facts-[A-Za-z0-9_-]{1,40}$")
OWNERS = frozenset(("user", "assistant"))
KEYS = frozenset(("name", "likes", "project", "other"))
ACTIONS = frozenset(("list", "edit", "delete"))
PAGE_SIZE = 20


def validate_facts_request(line):
    try:
        if type(line) is not str or len(line.encode("utf-8")) > 2048:
            return None
        packet = json.loads(line)
        if type(packet) is not dict or set(packet) != {"version", "type", "request_id", "payload"}:
            return None
        if type(packet["version"]) is not int or packet["version"] != 1 or packet["type"] != "facts.request":
            return None
        ident, data = packet["request_id"], packet["payload"]
        if type(ident) is not str or not REQUEST_ID.fullmatch(ident) or type(data) is not dict:
            return None
        required = {"character", "owner", "action", "page"}
        if not required <= set(data):
            return None
        if (type(data["character"]) is not str or data["character"] not in CHARACTERS
                or type(data["owner"]) is not str or data["owner"] not in OWNERS
                or type(data["action"]) is not str or data["action"] not in ACTIONS
                or type(data["page"]) is not int or not 0 <= data["page"] <= 999):
            return None
        if data["action"] in ("edit", "delete"):
            required |= {"entry_id", "key", "expected_value"}
            if (type(data.get("entry_id")) is not int or data["entry_id"] <= 0
                    or type(data.get("key")) is not str or data["key"] not in KEYS):
                return None
            if data["owner"] == "assistant" and data["key"] == "name":
                return None
            prior = data.get("expected_value")
            if type(prior) is not str or not 2 <= len(prior) <= 150:
                return None
        if data["action"] == "edit":
            required.add("value")
            value = data.get("value")
            if (type(value) is not str or not 2 <= len(value.strip()) <= 150
                    or any(ord(ch) < 32 or 0xD800 <= ord(ch) <= 0xDFFF for ch in value)
                    or _SENSITIVE.search(value)):
                return None
        if set(data) != required:
            return None
        return ident, data
    except (ValueError, TypeError, UnicodeError, RecursionError):
        return None


def duplicate_hints(facts, target, structured_store):
    """Read-only possible overlaps; never merge or auto-delete either source."""
    if structured_store is None:
        return facts
    scope = "shared" if facts["owner"] == "user" else "character"
    try:
        candidates = structured_store.list_entries(scope, target)
    except (OSError, ValueError, sqlite3.Error):
        return facts
    for fact in facts["items"]:
        if fact["key"] == "name":
            fact["possible_duplicates"] = []
            continue
        category = {"likes": "preference", "project": "project", "other": "note"}[fact["key"]]
        value = " ".join(fact["value"].casefold().split()).strip(" .!?")
        matches = []
        if len(value) >= 5:
            for entry in candidates:
                if entry["category"] != category:
                    continue
                stored = " ".join(entry["content"].casefold().split()).strip(" .!?")
                if value in stored or (len(stored) >= 5 and stored in value):
                    matches.append({"id": entry["id"], "title": entry["title"]})
                if len(matches) == 2:
                    break
        fact["possible_duplicates"] = matches
    return facts
