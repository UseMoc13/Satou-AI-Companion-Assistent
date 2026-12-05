"""Local voice-side recognition for explicit Capri web-search wording.

This helper only recognizes a phrase so the voice owner can require F8
transcript review. It does not decide web policy, grant consent, or dispatch
network requests; those remain outside the voice engine.
"""
from __future__ import annotations

import re

_EXPLICIT_WEB_REQUEST = re.compile(
    r"\\b(?:cari(?:kan)?\\s+(?:di\\s+)?(?:internet|web|google)|"
    r"cek\\s+(?:di\\s+)?internet|search\\s+(?:the\\s+)?web|"
    r"coba\\s+(?:search|browsing)|browsing)\\b", re.I,
)


def is_explicit_web_request(text: str) -> bool:
    """Return whether a transcript explicitly asks for public web search."""
    return type(text) is str and bool(_EXPLICIT_WEB_REQUEST.search(text))
