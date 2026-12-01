"""H40 adaptive routing research: local proposals only, never dispatch.

The route is a classification, not a permission or a provider call.
Unknown requests remain review-only. A separate opt-in runtime bridge may use fast candidates.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

from satou.tools.agent_desktop_suite_catalog_h36 import classify, Intent
from satou.tools.ciae_intent_gate_h40 import bind, _explicit_variant

# Only these clear, low-complexity operations are eligible for the fast lane.
# Other operations may still be supported by the existing H36 runtime.
_FAST_APPS = frozenset({"calculator", "notepad", "paint", "file explorer"})
_APP_OPS = frozenset({"launch","close_app","focus_window","minimize","maximize","restore","snapshot"})
_READ_OPS = frozenset({"list_apps","list_windows","active_window","list_displays","version","permissions"})
_PREFIX = "agent_desktop_"


@dataclass(frozen=True)
class Route:
    lane: str
    reason: str
    intent: Intent | None = None


def fast_scope(intent):
    """Check a typed intent independently before granting the expanded lane."""
    from satou.tools.agent_desktop_suite_adapter_h36 import validate_intent
    from satou.tools.ciae_tool_catalog_h40 import schema, decode
    try:
        if type(intent) is not Intent or not validate_intent(intent):
            return False
        op = intent.tool_id.removeprefix(_PREFIX)
        names = schema(intent.tool_id)["function"]["parameters"]["required"]
        if len(names) != len(intent.args) or decode(intent.tool_id,dict(zip(names,intent.args)),(intent.tool_id,)) != intent:
            return False
        return ((op in _READ_OPS and not intent.args) or
                (op in _APP_OPS and len(intent.args)==1 and intent.args[0] in _FAST_APPS))
    except (AttributeError,ValueError,TypeError,KeyError):
        return False


def route(text):
    if (type(text) is not str or not 4 <= len(text) <= 1400
            or any(ord(c)<32 or ord(c)==127 for c in text)):
        return Route("review", "invalid_request")
    # The binding gate owns negation, conditions and quoted literal handling.
    preliminary = bind(text, None)
    if preliminary.status in {"no_action","information_only"}:
        return Route("no_action", preliminary.status)
    if preliminary.status in {"condition_review_required","context_review_required","sequence_review_required"}:
        return Route("review", preliminary.status)
    visible = re.sub(r'"[^"]*"', '""', text).casefold()
    if re.search(r"\b(tak perlu|tidak perlu|nggak perlu|gak perlu|ga usah|urungkan|jgn|janganlah)\b",visible):
        return Route("no_action","negative_variant")
    if re.search(r"\b(seandainya|andaikan|sebelum|sesudah|setelah|sampai|bila)\b",visible):
        return Route("review","condition_or_timing")
    if re.search(r"\b(aku mau|saya mau|aku ingin|saya ingin|aku pengin|aku pengen|saya perlu)\b",visible):
        return Route("review","desire_not_instruction")
    local = classify(text)
    if local is None:
        local = _explicit_variant(text)
    if local is not None:
        checked = bind(text,local)
        if checked.status != "bound_candidate":
            return Route("review",checked.status)
        op = local.tool_id.removeprefix(_PREFIX)
        if op in _READ_OPS and not local.args:
            return Route("fast_candidate","validated_read",checked.intent)
        if op in _APP_OPS and len(local.args)==1 and local.args[0] in _FAST_APPS:
            if visible.rstrip().endswith("?"):
                return Route("review","question_not_instruction")
            return Route("fast_candidate","validated_explicit_app",checked.intent)
        return Route("review","outside_fast_scope")
    if visible.rstrip().endswith("?"):
        return Route("review","question_not_instruction")
    if re.search(r"\b(buka|bukakan|bukain|jalankan|tutup|klik|ketik|tulis|fokus|cari|lihat|baca|pindahkan|hapus)\b",visible):
        return Route("reasoning_review","unbound_tool_language")
    return Route("chat","no_local_tool_intent")
