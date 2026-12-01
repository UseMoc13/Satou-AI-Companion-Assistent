"""H41 persistent, local-only approval for three registered browsers.

The local Settings UI confirms one exact path and its bounded SHA-256 receipt.
Only fixed keys are accepted. A digest is not a publisher signature and does
not eliminate a file replacement race. No arbitrary executable or model grant.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re

from satou.tools.ciae_application_preview_h41 import discover_app_paths, resolve_app
from satou.tools.ciae_app_approval_h41 import issue_approval
from satou.tools.ciae_browser_delivery_h41 import _identity

VERSION = "h41-explicit-v1"
MAX_BYTES = 128 * 1024 * 1024
KEYS = {name: ("SATOU_CAPRI_BROWSER_" + name.upper() + "_RECEIPT",
               "capri_browser_" + name + "_receipt")
        for name in ("firefox", "chrome", "msedge")}


def valid_receipt(value):
    return type(value) is str and (value == "off" or
        re.fullmatch(VERSION + r":[0-9a-f]{64}", value) is not None)


def fingerprint(path, *, max_bytes=MAX_BYTES):
    """Same fixed ASCII path + NUL + file bytes algorithm as Settings UI."""
    if type(path) is not str or not path.isascii():
        raise ValueError("unsupported_path")
    p = Path(path)
    before = _identity(path)
    size = p.stat().st_size
    if not 0 < size <= max_bytes:
        raise ValueError("unsupported_size")
    digest = hashlib.sha256(os.path.abspath(path).lower().encode("ascii") + b"\0")
    read = 0
    with p.open("rb") as stream:
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            read += len(chunk)
            if read > max_bytes:
                raise ValueError("unsupported_size")
            digest.update(chunk)
    if read != size or _identity(path) != before:
        raise ValueError("identity_changed")
    return (VERSION + ":" + digest.hexdigest(), *before)


def persisted_receipt(settings, browser, *, root):
    """Compare startup and current local settings; no inventory or dispatch."""
    from satou.tools.capri_local_tool_consent_h36c7b import live_preferences
    pair = KEYS.get(browser)
    if pair is None:
        return None
    key, attr = pair
    value = getattr(settings, attr, "off")
    live = live_preferences(root)
    if value == "off" or not valid_receipt(value) or not live or live.get(key) != value:
        return None
    return value


def resolve_approval(settings, browser, *, root, authorize,
                     inventory=discover_app_paths, identity=fingerprint, platform=None):
    """Convert a confirmed persisted identity to an in-process receipt."""
    expected = persisted_receipt(settings,browser,root=root)
    if expected is None:
        return None
    try:
        if authorize() is not True:
            return None
        status, row = resolve_app(browser,inventory())
        if status != "candidate" or row is None:
            return None
        def checked(path):
            observed = identity(path)
            if type(observed) is not tuple or not observed or observed[0] != expected:
                raise ValueError("identity_changed")
            return observed
        return issue_approval(row,scope="browser",confirmed=True,authorize=authorize,
                              inventory=inventory,identity=checked,platform=platform)
    except (OSError,ValueError,TypeError,AttributeError):
        return None
