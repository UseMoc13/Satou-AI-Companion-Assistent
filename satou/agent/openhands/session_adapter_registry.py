"""Process-local, fail-closed bindings for conversation-scoped Satou adapters.

Only opaque tokens belong in serialized OpenHands Tool parameters. Adapter objects
and approval callbacks remain in this registry and are never serialized.
"""
from __future__ import annotations

from dataclasses import dataclass
import secrets
import threading
from typing import Any


class UnknownSessionToken(PermissionError):
    """Raised when a tool refers to an unknown or closed Satou session."""


@dataclass
class _Entry:
    adapter: Any
    leases: int = 0
    closed: bool = False


class AdapterLease:
    """A releasable reference to one session adapter."""

    def __init__(self, registry: "SessionAdapterRegistry", token: str) -> None:
        self._registry = registry
        self._token = token
        self._released = False
        self._lock = threading.Lock()

    @property
    def adapter(self) -> Any:
        with self._lock:
            if self._released:
                raise UnknownSessionToken("Satou adapter lease is already released")
            return self._registry._resolve_lease(self._token)

    def close(self) -> None:
        with self._lock:
            if self._released:
                return
            self._released = True
        self._registry._release(self._token)


class SessionAdapterRegistry:
    """Thread-safe token registry; closing a session invalidates all its leases."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._entries: dict[str, _Entry] = {}

    def register(self, adapter: Any) -> str:
        if adapter is None:
            raise ValueError("adapter is required")
        with self._lock:
            token = secrets.token_urlsafe(32)
            while token in self._entries:
                token = secrets.token_urlsafe(32)
            self._entries[token] = _Entry(adapter=adapter)
            return token

    def acquire(self, token: str) -> AdapterLease:
        with self._lock:
            entry = self._entries.get(token)
            if entry is None or entry.closed:
                raise UnknownSessionToken("unknown or closed Satou session")
            entry.leases += 1
            return AdapterLease(self, token)

    def close_session(self, token: str) -> None:
        with self._lock:
            entry = self._entries.get(token)
            if entry is None:
                return
            entry.closed = True
            if entry.leases == 0:
                self._entries.pop(token, None)

    def _resolve_lease(self, token: str) -> Any:
        with self._lock:
            entry = self._entries.get(token)
            if entry is None or entry.closed:
                raise UnknownSessionToken("unknown or closed Satou session")
            return entry.adapter

    def _release(self, token: str) -> None:
        with self._lock:
            entry = self._entries.get(token)
            if entry is None:
                return
            entry.leases = max(0, entry.leases - 1)
            if entry.closed and entry.leases == 0:
                self._entries.pop(token, None)

    def __len__(self) -> int:
        with self._lock:
            return sum(not entry.closed for entry in self._entries.values())
