"""Groq configuration for the optional OpenHands SDK environment."""
from __future__ import annotations
import os
from typing import Any

GROQ_OPENHANDS_MODEL = "groq/openai/gpt-oss-120b"
GROQ_OPENHANDS_BASE_URL = "https://api.groq.com/openai/v1"

def create_groq_openhands_llm(*, llm_class: type | None = None) -> Any:
    """Build a bounded LiteLLM Groq-provider LLM without exposing credentials."""
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not set. Set it in the current shell; never paste it into source code or commit it.")
    if llm_class is None:
        try:
            from openhands.sdk import LLM
        except ImportError as exc:
            raise RuntimeError("OpenHands SDK is not installed in this Python environment") from exc
        llm_class = LLM
    from pydantic import SecretStr
    return llm_class(
        model=GROQ_OPENHANDS_MODEL, api_key=SecretStr(api_key),
        base_url=GROQ_OPENHANDS_BASE_URL, api_mode="chat",
        # Groq rejects this OpenAI-only request hint; OpenHands otherwise adds it per conversation.
        capability_overrides={"supports_prompt_cache_key": False},
        max_output_tokens=512, max_message_chars=12000,
        num_retries=0, timeout=60,
    )
