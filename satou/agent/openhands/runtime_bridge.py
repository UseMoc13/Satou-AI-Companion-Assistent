"""Dependency-injected OpenHands conversation lifecycle bridge.

No SDK imports or runtime are created at import time. The application must inject
an explicitly configured runtime factory after its model, workspace, and approved
tool set have been validated by Satou.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import threading
from typing import Any, Callable, Protocol

from satou.agent.openhands.events import AgentUpdate, normalize_event


_SESSION_ID = re.compile(r"^[a-f0-9]{32}$")


class ConversationRuntime(Protocol):
    def send_message(self, message: str) -> Any: ...
    def run(self) -> Any: ...
    def close(self) -> Any: ...


RuntimeFactory = Callable[..., ConversationRuntime]
UpdateCallback = Callable[[AgentUpdate], None]
CloseCallback = Callable[[], None]


@dataclass(frozen=True)
class RuntimeSession:
    session_id: str
    workspace: Path


class OpenHandsRuntimeBridge:
    """Own one explicitly configured SDK conversation and its cleanup callback."""

    def __init__(
        self,
        *,
        workspace_root: Path,
        runtime_factory: RuntimeFactory,
        instructions: str,
        on_update: UpdateCallback | None = None,
        on_close: CloseCallback | None = None,
    ) -> None:
        self._workspace_root = Path(workspace_root).resolve()
        self._runtime_factory = runtime_factory
        self._instructions = instructions
        self._on_update = on_update
        self._on_close = on_close
        self._cleanup_done = False
        self._runtime: ConversationRuntime | None = None
        self._session: RuntimeSession | None = None
        self._lock = threading.RLock()
        self._run_lock = threading.Lock()

    @property
    def session(self) -> RuntimeSession | None:
        with self._lock:
            return self._session

    def _run_cleanup_once(self) -> None:
        callback: CloseCallback | None = None
        with self._lock:
            if not self._cleanup_done:
                self._cleanup_done = True
                callback = self._on_close
        if callback is not None:
            callback()

    def start(self, *, session_id: str, workspace: Path) -> RuntimeSession:
        if not isinstance(session_id, str) or not _SESSION_ID.fullmatch(session_id):
            raise ValueError("session_id must be a 32-character lowercase hex identifier")
        resolved = Path(workspace).resolve()
        if not resolved.is_dir() or not resolved.is_relative_to(self._workspace_root):
            raise ValueError("workspace must be an existing directory inside the approved root")
        with self._lock:
            if self._cleanup_done:
                raise RuntimeError("this OpenHands bridge has already been closed")
            if self._runtime is not None:
                raise RuntimeError("an OpenHands session is already active")
            try:
                runtime = self._runtime_factory(
                    workspace=str(resolved),
                    conversation_id=session_id,
                    instructions=self._instructions,
                    callbacks=[self._handle_event],
                )
            except Exception:
                # A session binding may already exist before runtime construction.
                self._run_cleanup_once()
                raise
            self._runtime = runtime
            self._session = RuntimeSession(session_id=session_id, workspace=resolved)
            return self._session

    def run_turn(self, message: str) -> Any:
        if not isinstance(message, str) or not message.strip():
            raise ValueError("message must not be empty")
        with self._run_lock:
            with self._lock:
                runtime = self._runtime
                if runtime is None:
                    raise RuntimeError("no active OpenHands session")
                runtime.send_message(message.strip())
            return runtime.run()

    def close(self) -> None:
        # Wait for an active turn to finish before tearing down its runtime.
        with self._run_lock:
            with self._lock:
                runtime, self._runtime = self._runtime, None
                self._session = None
            try:
                if runtime is not None:
                    runtime.close()
            finally:
                # The SDK binding/token must be invalidated even if SDK close fails.
                self._run_cleanup_once()

    def _handle_event(self, event: Any) -> None:
        update = normalize_event(event)
        callback = self._on_update
        if update is not None and callback is not None:
            try:
                callback(update)
            except Exception:
                # UI observers must not be able to crash the agent execution loop.
                return
