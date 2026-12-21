from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import uuid

from satou.agent.openhands.sdk_factory import create_sdk_runtime_factory


class FakeAgent:
    def __init__(self, **kwargs):
        self.kwargs = kwargs


class FakeConversation:
    def __init__(self, **kwargs):
        self.kwargs = kwargs


class OpenHandsSdkFactoryTests(unittest.TestCase):
    def test_factory_builds_compact_tool_free_persistent_conversation(self):
        with TemporaryDirectory() as tmp:
            factory = create_sdk_runtime_factory(
                llm=object(), persistence_root=Path(tmp),
                agent_class=FakeAgent, conversation_class=FakeConversation,
            )
            sid, callback = uuid.uuid4().hex, lambda event: None
            runtime = factory(
                workspace=tmp, conversation_id=sid,
                instructions="Compact Satou identity and security boundary",
                callbacks=[callback],
            )
            agent = runtime.kwargs["agent"].kwargs
            self.assertEqual(agent["tools"], [])
            self.assertEqual(agent["include_default_tools"], ["FinishTool"])
            self.assertEqual(agent["system_prompt"], "Compact Satou identity and security boundary")
            self.assertFalse(agent["include_security_risk_prediction"])
            self.assertFalse(agent["include_action_summary"])
            self.assertEqual(runtime.kwargs["conversation_id"], uuid.UUID(hex=sid))
            self.assertEqual(runtime.kwargs["callbacks"], [callback])
            self.assertFalse(runtime.kwargs["delete_on_close"])
            self.assertEqual(runtime.kwargs["max_iteration_per_run"], 3)
            self.assertEqual(runtime.kwargs["max_budget_per_run"], 0.02)
            self.assertTrue(Path(runtime.kwargs["persistence_dir"]).is_dir())

    def test_factory_passes_only_explicit_tool_specs(self):
        with TemporaryDirectory() as tmp:
            tool_spec = object()
            factory = create_sdk_runtime_factory(
                llm=object(), persistence_root=Path(tmp),
                agent_class=FakeAgent, conversation_class=FakeConversation,
                tools=[tool_spec],
            )
            runtime = factory(
                workspace=tmp, conversation_id=uuid.uuid4().hex,
                instructions="Satou prompt", callbacks=[],
            )
            self.assertEqual(runtime.kwargs["agent"].kwargs["tools"], [tool_spec])

    def test_factory_rejects_empty_instructions(self):
        with TemporaryDirectory() as tmp:
            factory = create_sdk_runtime_factory(
                llm=object(), persistence_root=Path(tmp),
                agent_class=FakeAgent, conversation_class=FakeConversation,
            )
            with self.assertRaises(ValueError):
                factory(workspace=tmp, conversation_id=uuid.uuid4().hex, instructions=" ", callbacks=[])

    def test_factory_requires_explicit_llm(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                create_sdk_runtime_factory(llm=None, persistence_root=Path(tmp))


if __name__ == "__main__":
    unittest.main()
