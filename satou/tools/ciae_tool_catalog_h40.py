"""CIAE H40 proposal catalog and local retrieval. Never executes a tool."""
from __future__ import annotations

from dataclasses import dataclass
from collections import Counter
import math
import re
import unicodedata

from satou.tools.agent_desktop_suite_catalog_h36 import SPECS, TEST_APPS, SAFE_KEYS, request
from satou.tools.agent_desktop_suite_adapter_h36 import validate_intent

PREFIX = "agent_desktop_"
NO_ARGS = frozenset({"list_apps", "list_windows", "active_window", "list_displays",
    "read_notepad", "clipboard_get", "clipboard_clear", "list_notifications", "version", "permissions"})
APP_ONLY = frozenset({"snapshot", "list_surfaces", "launch", "focus_window",
    "minimize", "maximize", "restore", "screenshot", "ocr", "close_app"})
ELEMENT = frozenset({"find", "get", "click", "check", "uncheck", "expand", "collapse",
    "scroll_to", "double_click", "triple_click", "right_click", "hover", "focus_element"})
LIMITED = frozenset({"open_system_surface", "list_notifications", "dismiss_notification",
    "list_surfaces", "press", "check", "uncheck", "expand", "collapse", "scroll",
    "scroll_to", "select", "drag", "double_click", "triple_click", "right_click", "hover", "focus_element"})
# A conservative single-step projection. Sequences are deliberately omitted
# until the planner can validate each step and its preconditions.
ALIASES = {
    "launch": "buka jalankan bukain hidupkan start open aplikasi program kalkulator calculator notepad paint",
    "close_app": "tutup keluar close quit aplikasi kalkulator calculator",
    "list_apps": "aplikasi program berjalan terbuka lagi jalan running apps daftar",
    "list_windows": "jendela window daftar terbuka",
    "active_window": "jendela fokus aktif foreground sekarang",
    "snapshot": "lihat ui antarmuka elemen interface inspect tampilan",
    "read_notepad": "baca isi editor dokumen teks notepad read",
    "set_value": "tulis ganti isi teks editor notepad",
    "type": "ketik input teks notepad",
    "click": "klik tekan tombol angka kalkulator calculator",
    "press": "keyboard shortcut hotkey tekan ctrl",
    "find": "cari temukan elemen ui",
    "clipboard_get": "baca clipboard papan klip salinan",
    "clipboard_set": "isi salin copy clipboard",
    "clipboard_clear": "kosongkan bersihkan clear clipboard",
    "list_notifications": "baca lihat notifikasi pemberitahuan notification",
    "open_system_surface": "buka panel notifikasi action center start menu",
    "focus_window": "pindah fokus aktifkan jendela",
    "resize_window": "ubah ukuran besarkan kecilkan jendela",
    "move_window": "geser pindah posisi jendela",
    "screenshot": "tangkap layar screenshot gambar",
    "ocr": "baca teks gambar ocr",
}


def _string(limit=250, enum=None):
    out = {"type": "string", "minLength": 1, "maxLength": limit}
    if enum is not None:
        out["enum"] = sorted(enum)
    return out


def _integer(lo, hi):
    return {"type": "integer", "minimum": lo, "maximum": hi}


def fields(op):
    app = _string(80)
    test_app = _string(80, TEST_APPS)
    if op in NO_ARGS:
        return {}
    if op in APP_ONLY:
        if op == "launch":
            app = _string(80, {"calculator", "notepad", "paint", "file explorer"})
        elif op == "close_app":
            app = test_app
        return {"app": app}
    if op in ELEMENT:
        target = (_string(80, {"calculator"}) if op == "click" else
                  test_app if op not in {"find", "get"} else app)
        return {"app": target, "element": _string()}
    if op in {"type", "set_value"}:
        return {"app": _string(80, {"notepad"}), "text": _string(1000)}
    if op == "press":
        return {"app": test_app, "key": _string(30, SAFE_KEYS)}
    if op == "drag":
        return {"app": _string(80, {"paint"}), "source": _string(), "target": _string()}
    if op == "select":
        return {"app": test_app, "element": _string(), "option": _string()}
    if op == "scroll":
        return {"app": test_app, "element": _string(), "direction": _string(8, {"up","down","left","right"})}
    if op == "resize_window":
        return {"app": app, "width": _integer(200,7680), "height": _integer(150,4320)}
    if op == "move_window":
        return {"app": app, "x": _integer(-16000,16000), "y": _integer(-16000,16000)}
    if op == "clipboard_set":
        return {"text": _string(1000)}
    if op == "open_system_surface":
        return {"surface": _string(20, {"action-center","start-menu"})}
    if op == "dismiss_notification":
        return {"index": _integer(1,20), "app": _string(100)}
    if op == "wait":
        return {"seconds": _integer(1,5)}
    return None


