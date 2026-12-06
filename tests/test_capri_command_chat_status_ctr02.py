"""CTR-02D3B: trusted chat integration for the bounded status gate."""
import types
import unittest
from unittest.mock import patch

from satou.voice import capri_local_tool_routing_h36c7b as routing


class _Feed:
    _closed = False

    def __init__(self):
        self.backends = []
        self.results = []

    def publish_chat_backend(self, request_id, backend):
        self.backends.append((request_id, backend))
        return True

    def publish_result(self, request_id, message, error=False):
        self.results.append((request_id, message, error))
        return True


class _Engine:
    def __init__(self, feed):
        self.settings = types.SimpleNamespace(character_id="capri")
        self._visual_feed = feed
        self._capri_local_tool_pending = None
        self._ciae_context = None
        self._capri_recent_model_answer = "stale"
        self._capri_guided_speech_pending = "stale"
        self._desktop_groq_turn = "stale"
        self.guided_published = False

    def _publish_guided_options(self, feed=None):
        self.guided_published = True


class CapriCommandChatStatusCtr02Tests(unittest.TestCase):
    def setUp(self):
        self.feed = _Feed()
        self.engine = _Engine(self.feed)
        self.intent = types.SimpleNamespace(tool_id="system_status")
        self.patches = [
            patch.object(routing, "runtime_with_context",
                         return_value=(self.intent, False, False, False)),
            patch.object(routing, "mode", return_value="auto"),
            patch.object(routing, "can_run", return_value=True),
            patch.object(routing, "_available", return_value=True),
            patch.object(routing, "reserve_budget", return_value=True),
            patch("satou.tools.ciae_working_context.current", return_value=None),
            patch("satou.voice.capri_avatar_command_ace01.command_addressed", return_value=True),
        ]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)

    def test_chat_status_routes_through_ctr02d3_adapter_and_returns_local_result(self):
        outcome = types.SimpleNamespace(
            status="dispatched", data={"os": "Windows", "release": "11",
                                       "architecture": "64-bit", "python": "3.12"},
        )
        with patch("satou.tools.capri_command_status_runtime_ctr02.dispatch_status_command",
                   return_value=outcome) as dispatch:
            handled = routing.try_route(
                self.engine, "chat-test-123", "Capri, cek status sistem",
                self.feed, research=False,
            )

        self.assertTrue(handled)
        dispatch.assert_called_once()
        args, kwargs = dispatch.call_args
        self.assertEqual(args[0], "Capri, cek status sistem")
        self.assertEqual(kwargs["source"], "text")
        self.assertEqual(kwargs["request_id"], "chat-test-123")
        self.assertIs(kwargs["settings_provider"](), self.engine.settings)
        self.assertEqual(self.feed.backends, [("chat-test-123", "local")])
        self.assertEqual(len(self.feed.results), 1)
        self.assertFalse(self.feed.results[0][2])
        self.assertIn("Windows 11", self.feed.results[0][1])
        self.assertTrue(self.engine.guided_published)
        self.assertIsNone(self.engine._capri_recent_model_answer)
        self.assertIsNone(self.engine._capri_guided_speech_pending)
        self.assertIsNone(self.engine._desktop_groq_turn)

    def test_denied_status_is_reported_without_falling_through_to_model(self):
        outcome = types.SimpleNamespace(status="denied", data=None)
        with patch("satou.tools.capri_command_status_runtime_ctr02.dispatch_status_command",
                   return_value=outcome) as dispatch:
            handled = routing.try_route(
                self.engine, "chat-test-124", "Capri, cek status sistem",
                self.feed, research=False,
            )

        self.assertTrue(handled)
        dispatch.assert_called_once()
        self.assertEqual(len(self.feed.results), 1)
        self.assertTrue(self.feed.results[0][1].startswith("Izin pemeriksaan status"))
        self.assertFalse(self.feed.results[0][2])

    def test_research_never_enters_command_runtime(self):
        with patch("satou.tools.capri_command_status_runtime_ctr02.dispatch_status_command") as dispatch:
            handled = routing.try_route(
                self.engine, "chat-test-125", "Capri, cek status sistem",
                self.feed, research=True,
            )
        self.assertFalse(handled)
        dispatch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
