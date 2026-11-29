"""H36-C6A Groq local-function-call *proposal only* transport.

Uses the same fixed Groq HTTPS endpoint/model as existing consented chat,
but with independent opt-in and source-controlled SYNTHETIC examples only.
Never executes or dispatches tool calls or feeds results back to Groq.
Never reads a screen, file, user transcript or conversation history.
"""
from __future__ import annotations

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from satou.providers.groq_preview_h39 import (
    ENDPOINT, MODEL, GroqPreviewError, classify_http_error,
)
from satou.tools.capri_groq_planner_shadow_h36c6a import (
    synthetic_messages, synthetic_tool_schema,
)

USER_AGENT = "SatouAI-Companion/0.2 (H36-C6A-Synthetic-Shadow)"


def request_synthetic_shadow(fixture: str, permitted: tuple[str, ...], *,
                             live_opt_in: bool = False,
                             key: str | None = None, transport=None,
                             timeout: int = 15) -> dict:
    """One bounded tool-choice inference. Returns raw response only to parser.

    The caller MUST NOT expose this raw dict to logs, model or GUI, nor
    attempt to execute its tool_calls. No automatic retry or fallback.
    """
    if live_opt_in is not True:
        raise PermissionError("Synthetic Groq planner needs independent explicit opt-in")
    messages = synthetic_messages(fixture)
    definitions = synthetic_tool_schema(permitted)
    if type(timeout) is not int or not 2 <= timeout <= 30:
        raise ValueError("Invalid shadow timeout")
    api_key = key if key is not None else os.environ.get("GROQ_API_KEY", "")
    if type(api_key) is not str or not api_key.startswith("gsk_") or len(api_key) < 16:
        raise GroqPreviewError("missing_api_key")
    body = json.dumps({
        "model": MODEL,
        "messages": messages,
        "tools": definitions,
        "tool_choice": "auto",
        "parallel_tool_calls": False,
        "stream": False,
        "reasoning_effort": "low",
        "include_reasoning": False,
        "max_completion_tokens": 128,
    }, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(body) > 3500:
        raise ValueError("Oversized synthetic request")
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
            raise ValueError("Invalid type")
        # Parsed dict stays private to the exact enum-only response reviewer.
        return parsed
    except (ValueError, TypeError, UnicodeDecodeError):
        raise GroqPreviewError("invalid_response") from None
