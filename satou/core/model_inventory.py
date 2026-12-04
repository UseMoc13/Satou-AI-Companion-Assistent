"""S12-A: explicit read-only inventory; never loads or generates with a model."""
from __future__ import annotations

import json
import re
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler

from satou.core.character_session import chat_model_for

MAX_BODY = 2 * 1024 * 1024
MAX_MODELS = 128
CAPABILITIES = {"completion", "vision", "embedding", "tools", "thinking", "insert"}
MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}\Z")


class InventoryError(RuntimeError):
    """Fixed diagnostic, no raw server body or environment data."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def local_base(value: str) -> str:
    try:
        url = urlsplit(value)
        port = url.port
        if (url.scheme == "http" and url.hostname in {"127.0.0.1", "localhost"}
                and port is not None and not url.username and not url.password
                and url.path in {"", "/"} and not url.query and not url.fragment):
            return f"http://{url.hostname}:{port}"
    except (TypeError, ValueError):
        pass
    raise InventoryError("invalid_local_endpoint")


def valid_name(value):
    return isinstance(value, str) and bool(MODEL_NAME.fullmatch(value))


def normalized(name):
    # Ollama defaults to :latest when the final path component has no tag.
    return name if ":" in name.rsplit("/", 1)[-1] else name + ":latest"


def byte_count(value):
    return value if type(value) is int and 0 <= value <= 2**50 else None


class LocalInventoryClient:
    def __init__(self, base_url):
        self.base = local_base(base_url)
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def request(self, endpoint, model=None):
        if endpoint in {"/api/tags", "/api/ps"} and model is None:
            request = Request(self.base + endpoint, method="GET")
        elif endpoint == "/api/show" and valid_name(model):
            request = Request(self.base + endpoint,
                data=json.dumps({"model": model}).encode("utf-8"),
                headers={"Content-Type": "application/json"}, method="POST")
        else:
            raise InventoryError("unsupported_inventory_request")
        try:
            with self.opener.open(request, timeout=5) as response:
                body = response.read(MAX_BODY + 1)
            if len(body) > MAX_BODY:
                raise InventoryError("response_too_large")
            result = json.loads(body)
            if not isinstance(result, dict):
                raise InventoryError("invalid_response")
            return result
        except InventoryError:
            raise
        except (OSError, ValueError, TypeError):
            raise InventoryError("local_api_unavailable") from None


def rows(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("models"), list):
        raise InventoryError("invalid_model_list")
    result = {}
    for row in payload["models"][:MAX_MODELS]:
        if not isinstance(row, dict):
            continue
        name = row.get("name") or row.get("model")
        if valid_name(name):
            result.setdefault(normalized(name), row)
    return result


def capability_list(payload):
    values = payload.get("capabilities") if isinstance(payload, dict) else None
    if not isinstance(values, list):
        return None
    return sorted({x for x in values if isinstance(x, str) and x in CAPABILITIES})


def audit_inventory(client, roles):
    """Only query tags, ps, and show for unique installed configured models.
    Installed disk size is not an estimate of runtime VRAM requirement.
    A failed ps/show remains unknown rather than pretending zero/unsupported.
    """
    installed = rows(client.request("/api/tags"))
    try:
        running = rows(client.request("/api/ps"))
    except InventoryError:
        running = None
    role_rows = []
    details = {}
    for role, name in roles.items():
        if not valid_name(name):
            role_rows.append({"role": role, "model": None, "status": "invalid_name"})
            continue
        key = normalized(name)
        if key not in details:
            tag = installed.get(key)
            if tag is None:
                details[key] = {"status": "not_listed", "disk_bytes": None,
                                "capabilities": None}
            else:
                try:
                    caps = capability_list(client.request("/api/show", key))
                except InventoryError:
                    caps = None
                details[key] = {"status": "installed", "disk_bytes": byte_count(tag.get("size")),
                                "capabilities": caps}
        info = details[key]
        active = running.get(key) if running is not None else None
        expected = {"chat": "completion", "fast": "completion",
                    "vision": "vision", "embedding": "embedding"}.get(role)
        caps = info["capabilities"]
        role_rows.append({"role": role, "model": name, **info,
            "capability_match": None if caps is None or expected is None else expected in caps,
            "loaded": None if running is None else active is not None,
            "loaded_bytes": byte_count(active.get("size")) if active else None,
            "vram_bytes": byte_count(active.get("size_vram")) if active else None})
    resident = None if running is None else [
        {"model": key, "loaded_bytes": byte_count(row.get("size")),
         "vram_bytes": byte_count(row.get("size_vram"))}
        for key, row in running.items()]
    return {"roles": role_rows, "resident_models": resident,
            "installed_count_observed": len(installed), "model_list_limit": MAX_MODELS}


def configured_roles(settings):
    return {"chat": chat_model_for(settings), "fast": settings.fast_model,
            "vision": settings.vision_model, "embedding": settings.embed_model}
