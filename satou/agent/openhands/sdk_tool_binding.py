"""Optional OpenHands SDK ToolDefinition backed by session-scoped Satou adapters.

The SDK's process-global registry stores only this tool class. Serialized Tool
parameters contain an opaque session token; adapters and approval callbacks stay
in the process-local SessionAdapterRegistry.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import threading
from typing import Any

from satou.agent.openhands.session_adapter_registry import SessionAdapterRegistry, UnknownSessionToken
from satou.agent.openhands.tool_adapter import SatouToolAdapter

_TOOL_NAME = "SatouReadOnlyTool"
_SESSION_ADAPTERS = SessionAdapterRegistry()
_SDK_LOCK = threading.RLock()
_SDK_TOOL_CLASS: type | None = None

@dataclass
class SdkToolBinding:
    """Conversation-owned SDK Tool spec and its session registration."""
    token: str
    tool_spec: Any
    _closed: bool = False

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        _SESSION_ADAPTERS.close_session(self.token)

def _get_sdk_tool_class() -> type:
    """Import and register the SDK tool class only when integration is requested."""
    global _SDK_TOOL_CLASS
    with _SDK_LOCK:
        if _SDK_TOOL_CLASS is not None:
            return _SDK_TOOL_CLASS
        try:
            from pydantic import Field
            from openhands.sdk.tool import Action, Observation, Tool, ToolAnnotations, ToolDefinition, ToolExecutor, register_tool
        except ImportError as exc:
            raise RuntimeError("OpenHands SDK and Pydantic are required to create an SDK tool binding") from exc

        class SatouReadOnlyAction(Action):
            tool_id: str = Field(description="Allowlisted Satou read-only tool identifier")
            arguments: dict[str, Any] = Field(default_factory=dict, description="Arguments for the selected Satou tool")

        class SatouReadOnlyObservation(Observation):
            pass

        class SatouReadOnlyExecutor(ToolExecutor):
            def __init__(self, token: str) -> None:
                self._lease = _SESSION_ADAPTERS.acquire(token)
                self._lock = threading.Lock()
                self._closed = False

            def __call__(self, action: Any, conversation: Any = None) -> Any:
                with self._lock:
                    if self._closed:
                        return SatouReadOnlyObservation.from_text("Satou session is closed; execution rejected.", is_error=True)
                    lease = self._lease
                try:
                    result = lease.adapter.execute(action.tool_id, action.arguments)
                    return SatouReadOnlyObservation.from_text(json.dumps(result, ensure_ascii=False, default=str))
                except Exception as exc:
                    return SatouReadOnlyObservation.from_text(f"Satou tool request rejected ({type(exc).__name__}).", is_error=True)

            def close(self) -> None:
                with self._lock:
                    if self._closed:
                        return
                    self._closed = True
                self._lease.close()

        class SatouReadOnlyTool(ToolDefinition[SatouReadOnlyAction, SatouReadOnlyObservation]):
            name = _TOOL_NAME
            catalog_description = "Request one allowlisted, read-only Satou capability. Satou validates and approves every execution."

            @classmethod
            def create(cls, conv_state: Any, session_token: str) -> list[Any]:
                if not isinstance(session_token, str) or not session_token:
                    raise UnknownSessionToken("missing Satou session token")
                executor = SatouReadOnlyExecutor(session_token)
                try:
                    return [cls(description=cls.catalog_description, action_type=SatouReadOnlyAction, observation_type=SatouReadOnlyObservation, annotations=ToolAnnotations(title="Satou read-only capability", readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False), executor=executor)]
                except Exception:
                    executor.close()
                    raise

        register_tool(_TOOL_NAME, SatouReadOnlyTool)
        _SDK_TOOL_CLASS = SatouReadOnlyTool
        return SatouReadOnlyTool

def create_sdk_tool_binding(adapter: SatouToolAdapter) -> SdkToolBinding:
    """Bind one adapter to an opaque token and return its serializable SDK spec.

    The caller owns the returned binding and must call close() when the
    corresponding OpenHands conversation closes.
    """
    if not isinstance(adapter, SatouToolAdapter):
        raise TypeError("adapter must be a SatouToolAdapter")
    tool_class = _get_sdk_tool_class()
    try:
        from openhands.sdk.tool import Tool
    except ImportError as exc:
        raise RuntimeError("OpenHands SDK is not installed") from exc
    token = _SESSION_ADAPTERS.register(adapter)
    try:
        spec = Tool(name=tool_class.name, params={"session_token": token})
    except Exception:
        _SESSION_ADAPTERS.close_session(token)
        raise
    return SdkToolBinding(token=token, tool_spec=spec)
