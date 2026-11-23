"""Approval and validation for explicit avatar tool menu requests."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from satou.desktop_bridge.voice_feed import validate_gui_chat, validate_gui_tool_run
from satou.tools.registry import SafeToolRegistry
from satou.voice.engine import VoiceEngine


class AvatarToolMenuTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.feed = Mock()
        self.assistant = Mock(settings=SimpleNamespace(workspace=root, assistant_enabled=True))
        self.engine = VoiceEngine(self.assistant, visual_feed=self.feed)

    def test_packet_has_no_approval_field(self):
        body = {"version": 1, "type": "tools.run", "request_id": "chat-tool",
                "payload": {"tool": "system_status", "arguments": {}}}
        self.assertEqual(validate_gui_tool_run(json.dumps(body)), ("chat-tool", "system_status", {}))
        self.assertIsNone(validate_gui_chat(json.dumps(body)))
        body["payload"]["approved"] = True
        self.assertIsNone(validate_gui_tool_run(json.dumps(body)))

    def test_denial_expiry_and_invalid_path_cannot_dispatch(self):
        for response, expired, path in (("TIDAK", False, "sample.txt"),
                                        ("YA", True, "sample.txt"),
                                        ("YA", False, "../sample.txt")):
            with self.subTest(response=response, expired=expired, path=path):
                def terminal(_):
                    if expired:
                        clock.return_value = 91
                    return response

                with (patch("satou.voice.engine.time.monotonic", return_value=0) as clock,
                      patch("builtins.input", side_effect=terminal),
                      patch.object(SafeToolRegistry, "execute") as execute,
                      redirect_stdout(StringIO())):
                    self.engine._handle("gui_tool", ("chat-tool", "read_workspace_file",
                                                      {"path": path}, self.feed, 0))
                execute.assert_not_called()
                self.assertTrue(self.feed.publish_result.call_args.kwargs["error"])

    def test_yes_executes_only_displayed_arguments_without_invoking_model(self):
        arguments = {"path": "sample.txt"}

        def terminal(_):
            arguments["path"] = "other.txt"
            return "YA"

        with (patch("builtins.input", side_effect=terminal),
              patch.object(SafeToolRegistry, "execute", return_value={"content": "mock"}) as execute,
              redirect_stdout(StringIO()) as output):
            self.engine._handle("gui_tool", ("chat-tool", "read_workspace_file", arguments, self.feed, monotonic()))
        self.assertIn('"path": "sample.txt"', output.getvalue())
        execute.assert_called_once_with("read_workspace_file", {"path": "sample.txt"})
        self.assistant.reply_stream.assert_not_called()
        self.assertEqual(json.loads(self.feed.publish_result.call_args.args[1]), {"content": "mock"})

    def test_assistant_off_and_unbound_feed_do_not_prompt(self):
        self.assistant.settings.assistant_enabled = False
        with patch("builtins.input") as terminal:
            self.engine._handle("gui_tool", ("chat-a", "system_status", {}, self.feed, monotonic()))
            self.assistant.settings.assistant_enabled = True
            self.engine._handle("gui_tool", ("chat-b", "system_status", {}, Mock(), monotonic()))
            self.engine._handle("gui_tool", ("chat-c", "system_status", {}, self.feed, monotonic() - 91))
        terminal.assert_not_called()
        self.assertEqual([call.args[0] for call in self.feed.publish_result.call_args_list], ["chat-a", "chat-c"])
