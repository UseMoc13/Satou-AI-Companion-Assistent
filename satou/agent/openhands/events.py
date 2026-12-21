"""Translate OpenHands SDK events into bounded companion-facing updates.

The adapter intentionally extracts only a small set of display fields. Raw event
payloads, tool arguments, credentials, and workspace contents are never forwarded.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class AgentUpdate:
    kind: str
    message: str
    terminal: bool = False


def normalize_event(event: Any) -> AgentUpdate | None:
    """Convert a known SDK event shape into a safe UI update.

    Uses class names and a narrow set of public attributes to remain tolerant of
    SDK event additions. Unknown events are ignored rather than stringified.
    """
    name = type(event).__name__
    if name in {"ActionEvent", "ObservationEvent", "ACPToolCallEvent"}:
        action = getattr(event, "action", None)
        observation = getattr(event, "observation", None)
        candidate = action if action is not None else observation
        tool_name = getattr(candidate, "tool_name", None) or getattr(candidate, "name", None)
        if isinstance(tool_name, str) and tool_name:
            return AgentUpdate("tool_activity", f"OpenHands sedang menggunakan {tool_name}.")
        return AgentUpdate("tool_activity", "OpenHands sedang menjalankan langkah tugas.")
    if name in {"MessageEvent", "StreamingDeltaEvent"}:
        text = _safe_text(event)
        if text:
            return AgentUpdate("message", text[:2000])
    if name in {"AgentErrorEvent", "ConversationErrorEvent"}:
        return AgentUpdate("error", "OpenHands mengalami kendala saat menjalankan tugas.", True)
    if name in {"FinishAction", "FinishObservation"}:
        return AgentUpdate("completed", "OpenHands menyelesaikan giliran tugas.", True)
    if name in {"PauseEvent", "InterruptEvent"}:
        return AgentUpdate("paused", "Tugas OpenHands dijeda.", True)
    return None


def _safe_text(event: Any) -> str:
    """Extract plain text only; never fall back to repr(event)."""
    message = getattr(event, "llm_message", None)
    content = getattr(message, "content", None)
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for item in content:
            value = getattr(item, "text", None)
            if isinstance(value, str):
                parts.append(value)
        return "\n".join(parts).strip()
    value = getattr(event, "text", None)
    return value.strip() if isinstance(value, str) else ""
