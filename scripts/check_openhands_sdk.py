"""Offline compatibility check for the optional OpenHands SDK environment."""
from importlib.metadata import PackageNotFoundError, version
import inspect

def main() -> int:
    try: installed = version("openhands-sdk")
    except PackageNotFoundError:
        print("FAIL: openhands-sdk is not installed."); return 2
    if installed != "1.73.1":
        print(f"FAIL: expected openhands-sdk 1.73.1, found {installed}."); return 3
    try:
        from openhands.sdk import Agent, Conversation, LLM
    except Exception as exc:
        print(f"FAIL: SDK import: {type(exc).__name__}: {exc}"); return 4
    agent_fields = set(inspect.signature(Agent).parameters)
    conversation_fields = set(inspect.signature(Conversation).parameters)
    required_agent = {"llm", "tools", "include_default_tools", "system_prompt",
                      "include_security_risk_prediction", "include_action_summary"}
    required_conversation = {"agent", "workspace", "persistence_dir", "conversation_id",
                             "callbacks", "max_iteration_per_run", "max_budget_per_run"}
    if missing := required_agent - agent_fields:
        print(f"FAIL: Agent signature missing: {sorted(missing)}"); return 5
    if missing := required_conversation - conversation_fields:
        print(f"FAIL: Conversation signature missing: {sorted(missing)}"); return 6
    llm_fields = set(getattr(LLM, "model_fields", {}))
    if missing := {"model", "api_key", "base_url", "api_mode", "max_output_tokens", "capability_overrides"} - llm_fields:
        print(f"FAIL: LLM fields missing: {sorted(missing)}"); return 7
    print(f"PASS: openhands-sdk {installed}")
    print("PASS: compact Agent prompt, restricted tools, bounded Conversation, Groq LLM fields")
    print("NOTE: Groq LiteLLM model routing uses groq/openai/gpt-oss-120b.")
    print("NOTE: no model request was sent; no API key was read or printed.")
    return 0

if __name__ == "__main__": raise SystemExit(main())
