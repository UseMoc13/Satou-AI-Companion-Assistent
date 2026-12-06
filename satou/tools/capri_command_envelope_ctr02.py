"""CTR-02A: side-effect-free command envelope normalization.

This module does not resolve intents, grant permissions, or execute actions.
Voice/text/dock carry explicit Capri-prefixed text. Gesture carries only a
fixed identifier and can never inject free-form command text.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
import unicodedata


_TEXT_SOURCES = frozenset({"voice", "text", "dock"})
_GESTURE_ID = re.compile(r"[a-z][a-z0-9_.-]{0,63}", re.ASCII)
_REQUEST_ID = re.compile(r"[A-Za-z0-9_-]{1,64}", re.ASCII)
_PREFIX = re.compile(r"^(?:hey )?capri(?:,| )\s*(.*?)\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class CommandEnvelope:
    """Normalized input evidence; never an execution or permission token."""

    source: str
    command_text: str | None
    gesture_id: str | None
    request_id: str | None


def _request_id(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is not str or _REQUEST_ID.fullmatch(value) is None:
        raise ValueError("invalid_request_id")
    return value


def parse_command_envelope(
    text: object,
    *,
    source: str,
    request_id: object = None,
) -> CommandEnvelope | None:
    """Parse an explicit Capri prefix from voice, text or dock input.

    None means this is not a command envelope and should remain on its
    existing non-command route. The returned body is not yet a recognized
    intent and must pass the canonical resolver and permission policy.
    """
    if type(source) is not str or source not in _TEXT_SOURCES:
        raise ValueError("unsupported_text_source")
    request = _request_id(request_id)
    if type(text) is not str:
        return None
    if not 1 <= len(text) <= 700:
        return None
    if any(unicodedata.category(ch) == "Cc" for ch in text):
        return None

    normalized = unicodedata.normalize("NFC", text).strip()
    if not normalized:
        return None
    match = _PREFIX.fullmatch(normalized)
    if match is None:
        return None
    body = " ".join(match.group(1).split())
    if not body or len(body) > 640:
        return None
    return CommandEnvelope(
        source=source,
        command_text=body,
        gesture_id=None,
        request_id=request,
    )


def gesture_command_envelope(
    gesture_id: object,
    *,
    request_id: object = None,
) -> CommandEnvelope | None:
    """Create a gesture envelope from a fixed identifier only.

    The identifier is a candidate event label, not an authorization token.
    It must still resolve through the registered gesture map and permission
    policy before any action can run.
    """
    request = _request_id(request_id)
    if type(gesture_id) is not str or _GESTURE_ID.fullmatch(gesture_id) is None:
        return None
    return CommandEnvelope(
        source="gesture",
        command_text=None,
        gesture_id=gesture_id,
        request_id=request,
    )
