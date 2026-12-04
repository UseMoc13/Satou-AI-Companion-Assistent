"""H39-B3.28c: explicit CLI-origin context for one typed terminal turn.

The real CLI alone enters this scoped context. In particular, voice,
model-generated text, legacy tools and other process_typed_turn callers are
NOT implicitly granted flexible conceptual routing. No data is stored.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar

_TERMINAL_TURN: ContextVar[bool] = ContextVar(
    "satou_groq_trusted_terminal_turn", default=False,
)


@contextmanager
def trusted_groq_terminal_turn():
    token = _TERMINAL_TURN.set(True)
    try:
        yield
    finally:
        _TERMINAL_TURN.reset(token)


def in_trusted_groq_terminal_turn() -> bool:
    return _TERMINAL_TURN.get() is True
