from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import uuid

from satou.agent.openhands.sdk_factory import create_sdk_runtime_factory


class FakeAgent:
    def __init__(self, **kwargs):
        self.kwargs = kwargs


class FakeAgentContext:
    def __init__(self, **kwargs):
        self.kwargs = kwargs


class FakeConversation:
    def __init__(self, **kwargs):
        self.kwargs = kwargs


class OpenHandsSdkFactoryTests(unittest.TestCase):
    def test_factory_builds_tool_free_persistent_conversation(self):
        with TemporaryDirectory() as tmp:
            factory = create_sdk_runtime_factory(
                llm=object(),
                persistence_root=Path(tmp),
                agent_class=FakeAgent,
                conversation_class=FakeConversation,
                context_class=FakeAgentContext,

            )
            sid = uuid.uuid4().hex
            callback = lambda event: None
            runtime = factory(
                workspace=str(Path(tmp)),
                conversation_id=sid,
                instructions="Capri identity",
                callbacks=[callback],
            )
            self.assertEqual(runtime.kwargs["agent"].kwargs["tools"], [])
            self.assertEqual(
                runtime.kwargs["agent"].kwargs["include_default_tools"], ["FinishTool"]
            )
            self.assertEqual(
                runtime.kwargs["agent"].kwargs["agent_context"].kwargs["system_message_suffix"],
                "Capri identity",
            )
            self.assertEqual(runtime.kwargs["conversation_id"], uuid.UUID(hex=sid))
            self.assertEqual(runtime.kwargs["callbacks"], [callback])
            self.assertFalse(runtime.kwargs["delete_on_close"])
            self.assertTrue(Path(runtime.kwargs["persistence_dir"]).is_dir())

    def test_factory_requires_explicit_llm(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                create_sdk_runtime_factory(llm=None, persistence_root=Path(tmp))


if __name__ == "__main__":
    unittest.main()
