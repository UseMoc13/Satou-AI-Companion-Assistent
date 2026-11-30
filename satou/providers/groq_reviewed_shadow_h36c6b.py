"""H36-C6B one-shot *reviewed user intent* Groq Function Calling transport.

The ONLY user payload is a fixed source-owned English canonical sentence
derived by an independently gated local exact-grammar reviewer.
Never transmit the original typed text, UIA data, files, memory or results.
No tool runner, Agent Desktop gateway or GUI integration.
"""
from __future__ import annotations

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from satou.providers.groq_preview_h39 import (
    ENDPOINT, MODEL, GroqPreviewError, classify_http_error,
)
from satou.tools.capri_reviewed_intent_h36c6b import (
    ReviewedIntent, reviewed_messages, reviewed_tool_schema,
)

USER_AGENT = "SatouAI-Companion/0.2 (H36-C6B-Reviewed-Shadow)"


def request_reviewed_shadow(review: ReviewedIntent,
                            permitted: tuple[str, ...], *,
                            feature_opt_in: bool = False,
                            per_request_consent: bool = False,
                            key: str | None = None,
                            transport=None, timeout: int = 15) -> dict:
    """Return untrusted provider response to a parser, NEVER a tool executor."""
    if feature_opt_in is not True or per_request_consent is not True:
        raise PermissionError("Independent feature and per-request consent needed")
    # This rechecks the already reviewed intent/permission before key
    # access, transport, or any opportunity to upload arbitrary content.
    messages = reviewed_messages(review)
    definitions = reviewed_tool_schema(review, permitted)
    if type(timeout) is not int or not 2 <= timeout <= 30:
        raise ValueError("Invalid timeout")
    api_key = key if key is not None else os.environ.get("GROQ_API_KEY", "")
    if type(api_key) is not str or not api_key.startswith("gsk_") or len(api_key) < 16:
        raise GroqPreviewError("missing_api_key")
    body = json.dumps({
        "model": MODEL, "messages": messages, "tools": definitions,
        "tool_choice": "auto", "parallel_tool_calls": False,
        "stream": False, "reasoning_effort": "low",
        "include_reasoning": False, "max_completion_tokens": 128,
    }, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(body) > 3500:
        raise ValueError("Oversized reviewed shadow request")
    req = Request(
        ENDPOINT, data=body, method="POST",
        headers={"Authorization": "Bearer " + api_key,
                 "Content-Type": "application/json",
                 "Accept": "application/json", "User-Agent": USER_AGENT},
    )
    send = transport or urlopen
    try:
        with send(req, timeout=timeout) as response:
            if getattr(response, "status", 200) != 200:
                raise GroqPreviewError("unexpected_status",
                                       http_status=response.status)
            raw = response.read(24_001)
            if len(raw) > 24_000:
                raise GroqPreviewError("response_too_large")
    except HTTPError as exc:
        raise GroqPreviewError(classify_http_error(exc.code),
                               http_status=exc.code) from None
    except (URLError, OSError, TimeoutError):
        raise GroqPreviewError("network_unavailable") from None
    try:
        parsed = json.loads(raw)
        if type(parsed) is not dict:
            raise ValueError("Invalid shape")
        return parsed
    except (ValueError, TypeError, UnicodeDecodeError):
        raise GroqPreviewError("invalid_response") from None
