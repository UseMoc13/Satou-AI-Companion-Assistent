"""H40 local intent binding for shadow proposals; not an execution grant.

A model's typed result is a candidate. Only exact agreement with a local,
supported request can become a bound candidate. Unrecognized paraphrases
remain review_required rather than being silently executed or discarded.
"""
from __future__ import annotations
from dataclasses import dataclass
import re

from satou.tools.agent_desktop_suite_catalog_h36 import classify, Intent
from satou.tools.agent_desktop_suite_adapter_h36 import validate_intent
from satou.tools.ciae_tool_catalog_h40 import schema, decode

@dataclass(frozen=True)
class Binding:
    status: str
    intent: Intent | None = None
    condition: str | None = None


def _project(intent):
    if not validate_intent(intent):
        raise ValueError("invalid_intent")
    names = schema(intent.tool_id)["function"]["parameters"]["required"]
    if len(names) != len(intent.args):
        raise ValueError("invalid_arguments")
    return decode(intent.tool_id, dict(zip(names,intent.args)), (intent.tool_id,))


# Deliberately finite, independent of the model's proposed tool or target.
# This shadow extension is not live routing and never treats desire as a command.
_TARGETS = {"notepad":"notepad", "paint":"paint", "calculator":"calculator",
            "kalkulator":"calculator", "calkulator":"calculator",
            "kalkulatr":"calculator", "notepd":"notepad", "paimt":"paint"}
_VERBS = {"buka":"buka", "bukakan":"buka", "bukain":"buka",
          "jalankan program":"buka", "jalankan aplikasi":"buka",
          "alihkan fokus ke":"fokus ke",
          "kecilkan jendela":"minimize", "besarkan jendela":"maximize",
          "perlihatkan elemen antarmuka":"lihat antarmuka"}
# Keep the grammar fully anchored: no conditions, quotes, paths or extra actions.
def _explicit_variant(text):
    match = re.fullmatch(
        r"(?:(?:capri, |capri |tolong )?)(buka|bukakan|bukain|jalankan program|jalankan aplikasi|alihkan fokus ke|kecilkan jendela|besarkan jendela|perlihatkan elemen antarmuka) ([a-z]+)(?: dong| ya)?[.!]?",
        text.casefold())
    if not match or match[2] not in _TARGETS:
        return None
    return classify(_VERBS[match[1]] + " " + _TARGETS[match[2]], allow_sequence=False)


def bind(text, proposal):
    if (type(text) is not str or not 4 <= len(text) <= 1400
            or any(ord(c)<32 or ord(c)==127 for c in text)):
        return Binding("invalid_request")
    # Keep user conditions, not model guesses. Never remove a condition
    # and dispatch its action as though unconditional.
    visible = re.sub(r'"[^"]*"', '""', text).casefold()
    if re.search(r"\b(jangan|batal|batalkan|tidak usah|nggak usah|bukan perintah)\b",visible):
        return Binding("no_action")
    if re.search(r"\b(apa fungsi|tool apa|sarankan tool|contoh perintah|bagaimana cara|apa itu)\b",visible):
        return Binding("information_only")
    if re.search(r"\b(kalau|jika|apabila|hanya jika|asalkan|kecuali)\b",visible):
        return Binding("condition_review_required")
    # A specific known condition is represented rather than appended to app.
    match = re.fullmatch(r'(Klik tombol "(?:One|Two|Three|Four|Five|Six|Seven|Eight|Nine)" di kalkulator) \(display awal 0\)',text,re.I)
    if match:
        expected = classify(match[1])
        try:
            if proposal is not None and _project(proposal) == _project(expected):
                return Binding("condition_review_required",expected,"calculator_display_equals_0")
        except (ValueError,TypeError,AttributeError,KeyError):
            pass
        return Binding("condition_review_required")
    if "(" in visible or ")" in visible:
        return Binding("context_review_required")
    local=classify(text)
    if local is None:
        local=_explicit_variant(text)
    if local is None:
        return Binding("review_required" if proposal is not None else "unrecognized")
    if local.tool_id=="agent_desktop_sequence":
        return Binding("sequence_review_required")
    try:
        expected=_project(local)
        if proposal is None:
            return Binding("missing_proposal")
        candidate=_project(proposal)
    except (ValueError,TypeError,AttributeError,KeyError):
        return Binding("invalid_proposal")
    if candidate!=expected:
        return Binding("proposal_mismatch")
    return Binding("bound_candidate",expected)
