"""CTR-02C3 UI bridge wire contract.

The managed WinForms child can only answer a short-lived prompt created by the
Python owner. The per-launch nonce is delivered through the private child
environment; neither prompt text nor a model response can mint approval.
This module validates transport only. The owner loop must still match the
decision against its exact pending request before calling issue_approval().
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re

MAX_WIRE_BYTES = 2048
MAX_TTL_SECONDS = 120
_MIN_TTL_SECONDS = 1

_NONCE = re.compile(r"[a-f0-9]{64}\Z")
_APPROVAL_ID = re.compile(r"capproval-[a-f0-9]{32}\Z")
_TOKEN = re.compile(r"[a-f0-9]{32}\Z")
_REQUEST_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}\Z")
_TOOL_ID = re.compile(r"[a-z][a-z0-9_]{1,79}\Z")
_SCOPE_KIND = re.compile(r"[a-z][a-z0-9_]{0,47}\Z")
_SCOPE_KEY = re.compile(r"[a-z0-9][a-z0-9:._/-]{0,159}\Z")
_MODES = frozenset({"one_shot", "plan", "fresh"})


@dataclass(frozen=True)
class ApprovalPrompt:
    approval_id: str
    token: str
    request_id: str
    tool_id: str
    scope_kind: str
    scope_key: str
    approval_mode: str
    expires_in: int


@dataclass(frozen=True)
class ApprovalDecision:
    approval_id: str
    token: str
    accepted: bool


def build_prompt_packet(prompt: ApprovalPrompt) -> str | None:
    """Serialize a bounded owner-created prompt for the trusted desktop child."""
    if type(prompt) is not ApprovalPrompt:
        return None
    if (any(type(value) is not str for value in (
                prompt.approval_id, prompt.token, prompt.request_id, prompt.tool_id,
                prompt.scope_kind, prompt.scope_key))
            or _APPROVAL_ID.fullmatch(prompt.approval_id) is None
            or _TOKEN.fullmatch(prompt.token) is None
            or _REQUEST_ID.fullmatch(prompt.request_id) is None
            or _TOOL_ID.fullmatch(prompt.tool_id) is None
            or _SCOPE_KIND.fullmatch(prompt.scope_kind) is None
            or _SCOPE_KEY.fullmatch(prompt.scope_key) is None
            or ".." in prompt.scope_key or "//" in prompt.scope_key
            or type(prompt.approval_mode) is not str
            or prompt.approval_mode not in _MODES
            or type(prompt.expires_in) is not int
            or not _MIN_TTL_SECONDS <= prompt.expires_in <= MAX_TTL_SECONDS):
        return None
    packet = {
        "version": 1,
        "type": "capri.command.approval.prompt",
        "request_id": prompt.approval_id,
        "payload": {
            "token": prompt.token,
            "command_request_id": prompt.request_id,
            "tool_id": prompt.tool_id,
            "scope_kind": prompt.scope_kind,
            "scope_key": prompt.scope_key,
            "approval_mode": prompt.approval_mode,
            "expires_in": prompt.expires_in,
            "character": "capri",
        },
    }
    encoded = json.dumps(packet, ensure_ascii=False, separators=(",", ":"))
    return encoded if len(encoded.encode("utf-8")) <= MAX_WIRE_BYTES else None


def validate_decision_packet(line: str, *, expected_nonce: str | None) -> ApprovalDecision | None:
    """Accept only a bounded decision from the nonce-authenticated child pipe."""
    if (type(expected_nonce) is not str
            or _NONCE.fullmatch(expected_nonce) is None
            or type(line) is not str
            or len(line.encode("utf-8")) > MAX_WIRE_BYTES):
        return None
    try:
        body = json.loads(line)
    except (ValueError, TypeError):
        return None
    if (type(body) is not dict
            or set(body) != {"version", "type", "request_id", "payload"}
            or type(body["version"]) is not int or body["version"] != 1
            or body["type"] != "capri.command.approval.decision"
            or type(body["request_id"]) is not str
            or _APPROVAL_ID.fullmatch(body["request_id"]) is None
            or type(body["payload"]) is not dict
            or set(body["payload"]) != {"nonce", "token", "accepted", "character"}):
        return None
    payload = body["payload"]
    if (payload["nonce"] != expected_nonce
            or type(payload["nonce"]) is not str
            or type(payload["token"]) is not str
            or _TOKEN.fullmatch(payload["token"]) is None
            or type(payload["accepted"]) is not bool
            or payload["character"] != "capri"):
        return None
    return ApprovalDecision(body["request_id"], payload["token"], payload["accepted"])


def validate_prompt_fields(*, approval_id: object, command_request_id: object,
                           tool_id: object, scope_kind: object, scope_key: object,
                           approval_mode: object, expires_in: object) -> bool:
    """Shared semantic guard for prompt publishers and tests."""
    return (
        type(approval_id) is str and _APPROVAL_ID.fullmatch(approval_id) is not None
        and type(command_request_id) is str and _REQUEST_ID.fullmatch(command_request_id) is not None
        and type(tool_id) is str and _TOOL_ID.fullmatch(tool_id) is not None
        and type(scope_kind) is str and _SCOPE_KIND.fullmatch(scope_kind) is not None
        and type(scope_key) is str and _SCOPE_KEY.fullmatch(scope_key) is not None
        and ".." not in scope_key and "//" not in scope_key
        and type(approval_mode) is str and approval_mode in _MODES
        and type(expires_in) is int and _MIN_TTL_SECONDS <= expires_in <= MAX_TTL_SECONDS
    )
