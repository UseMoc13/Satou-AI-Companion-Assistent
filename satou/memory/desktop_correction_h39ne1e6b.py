"""H39-NE1E.6B — local-only, one-shot desktop correction review protocol.

Only the managed VoiceEngine owner may instantiate this controller.  The child
WinForms Settings UI is a *requester*, not an independent memory authority:
no chat output, tools, voice transcript, Groq message or model prompt is ever
accepted as a correction confirmation.  A typed nonce is useful interaction
proof but is not cryptographic OS identity attestation.

This stores a user's decision in the NE1E.6A append-only ledger.  It never
rewrites/hides/deletes source facts and never changes normal memory retrieval.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re
import secrets
import sqlite3
import time
from typing import Callable

from satou.memory.trusted_correction_h39ne1e6a import (
    CorrectionPreview, LocalCorrectionLedger,
)

_REQUEST = re.compile(r"^correction-[A-Za-z0-9_-]{1,40}$")
_RECEIPT = re.compile(r"^[0-9a-f]{32}$")
_TOKEN = re.compile(r"^[0-9a-f]{32}$")
_ACTIONS = frozenset(("list", "history", "preview", "confirm", "prepare_revoke", "revoke", "cancel"))
_CHARACTERS = frozenset(("satou", "capri"))
_TTL_SECONDS = 120.0


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    """Reject duplicate JSON fields (including nested payload keys)."""
    data: dict = {}
    for key, value in pairs:
        if key in data:
            raise ValueError("Duplicate correction packet field")
        data[key] = value
    return data


def validate_correction_request(line: str) -> tuple[str, dict] | None:
    """Closed-schema inbound GUI IPC. Unknown fields fail closed."""
    try:
        if type(line) is not str or len(line.encode("utf-8")) > 4096:
            return None
        packet = json.loads(line, object_pairs_hook=_unique_object)
        if (type(packet) is not dict or set(packet) != {"version", "type", "request_id", "payload"}
                or type(packet["version"]) is not int or packet["version"] != 1
                or packet["type"] != "correction.request"
                or type(packet["request_id"]) is not str
                or not _REQUEST.fullmatch(packet["request_id"])
                or type(packet["payload"]) is not dict):
            return None
        data = packet["payload"]
        if (type(data.get("character")) is not str
                or data["character"] not in _CHARACTERS
                or type(data.get("action")) is not str
                or data["action"] not in _ACTIONS):
            return None
        required = {"character", "action"}
        action = data["action"]
        if action == "preview":
            required.update(("legacy_id", "curated_id", "subject"))
            if (type(data.get("legacy_id")) is not int
                    or not 1 <= data["legacy_id"] <= 2_147_483_647
                    or type(data.get("curated_id")) is not int
                    or not 1 <= data["curated_id"] <= 2_147_483_647
                    or type(data.get("subject")) is not str
                    or not 4 <= len(data["subject"]) <= 60):
                return None
        elif action in ("confirm", "revoke"):
            required.update(("token", "challenge"))
            if (type(data.get("token")) is not str or not _TOKEN.fullmatch(data["token"])
                    or type(data.get("challenge")) is not str
                    or not 1 <= len(data["challenge"]) <= 60):
                return None
        elif action == "prepare_revoke":
            required.add("receipt")
            if type(data.get("receipt")) is not str or not _RECEIPT.fullmatch(data["receipt"]):
                return None
        elif action == "cancel":
            required.add("token")
            if type(data.get("token")) is not str or not _TOKEN.fullmatch(data["token"]):
                return None
        if set(data) != required:
            return None
        return packet["request_id"], data
    except (ValueError, TypeError, OverflowError, RecursionError, UnicodeError):
        return None


@dataclass(frozen=True)
class _Pending:
    action: str
    token: str
    challenge: str
    character: str
    expires: float
    preview: CorrectionPreview | None = None
    receipt: str = ""


class DesktopCorrectionController:
    """In-memory one-shot UI review tied to a single owner VoiceEngine.

    This class is not a standalone authorization service. VoiceEngine MUST
    enforce: exact managed feed, idle state, active character, request parser,
    no worker, no model-dispatched path; cancel on character switch/close.
    """

    def __init__(self, ledger: LocalCorrectionLedger,
                 *, clock: Callable[[], float] = time.monotonic):
        if type(ledger) is not LocalCorrectionLedger:
            raise ValueError("Invalid local-only correction ledger")
        self._ledger = ledger
        self._clock = clock
        self._pending: _Pending | None = None

    def clear(self) -> None:
        self._pending = None

    def _challenge(self, action: str, character: str, *,
                   preview: CorrectionPreview | None = None,
                   receipt: str = "") -> dict:
        self.clear()
        token = secrets.token_hex(16)
        challenge = ("CONFIRM " if action == "confirm" else "REVOKE ") + secrets.token_hex(8)
        self._pending = _Pending(action, token, challenge, character,
                                 self._clock() + _TTL_SECONDS, preview, receipt)
        return {"stage": "review", "operation": action,
                "token": token, "challenge": challenge}

    def _list(self) -> dict:
        # Keep user-authored text only in the *local UI response*, never logs.
        with self._ledger._db() as db:
            left = db.execute(
                "SELECT id,key,value FROM companion_facts WHERE owner='user' "
                "AND key IN ('project','likes') ORDER BY id DESC LIMIT 20"
            ).fetchall()
            right = db.execute(
                "SELECT id,category,title,content FROM managed_memory "
                "WHERE scope='shared' AND character='' "
                "AND category IN ('project','preference') ORDER BY id DESC LIMIT 24"
            ).fetchall()
        return {"stage": "list",
                "legacy": [{"id": ident, "category": "project" if key == "project" else "preference",
                            "value": value}
                           for ident, key, value in left if type(value) is str and len(value) <= 150],
                "curated": [{"id": ident, "category": category,
                             "title": title, "content": content}
                            for ident, category, title, content in right
                            if type(title) is str and type(content) is str
                            and len(title) <= 60 and len(content) <= 280]}

    def _history(self) -> dict:
        rows = self._ledger.history(20)
        return {"stage": "history", "items": [
            {"receipt": entry["receipt"], "kind": entry["kind"],
             "legacy_id": entry["legacy_id"], "curated_id": entry["curated_id"],
             "category": entry["category"], "created_at": entry["created_at"],
             "state": self._ledger.status(entry["receipt"]) if entry["kind"] == "confirm" else "revocation"}
            for entry in rows
        ]}

    def handle(self, data: dict, *, character: str) -> dict:
        """Called ONLY by the managed owner's checked, idle GUI event.

        Returns bounded UI data to the managed desktop child. The controller
        is intentionally unable to authorize chat, memory retrieval, tools,
        cloud, or cross-character experience memory.
        """
        if (type(data) is not dict or type(character) is not str
                or character not in _CHARACTERS
                or data.get("character") != character
                or type(data.get("action")) is not str
                or data["action"] not in _ACTIONS):
            self.clear()
            raise ValueError("Invalid correction owner or action")
        action = data["action"]
        if action == "cancel":
            if self._pending and secrets.compare_digest(data["token"], self._pending.token):
                self.clear()
            return {"stage": "cancelled"}
        if action in ("list", "history", "preview", "prepare_revoke"):
            # A different selection supersedes any outstanding authorization.
            self.clear()
        if action == "list":
            return self._list()
        if action == "history":
            return self._history()
        if action == "preview":
            preview = self._ledger.preview(data["legacy_id"], data["curated_id"], data["subject"])
            result = self._challenge("confirm", character, preview=preview)
            result.update({"category": preview.category,
                           "legacy_id": preview.legacy_id, "curated_id": preview.curated_id,
                           "legacy_value": preview.legacy_value,
                           "curated_title": preview.curated_title,
                           "curated_content": preview.curated_content})
            return result
        if action == "prepare_revoke":
            if self._ledger.status(data["receipt"]) != "active_preview_only":
                raise ValueError("No active correction decision to revoke")
            result = self._challenge("revoke", character, receipt=data["receipt"])
            result["receipt"] = data["receipt"]
            return result
        # Confirmations are valid for ONE bounded in-memory UI preview.
        pending = self._pending
        self.clear()  # consume even on wrong challenge / expired token
        if (pending is None or pending.action != action or pending.character != character
                or self._clock() > pending.expires
                or not secrets.compare_digest(data["token"], pending.token)
                or not secrets.compare_digest(data["challenge"], pending.challenge)):
            raise ValueError("Correction approval expired or invalid; reopen review")
        if action == "confirm":
            if pending.preview is None:
                raise ValueError("Missing previous record snapshot")
            receipt = self._ledger._confirm_after_terminal_review(pending.preview)
            return {"stage": "recorded", "kind": "confirm", "receipt": receipt}
        if action == "revoke":
            receipt = self._ledger._revoke_after_terminal_review(pending.receipt)
            return {"stage": "recorded", "kind": "revoke", "receipt": receipt}
        raise ValueError("Unsupported correction operation")