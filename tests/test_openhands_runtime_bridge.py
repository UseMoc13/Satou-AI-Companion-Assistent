from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from satou.agent.openhands.events import normalize_event
from satou.agent.openhands.runtime_bridge import OpenHandsRuntimeBridge


class FakeRuntime:
    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.messages = []
        self.closed = False
        self.raise_on_close = False

    def send_message(self, message):
        self.messages.append(message)

    def run(self):
        return "finished"

    def close(self):
        self.closed = True
        if self.raise_on_close:
            raise RuntimeError("runtime close failed")


class OpenHandsRuntimeBridgeTests(unittest.TestCase):
    def test_start_and_run_turn_use_explicit_factory(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "project"
            workspace.mkdir()
            created = []
            def factory(**kwargs):
                runtime = FakeRuntime(**kwargs)
                created.append(runtime)
                return runtime

            bridge = OpenHandsRuntimeBridge(
                workspace_root=root, runtime_factory=factory, instructions="Capri persona"
            )
            session = bridge.start(session_id="a" * 32, workspace=workspace)
            self.assertEqual(session.workspace, workspace.resolve())
            self.assertEqual(bridge.run_turn("Review this project"), "finished")
            self.assertEqual(created[0].messages, ["Review this project"])
            self.assertEqual(created[0].kwargs["instructions"], "Capri persona")
            bridge.close()
            self.assertTrue(created[0].closed)
            self.assertIsNone(bridge.session)

    def test_close_callback_runs_exactly_once(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "project"
            workspace.mkdir()
            calls = []
            bridge = OpenHandsRuntimeBridge(
                workspace_root=root, runtime_factory=FakeRuntime,
                instructions="persona", on_close=lambda: calls.append("closed")
            )
            bridge.start(session_id="d" * 32, workspace=workspace)
            bridge.close()
            bridge.close()
            self.assertEqual(calls, ["closed"])

    def test_close_callback_runs_even_when_runtime_close_raises(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "project"
            workspace.mkdir()
            calls = []
            runtimes = []
            def factory(**kwargs):
                runtime = FakeRuntime(**kwargs)
                runtime.raise_on_close = True
                runtimes.append(runtime)
                return runtime
            bridge = OpenHandsRuntimeBridge(
                workspace_root=root, runtime_factory=factory,
                instructions="persona", on_close=lambda: calls.append("closed")
            )
            bridge.start(session_id="e" * 32, workspace=workspace)
            with self.assertRaisesRegex(RuntimeError, "runtime close failed"):
                bridge.close()
            bridge.close()
            self.assertEqual(calls, ["closed"])
            self.assertIsNone(bridge.session)

    def test_factory_failure_runs_close_callback(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "project"
            workspace.mkdir()
            calls = []
            def factory(**kwargs):
                raise RuntimeError("factory failed")
            bridge = OpenHandsRuntimeBridge(
                workspace_root=root, runtime_factory=factory,
                instructions="persona", on_close=lambda: calls.append("closed")
            )
            with self.assertRaisesRegex(RuntimeError, "factory failed"):
                bridge.start(session_id="f" * 32, workspace=workspace)
            self.assertEqual(calls, ["closed"])
            with self.assertRaisesRegex(RuntimeError, "already been closed"):
                bridge.start(session_id="1" * 32, workspace=workspace)

    def test_rejects_workspace_outside_approved_root(self):
        with TemporaryDirectory() as tmp, TemporaryDirectory() as outside:
            root = Path(tmp)
            bridge = OpenHandsRuntimeBridge(
                workspace_root=root, runtime_factory=FakeRuntime, instructions="persona"
            )
            with self.assertRaises(ValueError):
                bridge.start(session_id="b" * 32, workspace=Path(outside))

    def test_rejects_invalid_session_id_and_empty_message(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "project"
            workspace.mkdir()
            bridge = OpenHandsRuntimeBridge(
                workspace_root=root, runtime_factory=FakeRuntime, instructions="persona"
            )
            with self.assertRaises(ValueError):
                bridge.start(session_id="../unsafe", workspace=workspace)
            bridge.start(session_id="c" * 32, workspace=workspace)
            with self.assertRaises(ValueError):
                bridge.run_turn(" ")
            bridge.close()

    def test_unknown_event_is_ignored_without_repr_leak(self):
        class UnknownEvent:
            def __repr__(self):
                return "secret payload"
        self.assertIsNone(normalize_event(UnknownEvent()))

    def test_error_event_is_generic_and_terminal(self):
        class AgentErrorEvent:
            detail = "sensitive stack trace"
        update = normalize_event(AgentErrorEvent())
        self.assertTrue(update.terminal)
        self.assertNotIn("sensitive", update.message)


if __name__ == "__main__":
    unittest.main()
