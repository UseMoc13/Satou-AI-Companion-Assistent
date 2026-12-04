"""H39-B3.26: minimal opt-in Groq chat provider for public synthetic fixtures.

Never reads key files or logs headers/body; never retries automatically.
HTTPS fixed to api.groq.com; no configurable external destinations.
Production routing, streaming, fallback and tool calling are out of scope.
"""
from __future__ import annotations

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
MODEL = "openai/gpt-oss-20b"
# urllib defaults to Python-urllib/<version>. Some Groq edge configurations
# reject that signature with HTTP 403. Identify our client truthfully.
USER_AGENT = "SatouAI-Companion/0.2 (Groq-Synthetic-Preview)"


class GroqPreviewError(RuntimeError):
    def __init__(self, category: str, *, http_status: int = 0):
        self.category = category
        self.http_status = http_status
        super().__init__(f"Groq preview {category}")


def classify_http_error(code: int) -> str:
    if code == 401:
        return "authentication_failed"
    if code == 403:
        return "model_or_account_forbidden"
    if code == 429:
        return "rate_limited"
    if 500 <= code <= 599:
        return "service_unavailable"
    return "request_failed"


def call_synthetic_groq(messages: list[dict], *, live_opt_in: bool = False,
                        key: str | None = None, timeout: float = 25.0,
                        transport=None, request_variant: str = "full") -> dict:
    """Return only bounded answer and token usage, no raw request metadata."""
    if live_opt_in is not True:
        raise PermissionError("Groq request requires explicit live opt-in")
    if type(messages) is not list or len(messages) != 2:
        raise ValueError("Expected minimal synthetic system + user messages")
    if [m.get("role") for m in messages if type(m) is dict] != ["system", "user"]:
        raise ValueError("Unsupported cloud message roles")
    if any(type(m) is not dict or set(m) != {"role", "content"}
           or type(m["content"]) is not str or len(m["content"]) > 700
           for m in messages):
        raise ValueError("Malformed cloud messages")
    from satou.core.cloud_privacy_gateway_h39 import authorize_cloud_text, CloudContext
    authorize_cloud_text(CloudContext(
        text=messages[1]["content"], origin="public_synthetic",
        explicit_cloud_consent=True,
    ))
    api_key = key if key is not None else os.environ.get("GROQ_API_KEY", "")
    if not isinstance(api_key, str) or len(api_key.strip()) < 12:
        raise GroqPreviewError("missing_api_key")
    if not isinstance(timeout, (int, float)) or not 1 <= timeout <= 60:
        raise ValueError("Invalid bounded timeout")
    if request_variant not in ("full", "minimal"):
        raise ValueError("Unknown request variant")
    # The minimal variant matches the successful PowerShell shape but only
    # transmits the already-authorized exact public synthetic fixture.
    if request_variant == "minimal":
        request_data = {
            "model": MODEL, "messages": [messages[1]],
            "max_completion_tokens": 128,
        }
    else:
        request_data = {
            "model": MODEL, "messages": messages, "stream": False,
            "reasoning_effort": "low", "include_reasoning": False,
            "max_completion_tokens": 192,
        }
    payload = json.dumps(request_data).encode("utf-8")
    if len(payload) > 4000:
        raise ValueError("Oversized preview request")
    req = Request(
        ENDPOINT, data=payload, method="POST",
        headers={"Authorization": "Bearer " + api_key,
                 "Content-Type": "application/json",
                 "Accept": "application/json",
                 "User-Agent": USER_AGENT},
    )
    sender = transport or urlopen
    try:
        with sender(req, timeout=timeout) as response:
            if getattr(response, "status", 200) != 200:
                raise GroqPreviewError("unexpected_status", http_status=response.status)
            raw = response.read(128_001)
            if len(raw) > 128_000:
                raise GroqPreviewError("response_too_large")
    except HTTPError as exc:
        # Error body may contain data from the request; never echo it.
        raise GroqPreviewError(classify_http_error(exc.code),
                               http_status=exc.code) from None
    except (URLError, TimeoutError, OSError):
        raise GroqPreviewError("network_unavailable") from None
    try:
        result = json.loads(raw)
        choices = result["choices"]
        answer = choices[0]["message"]["content"]
        if type(answer) is not str or not answer.strip():
            raise ValueError("No reply text")
        usage = result.get("usage") or {}
        counts = {}
        for source, name in (("prompt_tokens", "prompt_tokens"),
                             ("completion_tokens", "completion_tokens"),
                             ("total_tokens", "total_tokens")):
            val = usage.get(source, 0)
            counts[name] = val if type(val) is int and 0 <= val <= 1_000_000 else 0
        return {"answer": answer[:4000], "usage": counts, "model": MODEL}
    except (KeyError, IndexError, ValueError, TypeError, AttributeError):
        raise GroqPreviewError("invalid_response") from None
