"""Optional OpenHands SDK factory with a deliberately tool-free default.

Importing this module does not import OpenHands or initialize an LLM. The caller
must explicitly provide an already configured SDK LLM object. The default agent
has only FinishTool enabled; no terminal, editor, MCP, or external tools.
"""
from __future__ import annotations

from pathlib import Path
import uuid
from typing import Any, Callable


def create_sdk_runtime_factory(
    *,
    llm: Any,
    persistence_root: Path,
    agent_class: type | None = None,
    conversation_class: type | None = None,
    context_class: type | None = None,
) -> Callable[..., Any]:
    """Create a lazy factory compatible with OpenHandsRuntimeBridge.

    `llm` must be an explicitly configured `openhands.sdk.LLM` instance.
    Injecting SDK classes is supported for offline tests and dependency isolation.
    """
    if llm is None:
        raise ValueError("an explicitly configured OpenHands LLM is required")
    root = Path(persistence_root).resolve()
    root.mkdir(parents=True, exist_ok=True)

    if agent_class is None or conversation_class is None or context_class is None:
        try:
            from openhands.sdk import Agent, AgentContext, Conversation
        except ImportError as exc:
            raise RuntimeError(
                "OpenHands SDK is not installed in this Python environment"
            ) from exc
        agent_class = agent_class or Agent
        conversation_class = conversation_class or Conversation
        context_class = context_class or AgentContext

    def factory(
        *,
        workspace: str,
        conversation_id: str,
        instructions: str,
        callbacks: list[Callable[[Any], None]],
    ) -> Any:
        session_id = uuid.UUID(hex=conversation_id)
        session_dir = (root / session_id.hex).resolve()
        if not session_dir.is_relative_to(root):
            raise ValueError("invalid OpenHands persistence path")
        session_dir.mkdir(parents=True, exist_ok=True)

        context = context_class(system_message_suffix=instructions)
        agent = agent_class(
            llm=llm,
            tools=[],
            include_default_tools=["FinishTool"],
            agent_context=context,
        )
        return conversation_class(
            agent=agent,
            workspace=workspace,
            persistence_dir=str(session_dir),
            conversation_id=session_id,
            callbacks=callbacks,
            delete_on_close=False,
            visualizer=None,
        )

    return factory
