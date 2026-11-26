"""S16-A5 explicitly requested, read-only localhost Ollama/Qwen health check.

No Groq, no generation, no model loading, no configuration writes. The
single HTTP GET is permitted only from the trusted typed CLI command.
Default imports and pure probes are offline and fully mock-testable.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from urllib.parse import urlsplit
from urllib.error import URLError, HTTPError
from urllib.request import (
    Request, build_opener, HTTPRedirectHandler, ProxyHandler,
)

from satou.core.dual_mode_readiness_s16 import SATOU_TARGET

MAX_RESPONSE = 65536


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True)
class LocalHealth:
    status: str
    target_installed: bool = False
    available_models: int = 0


def validate_local_endpoint(value: str) -> str:
    """Permit only exact IPv4 loopback Ollama URL, no proxy/remote/credentials."""
    if type(value) is not str:
        raise ValueError("Invalid Ollama URL")
    url = urlsplit(value)
    if (url.scheme != "http" or url.hostname != "127.0.0.1" or
            url.port != 11434 or url.username is not None or
            url.password is not None or url.path not in ("", "/") or
            url.query or url.fragment or value not in
            ("http://127.0.0.1:11434", "http://127.0.0.1:11434/")):
        raise ValueError("Only local Ollama 127.0.0.1:11434 is allowed")
    return "http://127.0.0.1:11434"


def inspect_tags(data: object) -> LocalHealth:
    """Pure, bounded model-list inspection; never return raw model metadata."""
    if type(data) is not dict:
        return LocalHealth("invalid_response")
    models = data.get("models")
    if type(models) is not list or len(models) > 500:
        return LocalHealth("invalid_response")
    names = []
    for item in models:
        if (type(item) is not dict or
                type(item.get("name")) is not str or
                len(item["name"]) > 180):
            return LocalHealth("invalid_response")
        names.append(item["name"])
    return LocalHealth("ready" if SATOU_TARGET in names else "model_missing",
                       SATOU_TARGET in names, len(names))


def probe_local_qwen(url: str, *, fetch=None) -> LocalHealth:
    """One GET /api/tags only. No API key, POST, redirects or auto-pull.

    The injected fetch(url) is ONLY for unit tests. The real transport is
    isolated, ignores ambient HTTP proxies, and rejects any redirect.
    """
    try:
        endpoint = validate_local_endpoint(url)
    except (ValueError, TypeError):
        return LocalHealth("invalid_endpoint")
    try:
        if fetch is None:
            opener = build_opener(ProxyHandler({}), _NoRedirect())
            request = Request(endpoint + "/api/tags", method="GET")
            with opener.open(request, timeout=3) as response:
                if getattr(response, "status", 200) != 200:
                    return LocalHealth("unreachable")
                body = response.read(MAX_RESPONSE + 1)
        else:
            body = fetch(endpoint + "/api/tags")
        if type(body) is not bytes or len(body) > MAX_RESPONSE:
            return LocalHealth("invalid_response")
        parsed = json.loads(body)
        return inspect_tags(parsed)
    except (URLError, HTTPError, TimeoutError, OSError):
        return LocalHealth("unreachable")
    except (ValueError, TypeError, UnicodeDecodeError):
        return LocalHealth("invalid_response")


def local_health_lines(result: LocalHealth) -> tuple[str, ...]:
    """Constant code + bounded numeric counts, no names, body or secrets."""
    if not isinstance(result, LocalHealth):
        raise TypeError("Health result required")
    codes = {"ready", "model_missing", "invalid_response",
             "invalid_endpoint", "unreachable"}
    code = result.status if result.status in codes else "invalid_response"
    return (
        "[S16-A5] Hanya memeriksa /api/tags Ollama lokal; tidak generate/pull model.",
        f"[S16-A5] Status: {code} | Qwen target tersedia: "
        f"{'ya' if result.target_installed else 'tidak'}.",
        "[S16-A5] Model chat produksi tidak diubah; Groq tetap nonaktif.",
    )
