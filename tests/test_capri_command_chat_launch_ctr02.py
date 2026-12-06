"""CTR-02E: chat launch uses saved Settings grant without an approval dialog."""
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from satou.voice import capri_command_launch_chat_ctr02 as launch


class Feed:
    def __init__(self, root):
        self.project_root = root
        self.results = []

    def publish_chat_backend(self, request_id, backend):
        return True

    def publish_result(self, request_id, message, error=False):
        self.results.append((request_id, message, error))
        return True


class Memory:
    def __init__(self):
        self.audit = []

    def audit_tool(self, tool, status):
        self.audit.append((tool, status))


class Engine:
    def __init__(self, feed):
        self.settings = types.SimpleNamespace(character_id="capri", assistant_enabled=True)
        self._visual_feed = feed
        self._capri_command_approval_bridge = None
        self._capri_command_launch_pending = None
        self._capri_command_launch_decision_pending = None
        self.assistant = types.SimpleNamespace(memory=Memory())


class CapriCommandLaunchChatCtr02Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.feed = Feed(Path(self.temp.name))
        self.engine = Engine(self.feed)
        self.request_id = "chat-launch-123"
        self.command = types.SimpleNamespace(
            scope=types.SimpleNamespace(kind="registered_app", key="app:calculator", validated=True),
            app_name="calculator",
            intent=types.SimpleNamespace(tool_id="agent_desktop_launch"),
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_saved_grant_dispatches_without_opening_approval_bridge(self):
        outcome = types.SimpleNamespace(status="dispatched", data={"ok": True})
        with patch.object(launch, "prepare_registered_launch", return_value=self.command), \
             patch.object(launch, "dispatch_registered_launch", return_value=outcome) as dispatch, \
             patch.object(launch, "natural_result", return_value="Kalkulator berhasil dibuka."), \
             patch("satou.settings.ROOT", self.temp.name):
            self.assertTrue(launch.begin_chat_launch(
                self.engine, self.request_id, "Capri, buka kalkulator", self.feed,
            ))
        dispatch.assert_called_once()
        self.assertIsNone(self.engine._capri_command_approval_bridge)
        self.assertEqual(self.feed.results[-1][1], "Kalkulator berhasil dibuka.")
        self.assertFalse(self.feed.results[-1][2])

    def test_missing_grant_reports_settings_guidance_and_never_claims_success(self):
        outcome = types.SimpleNamespace(status="denied", data=None)
        with patch.object(launch, "prepare_registered_launch", return_value=self.command), \
             patch.object(launch, "dispatch_registered_launch", return_value=outcome), \
             patch("satou.settings.ROOT", self.temp.name):
            launch.begin_chat_launch(
                self.engine, self.request_id, "Capri, buka kalkulator", self.feed,
            )
        self.assertIn("Settings", self.feed.results[-1][1])
        self.assertTrue(self.feed.results[-1][2])

    def test_non_capri_session_is_rejected(self):
        self.engine.settings.character_id = "other"
        with patch.object(launch, "prepare_registered_launch") as prepare:
            launch.begin_chat_launch(
                self.engine, self.request_id, "Capri, buka kalkulator", self.feed,
            )
        prepare.assert_not_called()
        self.assertTrue(self.feed.results[-1][2])

    def test_untrusted_or_compound_target_is_rejected(self):
        with patch.object(launch, "prepare_registered_launch", return_value=None), \
             patch.object(launch, "dispatch_registered_launch") as dispatch:
            launch.begin_chat_launch(
                self.engine, self.request_id, "Capri, buka kalkulator lalu paint", self.feed,
            )
        dispatch.assert_not_called()
        self.assertTrue(self.feed.results[-1][2])


if __name__ == "__main__":
    unittest.main()
