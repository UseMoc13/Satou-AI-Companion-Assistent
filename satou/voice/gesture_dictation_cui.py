"""CUI: owner-loop universal dictation transaction, not a live gesture route.

No recorder, OS input, model, network, clipboard or persistence here.
Trusted native adapters supply focus snapshots; camera/model packets cannot
grant a session or supply a target. All methods run on the owner loop.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import re
import secrets
import unicodedata

MAX_UTF16_UNITS = 500
MIN_CAPTURE_MS = 500
MAX_CAPTURE_MS = 20000
MAX_TRANSCRIBE_MS = 60000
MAX_REVIEW_MS = 30000
_SESSION = re.compile(r"[a-f0-9]{32}")


@dataclass(frozen=True, repr=False)
class FocusTarget:
    hwnd: int
    pid: int
    runtime_id: tuple[int, ...]
    editable: bool
    password: bool
    elevated: bool
    desktop_safe: bool

    def valid(self) -> bool:
        return (type(self.hwnd) is int and self.hwnd > 0
                and type(self.pid) is int and self.pid > 0
                and type(self.runtime_id) is tuple
                and 1 <= len(self.runtime_id) <= 64
                and all(type(i) is int for i in self.runtime_id)
                and self.editable is True and self.password is False
                and self.elevated is False and self.desktop_safe is True)


def literal_units(text: str) -> tuple[int, ...] | None:
    """No Enter, tabs, control codes or interpreted keyboard shortcuts."""
    if type(text) is not str or not text.strip() or len(text) > MAX_UTF16_UNITS:
        return None
    if any(unicodedata.category(c)[0] == "C" or
           unicodedata.category(c) in ("Zl", "Zp") for c in text):
        return None
    data = text.encode("utf-16-le")
    if len(data) > MAX_UTF16_UNITS * 2:
        return None
    return tuple(int.from_bytes(data[i:i+2], "little")
                 for i in range(0, len(data), 2))


@dataclass(repr=False)
class _Turn:
    token: str
    target: FocusTarget
    started: int
    deadline: int
    phase: str = "recording"
    text: str = field(default="", repr=False)


class DictationTransaction:
    """One transient turn; a failed/uncertain insertion is never retried.

    begin/release authorize only recorder/STT intentions. The same owner
    must independently enforce existing G23 lease and actual mic state.
    observe() is called continuously by the owner; losing focus invalidates
    the turn, including if the user subsequently returns to the old field.
    """
    def __init__(self, probe, insert):
        self._probe = probe
        self._insert = insert
        self._session = None
        self._review = False
        self._turn = None

    @property
    def phase(self):
        return self._turn.phase if self._turn is not None else "idle"

    def enable(self, session, *, consent, review=False):
        if (self._session is not None or type(session) is not str
                or _SESSION.fullmatch(session) is None or consent is not True
                or type(review) is not bool):
            return False
        self._session = session
        self._review = review
        return True

    def revoke(self, session):
        if self._session is None or session != self._session:
            return False
        self._session = None
        self._turn = None
        return True

    def cancel(self):
        self._turn = None

    def _focus(self):
        try:
            target = self._probe()
            return target if type(target) is FocusTarget and target.valid() else None
        except Exception:
            return None

    def begin(self, session, now, *, recorder_idle, input_idle):
        if (self._session is None or session != self._session
                or self._turn is not None or type(now) is not int or now < 0
                or recorder_idle is not True or input_idle is not True):
            return None
        target = self._focus()
        if target is None:
            return None
        token = secrets.token_hex(16)
        self._turn = _Turn(token, target, now, now + MAX_CAPTURE_MS)
        return token

    def observe(self, now):
        turn = self._turn
        if turn is None:
            return False
        if (type(now) is not int or not turn.started <= now < turn.deadline
                or self._focus() != turn.target):
            self.cancel()
            return False
        return True

    def _matches(self, token, phase, now):
        turn = self._turn
        return (turn is not None and type(token) is str
                and token == turn.token and turn.phase == phase
                and self.observe(now))

    def release(self, token, now):
        if not self._matches(token, "recording", now):
            return False
        turn = self._turn
        if now - turn.started < MIN_CAPTURE_MS:
            self.cancel()
            return False
        turn.phase = "transcribing"
        turn.deadline = now + MAX_TRANSCRIBE_MS
        return True

    def complete(self, token, text, now):
        if not self._matches(token, "transcribing", now):
            return "cancelled"
        if literal_units(text) is None:
            self.cancel()
            return "invalid_text"
        turn = self._turn
        if self._review:
            turn.text = text
            turn.phase = "review"
            turn.deadline = now + MAX_REVIEW_MS
            return "review"
        return self._commit(turn, text)

    def review_text(self, token, now):
        if self._matches(token, "review", now):
            return self._turn.text
        return None

    def confirm(self, token, now, *, approved):
        if not self._matches(token, "review", now):
            return "cancelled"
        if approved is not True:
            self.cancel()
            return "cancelled"
        turn = self._turn
        return self._commit(turn, turn.text)

    def _commit(self, turn, text):
        # Consume before side effect. No retry on exception/partial input.
        self._turn = None
        if self._session is None or self._focus() != turn.target:
            return "cancelled"
        try:
            result = self._insert(turn.target, text)
        except Exception:
            return "unverified"
        # SendInput counts submitted events, not verified app receipt.
        return result if result in ("submitted", "blocked", "unverified") else "unverified"
