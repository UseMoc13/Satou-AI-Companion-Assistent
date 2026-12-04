"""One-shot avatar tool approvals, independently of terminal and model chat."""
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from satou.desktop_bridge.voice_feed import (
    VisualVoiceFeed, validate_gui_chat, validate_gui_tool_decision, validate_gui_tool_prepare,
)
from satou.tools.registry import SafeToolRegistry
from satou.voice.engine import VoiceEngine


def packet(kind, data):
    return json.dumps({"version": 1, "type": kind, "request_id": "chat-tool", "payload": data})


class AvatarToolMenuTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.feed = Mock()
        self.assistant = Mock(settings=SimpleNamespace(workspace=root, assistant_enabled=True))
        self.engine = VoiceEngine(self.assistant, visual_feed=self.feed)

    def prepare(self, arguments, requested_at=None):
        self.engine._handle("gui_tool_prepare", ("chat-tool", "read_workspace_file", arguments, self.feed,
                                                 monotonic() if requested_at is None else requested_at))

    def decide(self, token, accepted=True):
        self.engine._handle("gui_tool_decision", ("chat-tool", token, accepted, self.feed))

    def test_prepare_and_decision_use_separate_closed_packets(self):
        prepare = {"tool": "system_status", "arguments": {}}
        decision = {"token": "a" * 32, "accepted": True}
        self.assertEqual(validate_gui_tool_prepare(packet("tools.prepare", prepare)),
                         ("chat-tool", "system_status", {}))
        self.assertEqual(validate_gui_tool_decision(packet("tools.decision", decision)),
                         ("chat-tool", "a" * 32, True))
        self.assertIsNone(validate_gui_tool_prepare(packet("tools.prepare", {**prepare, "accepted": True})))
        self.assertIsNone(validate_gui_tool_decision(packet("tools.decision", {**decision, "arguments": {}})))
        self.assertIsNone(validate_gui_chat(packet("tools.decision", decision)))

    def test_bridge_routes_both_requests_to_distinct_callbacks(self):
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        text = "\n".join([
            packet("tools.prepare", {"tool": "system_status", "arguments": {}}),
            packet("tools.decision", {"token": "a" * 32, "accepted": False}),
        ]) + "\n"
        feed._process = SimpleNamespace(stdout=BytesIO(text.encode()))
        feed._on_chat = Mock()
        prepare, decide = Mock(), Mock()
        feed.bind_tool_callback(prepare)
        feed.bind_tool_decision_callback(decide)
        feed._read_gui_loop()
        prepare.assert_called_once_with("chat-tool", "system_status", {})
        decide.assert_called_once_with("chat-tool", "a" * 32, False)
        feed._on_chat.assert_not_called()

    def test_only_matching_preview_executes_once_with_snapshot(self):
        arguments = {"path": "sample.txt"}
        with (patch("builtins.input") as terminal,
              patch.object(SafeToolRegistry, "execute", return_value={"content": "mock"}) as execute):
            self.prepare(arguments)
            _, token, tool, shown_args = self.feed.publish_tool_preview.call_args.args
            self.assertEqual((tool, shown_args), ("read_workspace_file", {"path": "sample.txt"}))
            arguments["path"] = "other.txt"
            self.decide("f" * 32)
            execute.assert_not_called()
            self.decide(token)
            self.decide(token)
        execute.assert_called_once_with("read_workspace_file", {"path": "sample.txt"})
        terminal.assert_not_called()
        self.assistant.reply_stream.assert_not_called()
        self.assertEqual(json.loads(self.feed.publish_result.call_args.args[1]), {"content": "mock"})

    def test_deny_expiry_and_disabled_mode_cannot_dispatch(self):
        for scenario in ("denial", "expired", "new_turn", "assistant_off"):
            with self.subTest(scenario=scenario):
                self.assistant.settings.assistant_enabled = True
                with (patch("satou.voice.engine.time.monotonic", return_value=0) as clock,
                      patch.object(SafeToolRegistry, "execute") as execute):
                    self.prepare({"path": "sample.txt"}, requested_at=0)
                    token = self.feed.publish_tool_preview.call_args.args[1]
                    if scenario == "expired":
                        clock.return_value = 91
                    if scenario == "assistant_off":
                        self.assistant.settings.assistant_enabled = False
                    if scenario == "new_turn":
                        from threading import Event
                        self.engine._cancel = Event()
                    self.decide(token, accepted=scenario != "denial")
                execute.assert_not_called()
                self.assertTrue(self.feed.publish_result.call_args.kwargs["error"])

    def test_invalid_path_cannot_get_preview(self):
        self.prepare({"path": "../sample.txt"})
        self.feed.publish_tool_preview.assert_not_called()
        self.feed.publish_result.assert_called_once_with("chat-tool", "Tool atau parameter tidak valid.", error=True)

    def test_workspace_file_read_and_missing_file_each_return_a_final_result(self):
        (self.assistant.settings.workspace / "sample.txt").write_text("contoh", encoding="utf-8")
        self.prepare({"path": "sample.txt"})
        self.decide(self.feed.publish_tool_preview.call_args.args[1])
        self.assertEqual(json.loads(self.feed.publish_result.call_args.args[1]),
                         {"path": "sample.txt", "content": "contoh"})
        self.prepare({"path": "missing.txt"})
        self.decide(self.feed.publish_tool_preview.call_args.args[1])
        self.assertTrue(self.feed.publish_result.call_args.kwargs["error"])
