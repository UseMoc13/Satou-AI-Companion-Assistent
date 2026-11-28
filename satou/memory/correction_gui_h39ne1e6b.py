"""H39-NE1E.6B - bounded local desktop correction workflow.

This API MUST only be called by the trusted GUI feed handler in VoiceEngine.
A typed challenge is a human review UX guard, NOT cryptographic identity
attestation: direct Python API access does not establish authorization.

No prompt changes, cloud calls, original memory writes or tool grants.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
from math import isfinite
from pathlib import Path
import re
import secrets
import sqlite3
from time import monotonic

from satou.memory.trusted_correction_h39ne1e6a import LocalCorrectionLedger

REQUEST_ID = re.compile(r"^correction-[0-9a-f]{32}$")
_TOKEN = re.compile(r"^[0-9a-f]{32}$")
_RECEIPT = re.compile(r"^[0-9a-f]{32}$")
_CHARACTERS = frozenset(("satou", "capri"))
_MAX_WIRE = 4096
_TTL_SECONDS = 60
_ALLOWED = {
    "list": frozenset(("character", "action")),
    "history": frozenset(("character", "action")),
    "prepare": frozenset(("character", "action", "old_id", "new_id", "subject")),
    "approve": frozenset(("character", "action", "token", "typed")),
    "revoke_prepare": frozenset(("character", "action", "receipt")),
    "revoke": frozenset(("character", "action", "token", "typed")),
    "cancel": frozenset(("character", "action")),
}


def validate_correction_request(line: str):
    """Strictly type/size checked envelope, not permission by itself."""
    if type(line) is not str or len(line.encode("utf-8")) > _MAX_WIRE:
        return None
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON field")
            result[key] = value
        return result

    try:
        body = json.loads(line, object_pairs_hook=unique)
        if (type(body) is not dict or set(body) !=
                {"version", "type", "request_id", "payload"}
                or type(body["version"]) is not int or body["version"] != 1
                or body["type"] != "correction.request"
                or type(body["request_id"]) is not str
                or REQUEST_ID.fullmatch(body["request_id"]) is None):
            return None
        data = body["payload"]
        if type(data) is not dict:
            return None
        action, character = data.get("action"), data.get("character")
        if (type(action) is not str or action not in _ALLOWED
                or type(character) is not str or character not in _CHARACTERS
                or set(data) != _ALLOWED[action]):
            return None
        if action == "prepare":
            if (type(data["old_id"]) is not int or not 1 <= data["old_id"] <= 2147483647
                    or type(data["new_id"]) is not int
                    or not 1 <= data["new_id"] <= 2147483647
                    or type(data["subject"]) is not str
                    or not 4 <= len(data["subject"]) <= 60):
                return None
        if action in {"approve", "revoke"}:
            if (type(data["token"]) is not str
                    or _TOKEN.fullmatch(data["token"]) is None
                    or type(data["typed"]) is not str
                    or not 1 <= len(data["typed"]) <= 80):
                return None
        if action == "revoke_prepare" and (type(data["receipt"]) is not str
                or _RECEIPT.fullmatch(data["receipt"]) is None):
            return None
        return body["request_id"], data
    except (ValueError, TypeError, OverflowError, UnicodeError, RecursionError,
            KeyError):
        return None


@dataclass(frozen=True)
class _Pending:
    mode: str
    token: str = field(repr=False)
    challenge: str = field(repr=False)
    character: str
    created: float
    preview: object = field(repr=False, default=None)
    receipt: str = field(repr=False, default="")


class DesktopCorrectionController:
    """State belongs to a single managed VoiceEngine/GUI feed session."""

    def __init__(self, db_path: Path | str):
        self._ledger = LocalCorrectionLedger(db_path)
        self._pending: _Pending | None = None

    def clear(self) -> None:
        self._pending = None

    def _inventory(self):
        # Both sources are USER-owned shared records. Character notes, freeform
        # memories and model-generated records are excluded by SQL scope.
        with self._ledger._db() as db:
            legacy = db.execute(
                "SELECT id,key,value FROM companion_facts "
                "WHERE owner='user' AND key IN ('project','likes') "
                "ORDER BY id DESC LIMIT 61"
            ).fetchall()
            curated = db.execute(
                "SELECT id,category,title,content FROM managed_memory "
                "WHERE scope='shared' AND character='' "
                "AND category IN ('project','preference') "
                "ORDER BY id DESC LIMIT 24"
            ).fetchall()
        return {
            "legacy": [
                {"id": row[0], "category": "project" if row[1] == "project" else "preference",
                 "content": row[2]} for row in legacy[:60]
            ],
            "curated": [
                {"id": row[0], "category": row[1], "title": row[2], "content": row[3]}
                for row in curated
            ],
            "legacy_truncated": len(legacy) > 60,
        }

    def handle(self, data: dict, *, current_character: str, now: float | None = None):
        """Return (ok, safe_message, action, profile).

        The caller must validate the typed packet AND ensure the originating
        feed is the current managed GUI, owner idle, and not an LLM/voice turn.
        """
        if (type(data) is not dict or type(current_character) is not str
                or current_character not in _CHARACTERS):
            self.clear()
            raise ValueError("Invalid correction request")
        action = data.get("action")
        if (type(action) is not str or action not in _ALLOWED
                or set(data) != _ALLOWED[action]
                or data.get("character") != current_character):
            self.clear()
            raise ValueError("Character/session mismatch")
        tick = monotonic() if now is None else now
        if type(tick) not in (float, int) or not isfinite(tick):
            self.clear()
            raise ValueError("Invalid session clock")
        if action not in {"approve", "revoke"}:
            self.clear()

        if action == "cancel":
            return True, "Review dibatalkan; tidak ada keputusan baru.", action, {}
        if action == "list":
            return True, "Sumber lokal siap ditinjau.", action, self._inventory()
        if action == "history":
            return True, "Riwayat keputusan lokal, bukan perubahan jawaban.", action, {
                "events": self._ledger.history(20)
            }
        if action == "prepare":
            preview = self._ledger.preview(
                data["old_id"], data["new_id"], data["subject"])
            token = secrets.token_hex(16)
            challenge = "CONFIRM " + secrets.token_hex(6).upper()
            self._pending = _Pending(
                "approve", token, challenge, current_character, tick, preview=preview)
            return True, "Tinjau kedua sumber lalu ketik konfirmasi persis.", action, {
                "token": token, "challenge": challenge,
                "old_id": preview.legacy_id, "new_id": preview.curated_id,
                "category": preview.category, "legacy_value": preview.legacy_value,
                "curated_title": preview.curated_title,
                "curated_content": preview.curated_content,
            }
        if action == "revoke_prepare":
            receipt = data["receipt"]
            if self._ledger.status(receipt) != "active_preview_only":
                raise ValueError("Decision not active")
            token = secrets.token_hex(16)
            challenge = "REVOKE " + secrets.token_hex(6).upper()
            self._pending = _Pending(
                "revoke", token, challenge, current_character, tick, receipt=receipt)
            return True, "Tinjau pencabutan lalu ketik konfirmasi persis.", action, {
                "token": token, "challenge": challenge, "receipt": receipt,
            }

        pending = self._pending
        self.clear()  # single-use even on an invalid challenge
        if (pending is None or pending.mode != action
                or pending.character != current_character
                or tick < pending.created or tick - pending.created > _TTL_SECONDS
                or not secrets.compare_digest(data["token"], pending.token)
                or not secrets.compare_digest(data["typed"], pending.challenge)):
            raise ValueError("Invalid or expired confirmation")
        if action == "approve":
            receipt = self._ledger._confirm_after_terminal_review(pending.preview)
            return True, "Keputusan dicatat, jawaban AI belum diubah.", action, {
                "receipt": receipt
            }
        receipt = self._ledger._revoke_after_terminal_review(pending.receipt)
        return True, "Pencabutan dicatat, riwayat lama tetap ada.", action, {
            "receipt": receipt
        }
