"""H36-C5: purely local, opt-in, two-turn Capri voice tool selection.

This is not model planning, approval, execution or a generic command parser.
An F8-confirmed, literal "Capri tool" starts a 30-second selection window.
A second F8-confirmed utterance selects one exact, allowlisted read-only
tool ID or a SETTINGS-ONLY PC Control navigation target. UI still requires
the existing independent per-action consent.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

TTL_SECONDS = 30.0
TOKEN_PATTERN = re.compile(r"^[a-f0-9]{32}$")
_TRIGGER = frozenset({"capri tool", "capri tools"})
_CANCEL = frozenset({"batal", "batalkan tool", "batal tool", "cancel tool"})
# Deliberately finite and exact: Whisper output is untrusted input.
_ALIASES = {
    "status komputer": "system_status",
    "status sistem": "system_status",
    "daftar file workspace": "workspace_files",
    "daftar berkas workspace": "workspace_files",
    "status agent desktop": "agent_desktop_status",
    "status agen desktop": "agent_desktop_status",
    "ringkasan notepad": "agent_desktop_notepad_summary",
    "jumlah elemen notepad": "agent_desktop_notepad_summary",
    "fokus notepad": "pc_control",
    "pengaturan pc": "pc_control",
}
SELECTABLE_TOOLS = frozenset(_ALIASES.values())
PC_SETTINGS_ONLY = "pc_control"


@dataclass(frozen=True)
class VoiceToolSession:
    token: str
    expires_at: float

    def active(self, *, now: float) -> bool:
        return (type(self.token) is str and TOKEN_PATTERN.fullmatch(self.token)
                is not None and type(now) is float and now < self.expires_at)


def normalize_spoken(text: str) -> str | None:
    if type(text) is not str or not 1 <= len(text) <= 120:
        return None
    if any(ord(char) < 32 for char in text):
        return None
    lowered = text.casefold().strip()
    if lowered.endswith((".", "?", "!")):
        lowered = lowered[:-1].strip()
    if not lowered or re.search(r"[^a-z0-9 -]", lowered):
        return None
    normalized = " ".join(lowered.split())
    return normalized if len(normalized) <= 80 else None


def is_trigger(text: str) -> bool:
    return normalize_spoken(text) in _TRIGGER


def classify(text: str, *, session: VoiceToolSession | None,
             now: float, allowed: frozenset[str]) -> tuple[str, str] | None:
    """Returns (start/select/cancel/expired/unknown/blocked, tool_id).

    Never constructs a shell/Agent Desktop command; no side effects.
    The caller consumes every terminal state locally, never sends it to AI.
    """
    normalized = normalize_spoken(text)
    if session is None:
        return ("start", "") if normalized in _TRIGGER else None
    if not session.active(now=now):
        return "expired", ""
    if normalized in _CANCEL:
        return "cancel", ""
    if normalized in _TRIGGER:
        return "start", ""
    tool_id = _ALIASES.get(normalized or "")
    if tool_id is None:
        return "unknown", ""
    if tool_id not in SELECTABLE_TOOLS or tool_id not in allowed:
        return "blocked", ""
    return "select", tool_id


def offered_ids(*, agent_opt_in: bool, permitted_read_tools: set[str]) -> frozenset[str]:
    """Only a local registry's existing IDs may be selected, never inferred."""
    safe = set(SELECTABLE_TOOLS - {PC_SETTINGS_ONLY})
    result = safe & set(permitted_read_tools)
    if agent_opt_in is True:
        result.add(PC_SETTINGS_ONLY)  # Settings navigation only.
    return frozenset(result)