@dataclass(frozen=True)
class Entry:
    tool_id: str
    group: str
    description: str
    example: str
    status: str


def catalog():
    # Fresh immutable entries; status describes evidence, not runtime consent.
    return tuple(Entry(s.tool_id, s.group, s.description, s.example,
                       "known_limitation_or_native_pending" if s.tool_id.removeprefix(PREFIX) in LIMITED
                       else "implemented_native_coverage_varies")
                 for s in SPECS.values() if fields(s.tool_id.removeprefix(PREFIX)) is not None)


def schema(tool_id):
    if tool_id not in SPECS:
        raise ValueError("unknown_tool")
    props = fields(tool_id.removeprefix(PREFIX))
    if props is None:
        raise ValueError("unsupported_proposal")
    spec = SPECS[tool_id]
    return {"type": "function", "function": {
        "name": tool_id,
        "description": spec.description + ". Contoh: " + spec.example +
            (". Kompatibilitas native belum lengkap." if tool_id.removeprefix(PREFIX) in LIMITED else ""),
        "parameters": {"type": "object", "properties": props,
                       "required": list(props), "additionalProperties": False}}}


def decode(tool_id, arguments, allowed):
    """Parse only a proposal in the exact offered shortlist; never authorize."""
    if type(tool_id) is not str or tool_id not in allowed or tool_id not in SPECS:
        raise ValueError("unknown_tool")
    props = fields(tool_id.removeprefix(PREFIX))
    if props is None or type(arguments) is not dict or set(arguments) != set(props):
        raise ValueError("bad_arguments")
    for key, spec in props.items():
        value = arguments[key]
        if spec["type"] == "string":
            if (type(value) is not str or not spec["minLength"] <= len(value) <= spec["maxLength"]
                    or any(ord(c) < 32 or ord(c) == 127 for c in value)):
                raise ValueError("bad_argument")
            if "enum" in spec and value not in spec["enum"]:
                raise ValueError("bad_enum")
        elif type(value) is not int or not spec["minimum"] <= value <= spec["maximum"]:
            raise ValueError("bad_integer")
    intent = request(tool_id, *(arguments[key] for key in props))
    if not validate_intent(intent):
        raise ValueError("invalid_intent")
    return intent


def tokens(text):
    return re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKC", text).casefold())


def features(text, *, fuzzy):
    words = tokens(text)
    out = Counter("w:" + word for word in words)
    if fuzzy:
        for word in words:
            if len(word) >= 3:
                padded = "^" + word + "$"
                out.update("g:" + padded[i:i+3] for i in range(len(padded)-2))
    return out


def _cosine(a, b):
    denom = math.sqrt(sum(v*v for v in a.values()) * sum(v*v for v in b.values()))
    return sum(v*b.get(k,0) for k,v in a.items()) / denom if denom else 0.0


def shortlist(text, *, k=6, fuzzy=True, include_limited=False):
    """Local lexical + character ngram retrieval, not an embedding model.
    Scores are ranking signals only. No execution, permission or intent claim.
    """
    if type(text) is not str or not 1 <= len(text) <= 1400 or type(k) is not int or not 1 <= k <= 12:
        raise ValueError("bad_query")
    query = features(text, fuzzy=fuzzy)
    ranked = []
    for entry in catalog():
        if not include_limited and entry.status.startswith("known_"):
            continue
        op = entry.tool_id.removeprefix(PREFIX)
        doc = entry.description + " " + entry.example + " " + ALIASES.get(op, "")
        score = _cosine(query, features(doc, fuzzy=fuzzy))
        if score > 0:
            ranked.append((entry.tool_id, score))
    return tuple(sorted(ranked, key=lambda x: (-x[1], x[0]))[:k])
