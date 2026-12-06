"""CTR-02D3D: trusted chat approval continuation and owner-loop dispatch."""
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from satou.tools.capri_command_permission_ctr02 import ValidatedScope
from satou.voice import capri_command_launch_chat_ctr02 as launch


class Feed:
    _closed = False

    def __init__(self, root):
        self.project_root = root
        self.backends = []
        self.results = []

    def publish_chat_backend(self, request_id, backend):
        self.backends.append((request_id, backend))
        return True

    def publish_result(self, request_id, message, error=False):
        self.results.append((request_id, message, error))
        return True


class Memory:
    def __init__(self):
        self.audit = []

    def audit_tool(self, tool, status):
        self.audit.append((tool, status))


class Bridge:
    def __init__(self):
        self.started = []
        self.decisions = []
        self.cancelled = []
        self.handle = object()
        self.status = "recorded"

    def begin(self, **kwargs):
        self.started.append(kwargs)
        return "capproval-" + "a" * 32

    def decide(self, decision, *, feed):
        self.decisions.append((decision, feed))
        return self.status

    def cancel(self, request_id):
        self.cancelled.append(request_id)
        return True


class Engine:
    def __init__(self, feed):
        self.settings = types.SimpleNamespace(character_id="capri", assistant_enabled=True)
        self._visual_feed = feed
        self._capri_command_approval_bridge = Bridge()
        self._capri_command_launch_pending = None
        self._capri_command_launch_decision_pending = None
        self._capri_command_launch_begin_request = None
        self._worker = None
        self._phase = types.SimpleNamespace(name="PROCESSING")
        self.assistant = types.SimpleNamespace(memory=Memory())

    @property
    def phase(self):
        return self._phase

    def _begin_capri_command_approval(self, **kwargs):
        return self._capri_command_approval_bridge.begin(**kwargs)

    def _take_capri_command_approval(self, request_id):
        return self._capri_command_approval_bridge.handle

    def _cancel_capri_command_approval(self, request_id):
        return self._capri_command_approval_bridge.cancel(request_id)


class CapriCommandLaunchChatCtr02Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.feed = Feed(Path(self.temp.name))
        self.engine = Engine(self.feed)
        self.command = types.SimpleNamespace(
            scope=ValidatedScope("registered_app", "app:calculator", True),
            app_name="calculator",
            intent=types.SimpleNamespace(tool_id="agent_desktop_launch"),
        )
        self.request_id = "chat-launch-123"
        self.decision = types.SimpleNamespace(
            approval_id="capproval-" + "a" * 32, token="b" * 32, accepted=True,
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_begin_publishes_exact_registered_scope_and_waits_without_dispatch(self):
        with patch.object(launch, "prepare_registered_launch", return_value=self.command):
            handled = launch.begin_chat_launch(
                self.engine, self.request_id, "Capri, buka kalkulator", self.feed,
            )
        self.assertTrue(handled)
        self.assertEqual(len(self.engine._capri_command_approval_bridge.started), 1)
        started = self.engine._capri_command_approval_bridge.started[0]
        self.assertEqual(started["request_id"], self.request_id)
        self.assertEqual(started["tool_id"], "agent_desktop_launch")
        self.assertEqual(started["scope"].key, "app:calculator")
        self.assertEqual(self.engine._capri_command_launch_pending[0], self.request_id)
        self.assertIn("Belum ada aplikasi yang dibuka", self.feed.results[-1][1])

    def test_approval_decision_is_deferred_until_owner_is_idle(self):
        with patch.object(launch, "prepare_registered_launch", return_value=self.command):
            launch.begin_chat_launch(self.engine, self.request_id, "Capri, buka kalkulator", self.feed)
        worker = types.SimpleNamespace(is_alive=lambda: True)
        self.engine._worker = worker
        self.assertEqual(
            launch.handle_approval_decision(self.engine, self.decision, self.feed),
            "deferred",
        )
        self.assertEqual(self.engine._capri_command_approval_bridge.decisions, [])
        self.engine._worker = None
        self.engine._phase = types.SimpleNamespace(name="IDLE")
        with patch.object(launch, "dispatch_registered_launch") as dispatch, \
             patch.object(launch, "natural_result", return_value="Kalkulator berhasil dibuka."):
            dispatch.return_value = types.SimpleNamespace(
                status="dispatched", data={"ok": True},
            )
            self.assertEqual(launch.finish_deferred_decision(self.engine), "dispatched")
        dispatch.assert_called_once()
        self.assertIsNone(self.engine._capri_command_launch_pending)
        self.assertEqual(self.feed.results[-1][1], "Kalkulator berhasil dibuka.")

    def test_denial_never_calls_executor(self):
        with patch.object(launch, "prepare_registered_launch", return_value=self.command):
            launch.begin_chat_launch(self.engine, self.request_id, "Capri, buka kalkulator", self.feed)
        self.engine._capri_command_approval_bridge.status = "denied"
        denied = types.SimpleNamespace(
            approval_id=self.decision.approval_id, token=self.decision.token, accepted=False,
        )
        with patch.object(launch, "dispatch_registered_launch") as dispatch:
            self.assertEqual(launch.handle_approval_decision(self.engine, denied, self.feed), "denied")
        dispatch.assert_not_called()
        self.assertIsNone(self.engine._capri_command_launch_pending)

    def test_wrong_approval_id_does_not_consume_pending_request(self):
        with patch.object(launch, "prepare_registered_launch", return_value=self.command):
            launch.begin_chat_launch(self.engine, self.request_id, "Capri, buka kalkulator", self.feed)
        wrong = types.SimpleNamespace(approval_id="capproval-" + "c" * 32)
        self.assertEqual(launch.handle_approval_decision(self.engine, wrong, self.feed), "unavailable")
        self.assertIsNotNone(self.engine._capri_command_launch_pending)
        self.assertEqual(self.engine._capri_command_approval_bridge.decisions, [])

    def test_revoke_cancels_prompt_and_clears_continuation(self):
        with patch.object(launch, "prepare_registered_launch", return_value=self.command):
            launch.begin_chat_launch(self.engine, self.request_id, "Capri, buka kalkulator", self.feed)
        launch.revoke_chat_launch(self.engine)
        self.assertEqual(self.engine._capri_command_approval_bridge.cancelled, [self.request_id])
        self.assertIsNone(self.engine._capri_command_launch_pending)
        self.assertIsNone(self.engine._capri_command_launch_decision_pending)


if __name__ == "__main__":
    unittest.main()
