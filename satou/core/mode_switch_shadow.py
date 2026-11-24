"""H39-B3.15: deterministic dual-mode shadow decision prototype.

NOT an action router: it cannot change settings, load models, grant tool
permissions, execute tools, or generate transition speech.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

MODES = frozenset({"assistant", "companion"})
POLICIES = frozenset({"manual", "auto", "hybrid"})

_MODE_TO_ASSISTANT = re.compile(
    r"(?:tolong\s+|coba\s+)?(?:pindah|beralih|ganti|masuk|aktifkan)"
    r"\s+(?:ke\s+)?(?:mode\s+)?(?:assistant|asisten)(?:\s+mode)?", re.I,
)
_MODE_TO_COMPANION = re.compile(
    r"(?:tolong\s+|coba\s+)?(?:pindah|beralih|ganti|masuk|aktifkan)"
    r"\s+(?:ke\s+)?(?:mode\s+)?companion(?:\s+mode)?", re.I,
)
_CHAT_REQUEST = re.compile(
    r"(?:ayo|yuk|mau|ingin|pengen|sekarang\s+ayo)\s+"
    r"(?:ngobrol|cerita|nyantai|santai)(?:\s+(?:santai|aja|dulu|bareng|yuk))?", re.I,
)
_ACTION_REQUEST = re.compile(
    r"(?:tolong\s+|coba\s+|bisa\s+(?:tolong\s+)?|bisakah\s+)?"
    r"(?:buka|bukain|jalankan|launch)\s+"
    r"(?:vscode|vs\s*code|visual\s+studio\s+code|notepad|kalkulator|calculator)"
    r"(?:\s+(?:dong|ya|dulu|sekarang))?", re.I,
)
_SENSITIVE_REQUEST = re.compile(
    r"(?:tolong\s+|coba\s+|bisa\s+(?:tolong\s+)?)?"
    r"(?:hapus|delete|kirim|unggah|upload|format|reset|install|uninstall)"
    r"\s+.{2,140}", re.I,
)
_QUESTION_START = re.compile(
    r"(?:apakah|menurutmu|kenapa|mengapa|bagaimana|gimana|apa|"
    r"bisakah kamu jelaskan|bisa jelaskan)\b", re.I,
)
_PUNCT = re.compile(r"[\s.!？?]+$")


@dataclass(frozen=True)
class ShadowDecision:
    current_mode: str
    proposed_mode: str
    decision: str
    reason: str
    intent: str
    policy: str
    permission_granted: bool = False

    def __post_init__(self) -> None:
        if self.current_mode not in MODES or self.proposed_mode not in MODES:
            raise ValueError("invalid mode")
        if self.decision not in {"stay", "propose_switch", "confirm"}:
            raise ValueError("invalid decision")
        if self.policy not in POLICIES:
            raise ValueError("invalid policy")
        if self.permission_granted:
            raise ValueError("shadow decisions must never grant permission")


def propose_mode(
    message: str,
    *,
    current_mode: str = "companion",
    policy: str = "hybrid",
    task_active: bool = False,
) -> ShadowDecision:
    """Observe explicit intent; never apply a mode, permission, or tool action."""
    if current_mode not in MODES or policy not in POLICIES:
        raise ValueError("invalid controller settings")
    if not isinstance(task_active, bool):
        raise TypeError("task_active must be bool")

    def result(mode: str, decision: str, intent: str, reason: str) -> ShadowDecision:
        return ShadowDecision(current_mode, mode, decision, reason, intent, policy)

    if not isinstance(message, str) or not 1 <= len(message.strip()) <= 180:
        return result(current_mode, "stay", "unclassified", "invalid_or_oversized_input")
    spoken = _PUNCT.sub("", message.strip())
    # Quotes, logs, mixed commands, URLs and markup: fail closed.
    if any(char in spoken for char in "\n\r" + chr(96) + "\"'{}<>;/\\"):
        return result(current_mode, "stay", "unclassified", "complex_or_quoted_input")
    if _QUESTION_START.match(spoken):
        return result(current_mode, "stay", "discussion", "question_not_action")

    target = None
    intent = "unclassified"
    if _MODE_TO_ASSISTANT.fullmatch(spoken):
        target, intent = "assistant", "explicit_mode_command"
    elif _MODE_TO_COMPANION.fullmatch(spoken):
        target, intent = "companion", "explicit_mode_command"
    elif _CHAT_REQUEST.fullmatch(spoken):
        target, intent = "companion", "explicit_social_request"
    elif _ACTION_REQUEST.fullmatch(spoken):
        if message.rstrip().endswith(("?", "？")):
            return result(current_mode, "confirm", "ambiguous_tool_request", "question_requires_clarification")
        target, intent = "assistant", "explicit_tool_request"
    elif _SENSITIVE_REQUEST.fullmatch(spoken):
        return result(current_mode, "confirm", "sensitive_request", "permission_required")
    else:
        return result(current_mode, "stay", "unclassified", "no_explicit_mode_evidence")

    if target == current_mode:
        return result(current_mode, "stay", intent, "already_in_target_mode")
    if intent == "explicit_mode_command" and message.rstrip().endswith(("?", "？")):
        return result(current_mode, "confirm", intent, "interrogative_mode_request")
    if task_active:
        return result(current_mode, "confirm", intent, "active_task_must_not_be_interrupted")
    if policy == "manual" and intent != "explicit_mode_command":
        return result(current_mode, "stay", intent, "manual_policy")
    if intent == "explicit_tool_request":
        return result(target, "propose_switch", intent, "tool_request_no_permission")
    return result(target, "propose_switch", intent, "explicit_user_intent")
