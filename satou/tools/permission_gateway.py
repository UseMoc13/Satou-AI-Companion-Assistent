"""One user approval for one immutable local read-tool preview."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import json
from threading import Lock

from satou.tools.registry import SafeToolRegistry, ToolValidationError


@dataclass(frozen=True)
class ToolPreview:
    tool: str
    _arguments_json: str

    @property
    def arguments(self) -> dict:
        return json.loads(self._arguments_json)


class ToolPermissionGateway:
    """Bind a caller's user consent to a validated payload and registry."""

    def __init__(self, registry: SafeToolRegistry, tool: str, args: dict,
                 *, available: Callable[[], bool]):
        if not available():
            raise ToolValidationError("Operasi tool tidak tersedia.")
        registry.validate(tool, args)
        # The registry accepts local reads only. Snapshot before preview or consent.
        preview = ToolPreview(tool, json.dumps(args, ensure_ascii=False))
        registry.validate(preview.tool, preview.arguments)
        self._registry = registry
        self._preview = preview
        self._available = available
        self._state = "pending"
        self._lock = Lock()

    @property
    def preview(self) -> ToolPreview:
        return self._preview

    def approve(self, preview: ToolPreview, *, terminal_accepted: bool) -> bool:
        """Record the result of the caller's trusted terminal confirmation."""
        return self._approve(preview, terminal_accepted)

    def approve_avatar(self, preview: ToolPreview, *, accepted: bool) -> bool:
        """Record a desktop decision after the bridge matches its preview token."""
        return self._approve(preview, accepted)

    def _approve(self, preview: ToolPreview, confirmed: bool) -> bool:
        with self._lock:
            if self._state != "pending":
                return False
            accepted = (preview is self._preview and confirmed is True
                        and self._available())
            self._state = "approved" if accepted else "closed"
            return accepted

    def execute(self, preview: ToolPreview) -> dict:
        with self._lock:
            approved = (self._state == "approved" and preview is self._preview
                        and self._available())
            # Consume even if the handler fails or another thread attempts a retry.
            self._state = "closed"
            if not approved:
                raise ToolValidationError("Persetujuan tool tidak berlaku.")
        return self._registry.execute(preview.tool, preview.arguments)
