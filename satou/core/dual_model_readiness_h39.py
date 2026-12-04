"""H39-B3.22: read-only, opt-in readiness checks for two local Ollama servers.

This module never routes conversation, changes interaction mode, executes tools,
starts servers, loads/unloads models or mutates settings.
"""
from __future__ import annotations

from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException
import json
from urllib.parse import urlsplit

from satou.evaluation.natural_dialogue import validate_loopback_url


@dataclass(frozen=True)
class ModelTarget:
    role: str
    model: str
    url: str

    def __post_init__(self):
        if self.role not in ("assistant", "companion"):
            raise ValueError("Unknown interaction role")
        if not self.model or len(self.model) > 100 or any(
                char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:/-"
                for char in self.model):
            raise ValueError("Invalid local model tag")
        validate_loopback_url(self.url)


TARGETS = (
    ModelTarget("assistant", "qwen3.5:4b-q4_K_M", "http://127.0.0.1:11434"),
    ModelTarget("companion", "gemma4:e4b-it-q4_K_M", "http://127.0.0.1:11435"),
)


def inspect_target(target: ModelTarget, *, timeout: float = 5.0,
                   fetch=None) -> dict:
    """Return a diagnostic snapshot. /api/tags and /api/ps are read-only."""
    if not isinstance(target, ModelTarget):
        raise TypeError("Expected ModelTarget")
    if fetch is None:
        fetch = _fetch
    try:
        tags = fetch(target.url, "/api/tags", timeout)
        active = fetch(target.url, "/api/ps", timeout)
        names = {item.get("name") for item in tags.get("models", ())
                 if type(item) is dict}
        loaded = [x for x in active.get("models", ())
                  if type(x) is dict
                  and target.model in (x.get("name"), x.get("model"))]
        if type(tags.get("models")) is not list or type(active.get("models")) is not list:
            raise ValueError("Invalid Ollama response")
        if len(loaded) > 1:
            raise ValueError("Unexpected duplicate active models")
        selected = loaded[0] if loaded else {}
        # Ollama /api/ps omits processor details in some versions.
        # Do not infer CPU/GPU profile from a missing field.
        processor = selected.get("processor", "unknown") if loaded else "not_loaded"
        return {"role": target.role, "model": target.model, "url": target.url,
                "reachable": True, "installed": target.model in names,
                "loaded": bool(loaded), "processor": processor,
                "cpu_only_confirmed": bool(loaded) and processor in ("100% CPU", "cpu"),
                "error": ""}
    except (OSError, HTTPException, ValueError, TypeError, TimeoutError) as exc:
        return {"role": target.role, "model": target.model, "url": target.url,
                "reachable": False, "installed": False, "loaded": False,
                "processor": "unknown", "cpu_only_confirmed": False,
                "error": type(exc).__name__}


def _fetch(url: str, endpoint: str, timeout: float) -> dict:
    """No redirects/proxies, no credentials or arbitrary hosts."""
    parsed = urlsplit(validate_loopback_url(url))
    conn = HTTPConnection("127.0.0.1", parsed.port, timeout=timeout)
    try:
        conn.request("GET", endpoint)
        with conn.getresponse() as response:
            if response.status != 200:
                raise ValueError("Ollama returned non-200")
            if response.length is not None and response.length > 2_000_000:
                raise ValueError("Oversized response")
            payload = response.read(2_000_001)
            if len(payload) > 2_000_000:
                raise ValueError("Oversized response")
            result = json.loads(payload)
            if type(result) is not dict:
                raise ValueError("Invalid response structure")
            return result
    finally:
        conn.close()


def readiness_report(targets=TARGETS, *, fetch=None) -> tuple[dict, ...]:
    if (len(targets) != 2 or {t.role for t in targets} !=
            {"assistant", "companion"} or len({t.url for t in targets}) != 2):
        raise ValueError("Dual-model targets must have distinct roles and endpoints")
    return tuple(inspect_target(target, fetch=fetch) for target in targets)
