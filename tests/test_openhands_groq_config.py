import os
import unittest
from unittest.mock import patch
from satou.agent.openhands.groq_config import GROQ_OPENHANDS_BASE_URL, GROQ_OPENHANDS_MODEL, create_groq_openhands_llm

class FakeLLM:
    def __init__(self, **kwargs): self.kwargs = kwargs

class GroqConfigTests(unittest.TestCase):
    def test_requires_key(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "GROQ_API_KEY"):
                create_groq_openhands_llm(llm_class=FakeLLM)
    def test_bounded_groq_config(self):
        with patch.dict(os.environ, {"GROQ_API_KEY": "test-secret"}):
            cfg = create_groq_openhands_llm(llm_class=FakeLLM).kwargs
        self.assertEqual(cfg["model"], "groq/openai/gpt-oss-120b")
        self.assertEqual(cfg["model"], GROQ_OPENHANDS_MODEL)
        self.assertEqual(cfg["base_url"], GROQ_OPENHANDS_BASE_URL)
        self.assertEqual(cfg["api_mode"], "chat")
        self.assertEqual(cfg["capability_overrides"], {"supports_prompt_cache_key": False})
        self.assertEqual(cfg["max_output_tokens"], 512)
        self.assertEqual(cfg["num_retries"], 0)
        self.assertNotEqual(str(cfg["api_key"]), "test-secret")

if __name__ == "__main__": unittest.main()
