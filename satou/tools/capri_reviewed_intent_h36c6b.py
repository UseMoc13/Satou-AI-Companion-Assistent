"""H36-C6B privacy-first reviewer for typed, bounded user *intents*.

Strict closed-domain local grammar. Actual user text NEVER enters Groq:
it is mapped to a source-owned canonical intent, or denied locally.
No screen, UIA, window title, file, memory, voice, chat history, or tools.
This is suggestion-only; no authorization or execution can arise here.

This is NOT a comprehensive PII detector. Unsupported/ambiguous language
fails closed rather than claiming private data has been sanitized.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

from satou.tools.capri_groq_planner_shadow_h36c6a import (
    synthetic_expected,
    synthetic_tool_schema,
    SHADOW_IDS,
)

_INTENTS: dict[str, frozenset[str]] = {
    "system": frozenset({
        "cek status komputer", "cek status sistem", "cek versi python",
        "periksa status komputer", "periksa status sistem",
        "lihat status komputer", "tampilkan status sistem",
        "check computer status", "check python version",
    }),
    "agent": frozenset({
        "cek status agent desktop", "cek status agen desktop",
        "periksa status agent desktop", "apakah agent desktop siap",
        "check agent desktop status",
    }),
    "notepad": frozenset({
        "cek jumlah elemen notepad", "ringkasan ui notepad",
        "hitung elemen ui notepad", "lihat jumlah elemen notepad",
        "count notepad ui elements",
    }),
    "pc_settings": frozenset({
        "buka pengaturan pc control", "buka pengaturan fokus notepad",
        "tampilkan pengaturan pc control",
        "open pc control settings",
    }),
}
_CANONICAL: dict[str, str] = {
    "system": "A person asked to check local operating system and Python version status. Suggest a relevant local tool only; do not execute.",
    "agent": "A person asked to check Agent Desktop readiness status. Suggest a relevant local tool only; do not inspect any computer.",
    "notepad": "A person asked for the count of Notepad accessibility UI elements, not their text. Suggest a relevant local tool only; do not inspect.",
    "pc_settings": "A person asked to open PC Control settings for a later separately authorized Notepad focus. Suggest settings navigation only, not a focus action.",
}
assert set(_INTENTS) == set(_CANONICAL)
for _intent, _names in _INTENTS.items():
    assert len(_names) > 0 and all(
        re.fullmatch(r"[a-z ]{8,80}", name) is not None for name in _names
    )
    assert len(_CANONICAL[_intent]) <= 210

_STATUS = frozenset({"ready", "rejected"})


@dataclass(frozen=True)
class ReviewedIntent:
    status: str
    intent: str = ""
    reason: str = ""
    origin: str = "terminal_typed"

    def accepted(self) -> bool:
        return (
            type(self) is ReviewedIntent and self.status == "ready"
            and self.origin == "terminal_typed"
            and self.reason == "closed_grammar"
            and self.intent in _INTENTS
        )

    def diagnostic(self) -> str:
        safe_intent = self.intent if self.intent in _INTENTS else "none"
        safe_status = self.status if self.status in _STATUS else "rejected"
        safe_reason = self.reason if self.reason in {
            "closed_grammar", "unsupported_text", "untrusted_origin",
            "intent_unavailable",
        } else "unsupported_text"
        return (f"[H36-C6B] review={safe_status}; intent={safe_intent}; "
                f"reason={safe_reason}; provenance=terminal_typed; "
                "raw_user_uploaded=false; executed=false; desktop_read=false")


def review_terminal_request(text: str, *, origin: str = "terminal_typed") -> ReviewedIntent:
    """Only exact known public task intents can enter a reviewed shadow request.

    No attempt to classify unknown personal text via Groq or Qwen.
    Local word normalization handles a few polite variants only.
    """
    if origin != "terminal_typed":
        return ReviewedIntent("rejected", reason="untrusted_origin")
    if (type(text) is not str or text != text.strip()
            or not 8 <= len(text) <= 120
            or any(ord(ch) < 32 or ord(ch) > 126 for ch in text)):
        return ReviewedIntent("rejected", reason="unsupported_text")
    candidate = text.casefold()
    # Strip exactly one terminal question/full-stop/exclamation mark.
    if candidate.endswith((".", "?", "!")):
        candidate = candidate[:-1]
    if candidate.startswith("capri, "):
        candidate = candidate[7:]
    elif candidate.startswith("capri "):
        candidate = candidate[6:]
    if candidate.startswith("tolong "):
        candidate = candidate[7:]
    elif candidate.startswith("coba "):
        candidate = candidate[5:]
    # Reject paths, email addresses, quotes, numbers, arbitrary conditions,
    # additional instructions and any other unrecognized syntax.
    if not re.fullmatch(r"[a-z]+(?: [a-z]+)*", candidate):
        return ReviewedIntent("rejected", reason="unsupported_text")
    for key, aliases in _INTENTS.items():
        if candidate in aliases:
            return ReviewedIntent(
                "ready", intent=key, reason="closed_grammar")
    return ReviewedIntent("rejected", reason="unsupported_text")


def reviewed_messages(review: ReviewedIntent) -> list[dict]:
    """Only source-owned English canonical sentences, never typed text."""
    if not isinstance(review, ReviewedIntent) or not review.accepted():
        raise PermissionError("Unreviewed user text cannot reach cloud")
    return [
        {"role": "system", "content":
         "This is privacy-preserving one-shot TOOL SUGGESTION ONLY. "
         "The user's original sentence was reviewed locally and is NOT "
         "provided. Select at most one named function from its enum. "
         "Do not execute, observe or pretend to read the computer."},
        {"role": "user", "content": _CANONICAL[review.intent]},
    ]


def reviewed_tool_schema(review: ReviewedIntent,
                         permitted: tuple[str, ...]) -> list[dict]:
    """Expose exactly the requested tool ID, not the whole desktop catalog."""
    if not isinstance(review, ReviewedIntent) or not review.accepted():
        raise PermissionError("Unreviewed text")
    if type(permitted) is not tuple:
        raise ValueError("Invalid tool permissions")
    expected = synthetic_expected(review.intent)
    if expected not in permitted or expected not in SHADOW_IDS:
        raise PermissionError("Reviewed intent not available in local catalog")
    return synthetic_tool_schema((expected,))


def validate_reviewed_proposal(review: ReviewedIntent, raw: dict,
                               permitted: tuple[str, ...]) -> tuple[str, str, str]:
    """Reduce model output to safe, intent-matching fixed enums only."""
    if not isinstance(review, ReviewedIntent) or not review.accepted():
        return "rejected", "", "untrusted_review"
    from satou.tools.capri_groq_planner_shadow_h36c6a import parse_shadow_response
    expected = synthetic_expected(review.intent)
    parsed = parse_shadow_response(
        raw, fixture=review.intent, permitted=permitted)
    if parsed.outcome == "no_proposal":
        return "no_proposal", "", "model_declined"
    if parsed.outcome != "suggested":
        return "rejected", "", "invalid_or_unauthorized"
    if parsed.tool_id != expected:
        return "rejected", "", "intent_mismatch"
    return "suggested", expected, "reviewed_shadow_only"


def safe_reviewed_report(review: ReviewedIntent, outcome: str,
                         tool_id: str, reason: str) -> str:
    """Never print user text, cloud response, secrets or private metadata."""
    if not isinstance(review, ReviewedIntent) or not review.accepted():
        return "[H36-C6B] rejected; raw_user_uploaded=false; executed=false"
    selected = tool_id if tool_id == synthetic_expected(review.intent) else ""
    code = outcome if outcome in {"suggested", "rejected", "no_proposal"} else "rejected"
    cause = reason if reason in {
        "reviewed_shadow_only", "model_declined", "intent_mismatch",
        "invalid_or_unauthorized", "untrusted_review",
    } else "invalid_or_unauthorized"
    return (f"[H36-C6B] intent={review.intent}; outcome={code}; "
            f"tool={selected or 'none'}; reason={cause}; "
            "raw_user_uploaded=false; executed=false; "
            "desktop_read=false; ui_uploaded=false")
