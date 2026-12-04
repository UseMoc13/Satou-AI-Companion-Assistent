"""Read-only tool catalog transport for avatar text chat."""
import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from satou.desktop_bridge.voice_feed import VisualVoiceFeed, validate_gui_catalog, validate_gui_chat
from satou.tools.registry import SafeToolRegistry
from satou.voice.engine import VoiceEngine, VoicePhase


def packet(text, kind="tools.catalog"):
    return json.dumps({
        "version": 1, "type": kind, "request_id": "chat-a", "payload": {"text": text},
    })


class DesktopToolCatalogTests(unittest.TestCase):
    def test_catalog_transport_accepts_only_the_two_explicit_commands(self):
        for command in ("/tools", "/tools --json"):
            self.assertEqual(validate_gui_catalog(packet(command)), ("chat-a", command))
            self.assertIsNone(validate_gui_chat(packet(command, "chat.submit")))
        for command in ("/tool system_status", "/ask test", "/tools --other", "/tools\n/exit", []):
            self.assertIsNone(validate_gui_catalog(packet(command)))

    def test_reader_dispatches_catalog_to_its_own_callback(self):
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(stdout=BytesIO((packet("/tools") + "\n").encode()))
        feed._on_chat = Mock()
        callback = Mock()
        feed.bind_catalog_callback(callback)
        feed._read_gui_loop()
        callback.assert_called_once_with("chat-a", "/tools")
        feed._on_chat.assert_not_called()

    def test_engine_renders_catalog_without_tool_or_model_execution(self):
        workspace = Path(self.enterContext(TemporaryDirectory()))
        assistant = Mock(settings=SimpleNamespace(workspace=workspace, assistant_enabled=True))
        feed = Mock()
        engine = VoiceEngine(assistant, visual_feed=feed)
        with patch.object(SafeToolRegistry, "execute") as execute:
            engine._handle("gui_catalog", ("chat-a", "/tools --json", feed))
        execute.assert_not_called()
        assistant.reply_stream.assert_not_called()
        self.assertEqual(engine.phase, VoicePhase.IDLE)
        request_id, text = feed.publish_result.call_args.args
        self.assertEqual(request_id, "chat-a")
        self.assertLessEqual(len(text), 4000)
        self.assertEqual([entry["tool_id"] for entry in json.loads(text)],
                         [entry.name for entry in SafeToolRegistry(workspace).list_tools()])
        assistant.settings.assistant_enabled = False
        engine._handle("gui_catalog", ("chat-b", "/tools", feed))
        feed.publish_result.assert_called_with("chat-b", "Mode Assistant nonaktif.", error=True)
