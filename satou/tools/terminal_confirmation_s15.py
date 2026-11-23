"""S13-D2D3H15: minimal fail-closed CLI confirmation input boundary.

Read one direct terminal response, requiring the exact displayed token.
Do not normalize, accept F8/voice/LLM claims, retry silently, or treat
this function as session-bound authorization. Only the caller's
validated tool scope and independent registry validation can decide
what is eligible to run. This is not cryptographic UI authentication.
"""
from __future__ import annotations


def require_exact_terminal_token(prompt: str, *, expected: str = "YA") -> bool:
    """False on terminal loss/interruption or anything but an exact token.

    The direct builtin input() is intentionally not injectable via arguments;
    tests patch it. This protects against missing-terminal exceptions, not
    against a compromised interpreter or a forged input function.
    """
    if (type(prompt) is not str or not prompt
            or expected not in ("YA", "TARGET")):
        raise ValueError("Invalid terminal confirmation configuration")
    try:
        value = input(prompt)
    except (EOFError, OSError, KeyboardInterrupt):
        return False
    return type(value) is str and value == expected
