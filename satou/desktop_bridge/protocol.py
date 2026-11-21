"""S10.6: strict, tool-free JSON Lines contract for a future Windows avatar.

The bridge admits only a ping, a visual preview update, and shutdown.
Any other message—including chat/tool/file/screen commands—is rejected.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re

PROTOCOL_VERSION = 1
MAX_MESSAGE_BYTES = 4096
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
_ALLOWED_REQUESTS = frozenset({"bridge.ping", "avatar.preview", "bridge.shutdown"})


class ProtocolError(ValueError):
    """Malformed or unauthorized bridge message; never echo source content."""


@dataclass(frozen=True)
class AvatarSettings:
    """Visual-only preview settings. Height is *display* height, not image size."""

    mode: str = "chibi"
    height_px: int = 200
    anchor: str = "right"

    @classmethod
    def from_payload(cls, payload: object) -> "AvatarSettings":
        if not isinstance(payload, dict) or set(payload) != {
            "mode", "height_px", "anchor"
        }:
            raise ProtocolError("invalid_avatar_settings")
        mode = payload["mode"]
        height = payload["height_px"]
        anchor = payload["anchor"]
        if type(mode) is not str or mode not in {"chibi", "full"}:
            raise ProtocolError("invalid_avatar_mode")
        if type(height) is not int:
            raise ProtocolError("invalid_avatar_height")
        low, high = (80, 600) if mode == "chibi" else (300, 900)
        if height < low or height > high:
            raise ProtocolError("invalid_avatar_height")
        if type(anchor) is not str or anchor not in {"left", "right"}:
            raise ProtocolError("invalid_avatar_anchor")
        return cls(mode, height, anchor)

    def as_payload(self) -> dict[str, object]:
        return {"mode": self.mode, "height_px": self.height_px,
                "anchor": self.anchor}


@dataclass(frozen=True)
class DesktopRequest:
    type: str
    request_id: str
    avatar: AvatarSettings | None = None


def parse_request(line: str) -> DesktopRequest:
    if type(line) is not str:
        raise ProtocolError("invalid_message")
    try:
        encoded = line.encode("utf-8", "strict")
    except UnicodeError as exc:
        raise ProtocolError("invalid_encoding") from exc
    if len(encoded) > MAX_MESSAGE_BYTES or not line.strip():
        raise ProtocolError("invalid_size")
    try:
        body = json.loads(line)
    except (ValueError, TypeError) as exc:
        raise ProtocolError("invalid_json") from exc
    if not isinstance(body, dict) or set(body) != {
        "version", "type", "request_id", "payload"
    }:
        raise ProtocolError("invalid_envelope")
    if type(body["version"]) is not int or body["version"] != PROTOCOL_VERSION:
        raise ProtocolError("invalid_version")
    kind = body["type"]
    request_id = body["request_id"]
    if type(kind) is not str or kind not in _ALLOWED_REQUESTS:
        raise ProtocolError("unsupported_request")
    if type(request_id) is not str or not _ID.fullmatch(request_id):
        raise ProtocolError("invalid_request_id")
    payload = body["payload"]
    if kind == "avatar.preview":
        avatar = AvatarSettings.from_payload(payload)
    else:
        if payload != {}:
            raise ProtocolError("unexpected_payload")
        avatar = None
    return DesktopRequest(kind, request_id, avatar)


def event(kind: str, request_id: str, payload: dict[str, object]) -> str:
    """Produce one bounded JSON message; never include private conversation text."""
    if type(kind) is not str or kind not in {
        "bridge.ready", "bridge.pong", "avatar.snapshot",
        "bridge.stopped", "bridge.error"
    }:
        raise ProtocolError("unsupported_event")
    if type(request_id) is not str or not _ID.fullmatch(request_id):
        raise ProtocolError("invalid_request_id")
    body = {"version": PROTOCOL_VERSION, "type": kind,
            "request_id": request_id, "payload": payload}
    line = json.dumps(body, ensure_ascii=False, separators=(",", ":"))
    if len(line.encode("utf-8")) > MAX_MESSAGE_BYTES:
        raise ProtocolError("event_too_large")
    return line
