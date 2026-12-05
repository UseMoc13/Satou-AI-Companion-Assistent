"""Owner-editable local fixed dialogue. Never treat text as instructions or tool data."""
from __future__ import annotations
import json
from pathlib import Path
from functools import lru_cache
from satou.voice.audio_bank_manager import safe_path

MAX_BYTES = 131072


def _unique(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("duplicate")
        result[k] = v
    return result


def valid_text(value):
    return (type(value) is str and 8 <= len(value) <= 160
            and value == value.strip() and all(c.isprintable() and ord(c) <= 0xffff for c in value))


def read(path):
    if not safe_path(path):
        raise ValueError("unsafe path")
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("size")
    obj = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique)
    if (type(obj) is not dict or set(obj) != {"version", "phrases"}
            or type(obj["version"]) is not int or obj["version"] != 1
            or type(obj["phrases"]) is not dict
            or not all(valid_text(v) for v in obj["phrases"].values())):
        raise ValueError("schema")
    return obj["phrases"]


def root_path(root=None):
    if root is None:
        from satou.settings import ROOT
        root = ROOT
    return Path(root)


@lru_cache(maxsize=4)
def defaults(root):
    return read(root / "config" / "capri-dialogue.defaults.json")


def snapshot(root=None):
    root = root_path(root)
    try:
        base = defaults(root)
    except (OSError, ValueError, RecursionError):
        return {}, {}
    try:
        custom = read(root / "workspace" / "avatar" / "capri-dialogue.json")
        if not custom.keys() <= base.keys():
            raise ValueError("unknown cue")
        # Existing Settings saves may contain a full copy of the old defaults.
        # Drop only untouched old-default values; keep the owner's real edits.
        try:
            previous = read(root / "config" / "capri-dialogue.migration-v1.json")
        except (OSError, ValueError, RecursionError):
            previous = {}
        custom = {key: value for key, value in custom.items()
                  if not (previous.get(key) == value and base.get(key) != value)}
    except (OSError, ValueError, RecursionError):
        custom = {}
    return base, custom


def phrase(key, default, *, root=None, bank=None):
    base, custom = snapshot(root) if bank is None else bank
    # If source defaults ever drift, fail back to the original source.
    return custom.get(key, default) if base.get(key) == default else default


def original_phrase(group, default, *, root=None, bank=None):
    base, custom = snapshot(root) if bank is None else bank
    for key, value in base.items():
        if key.startswith(group + ".") and value == default:
            return custom.get(key, default)
    return default
