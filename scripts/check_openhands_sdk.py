"""Offline compatibility check for the optional OpenHands SDK environment."""
from __future__ import annotations

import inspect
from importlib.metadata import PackageNotFoundError, version


def main() -> int:
    try:
        installed = version("openhands-sdk")
    except PackageNotFoundError:
        print("FAIL: openhands-sdk is not installed in this interpreter.")
        return 2

    expected = "1.73.1"
    if installed != expected:
        print(f"FAIL: expected openhands-sdk {expected}, found {installed}.")
        return 3

    try:
        from openhands.sdk import Agent, AgentContext, Conversation, LLM
    except Exception as exc:
        print(f"FAIL: SDK import failed: {type(exc).__name__}: {exc}")
        return 4

    agent_signature = inspect.signature(Agent)
    conversation_signature = inspect.signature(Conversation)
    context_signature = inspect.signature(AgentContext)
    required_agent = {"llm", "tools", "include_default_tools", "agent_context"}
    required_conversation = {
        "agent", "workspace", "persistence_dir", "conversation_id", "callbacks"
    }
    missing_agent = required_agent - set(agent_signature.parameters)
    missing_conversation = required_conversation - set(conversation_signature.parameters)
    if missing_agent or missing_conversation:
        print(f"FAIL: Agent signature missing: {sorted(missing_agent)}")
        print(f"FAIL: Conversation signature missing: {sorted(missing_conversation)}")
        return 5
    if "system_message_suffix" not in context_signature.parameters:
        print("FAIL: AgentContext does not expose system_message_suffix.")
        return 6

    print(f"PASS: openhands-sdk {installed}")
    print("PASS: Agent, AgentContext, Conversation, and LLM imports")
    print("PASS: tool-free Agent and persistent Conversation signatures")
    print("NOTE: no model request was sent; no API key was read or printed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
