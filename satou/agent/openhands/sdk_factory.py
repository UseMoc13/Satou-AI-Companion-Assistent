"""Optional OpenHands SDK factory using a compact, tool-restricted prompt."""
from __future__ import annotations
from pathlib import Path
import uuid
from typing import Any, Callable

def create_sdk_runtime_factory(*, llm: Any, persistence_root: Path,
                               agent_class: type | None = None,
                               conversation_class: type | None = None) -> Callable[..., Any]:
    """Create a lazy SDK factory. Instructions become the complete system prompt."""
    if llm is None:
        raise ValueError("an explicitly configured OpenHands LLM is required")
    root = Path(persistence_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    if agent_class is None or conversation_class is None:
        try:
            from openhands.sdk import Agent, Conversation
        except ImportError as exc:
            raise RuntimeError("OpenHands SDK is not installed in this Python environment") from exc
        agent_class = agent_class or Agent
        conversation_class = conversation_class or Conversation

    def factory(*, workspace: str, conversation_id: str, instructions: str,
                callbacks: list[Callable[[Any], None]]) -> Any:
        if not isinstance(instructions, str) or not instructions.strip():
            raise ValueError("compact system instructions must not be empty")
        session_id = uuid.UUID(hex=conversation_id)
        session_dir = (root / session_id.hex).resolve()
        if not session_dir.is_relative_to(root):
            raise ValueError("invalid OpenHands persistence path")
        session_dir.mkdir(parents=True, exist_ok=True)
        agent = agent_class(
            llm=llm, tools=[], include_default_tools=["FinishTool"],
            system_prompt=instructions.strip(),
            include_security_risk_prediction=False,
            include_action_summary=False,
        )
        return conversation_class(
            agent=agent, workspace=workspace, persistence_dir=str(session_dir),
            conversation_id=session_id, callbacks=callbacks,
            delete_on_close=False, visualizer=None,
            max_iteration_per_run=3, max_budget_per_run=0.02,
        )
    return factory
