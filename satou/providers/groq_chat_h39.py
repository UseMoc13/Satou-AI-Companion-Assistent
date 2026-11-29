"""H39-B3.27: HTTPS Groq provider for bounded, consented typed chat.

Cannot access device tools or filesystem; accepts only role/content messages,
fixed endpoint and model, explicit User-Agent. No retry, no streaming.
"""
from __future__ import annotations

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from satou.providers.groq_preview_h39 import (
    ENDPOINT, MODEL, GroqPreviewError, classify_http_error,
)

USER_AGENT = "SatouAI-Companion/0.2 (Groq-OptIn-Chat)"


def groq_chat(messages: list[dict], *, key=None, transport=None,
              timeout: int = 20, public_concept: bool = False,
              max_completion_tokens: int = 256) -> dict:
    # C uses at most three consented prior pairs plus system/new user.
    if type(messages) is not list or not 2 <= len(messages) <= 8:
        raise ValueError("Invalid bounded Groq chat messages")
    if type(messages[0]) is not dict or type(messages[-1]) is not dict:
        raise ValueError("Malformed Groq chat messages")
    if messages[0].get("role") != "system" or messages[-1].get("role") != "user":
        raise ValueError("Invalid Groq chat role sequence")
    if not all(
        type(m) is dict and set(m) == {"role", "content"}
        and m["role"] in ("system", "user", "assistant")
        and type(m["content"]) is str and 0 < len(m["content"]) <= 550
        for m in messages
    ):
        raise ValueError("Invalid Groq chat fields")
    for i, message in enumerate(messages[1:-1]):
        if message["role"] != ("user" if i % 2 == 0 else "assistant"):
            raise ValueError("Invalid Groq chat history ordering")
    # Existing ordinary chat policy is unchanged. Public concepts use a
    # separate exact source-controlled 2-message policy; no arbitrary bypass.
    if type(public_concept) is not bool:
        raise ValueError("Invalid public concept request flag")
    if public_concept:
        from satou.core.groq_public_concept_h39 import is_exact_public_concept_payload
        if not is_exact_public_concept_payload(messages):
            raise PermissionError("Unapproved public concept payload")
    else:
        from satou.core.groq_chat_gateway_h39 import cloud_text_allowed
        for msg in messages:
            if msg["role"] == "user" and not cloud_text_allowed(msg["content"]):
                raise PermissionError("Private/unsafe chat rejected from cloud")
    api_key = key if key is not None else os.environ.get("GROQ_API_KEY", "")
    if not isinstance(api_key, str) or not api_key.startswith("gsk_") or len(api_key) < 16:
        raise GroqPreviewError("missing_api_key")
    if type(timeout) is not int or not 2 <= timeout <= 40:
        raise ValueError("Invalid network timeout")
    # Fixed presets only; not an arbitrary model- or user-provided limit.
    if type(max_completion_tokens) is not int or max_completion_tokens not in (192, 256):
        raise ValueError("Invalid Groq completion budget")
    payload = json.dumps({
        "model": MODEL, "messages": messages, "stream": False,
        "reasoning_effort": "low", "include_reasoning": False,
        "max_completion_tokens": max_completion_tokens,
    }, ensure_ascii=False).encode("utf-8")
    if len(payload) > 5000:
        raise ValueError("Cloud request exceeds size limit")
    request = Request(
        ENDPOINT, data=payload, method="POST",
        headers={"Authorization": "Bearer " + api_key,
                 "Content-Type": "application/json",
                 "Accept": "application/json", "User-Agent": USER_AGENT},
    )
    sender = transport or urlopen
    try:
        with sender(request, timeout=timeout) as response:
            if getattr(response, "status", 200) != 200:
                raise GroqPreviewError("unexpected_status",
                                       http_status=response.status)
            body = response.read(128_001)
            if len(body) > 128_000:
                raise GroqPreviewError("response_too_large")
    except HTTPError as exc:
        raise GroqPreviewError(classify_http_error(exc.code),
                               http_status=exc.code) from None
    except (URLError, TimeoutError, OSError):
        raise GroqPreviewError("network_unavailable") from None
    try:
        data = json.loads(body)
        answer = data["choices"][0]["message"]["content"]
        if type(answer) is not str or not answer.strip():
            raise ValueError("Blank answer")
        usage = data.get("usage") or {}
        token_count = usage.get("total_tokens")
        return {
            "answer": answer[:4000],
            "model": MODEL,
            "total_tokens": token_count if type(token_count) is int
            and 0 <= token_count <= 1000000 else 0,
        }
    except (ValueError, TypeError, KeyError, IndexError, AttributeError):
        raise GroqPreviewError("invalid_response") from None
