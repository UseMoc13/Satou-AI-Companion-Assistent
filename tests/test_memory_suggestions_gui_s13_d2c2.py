"""S13-D2C2 GUI review is opt-in, idle-only and snapshot-confirmed.

Pure mocked tests: no Gemini, Ollama, GUI process, files outside temp, or paid calls.
"""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import io
import json
import tempfile
import unittest

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.desktop_bridge.voice_feed import VisualVoiceFeed, _VisualQueue
from satou.memory.suggestions_gui import (
    validate_suggestions_request, validate_suggestions_payload,
)
from satou.voice.engine import VoiceEngine, VoicePhase
from satou.settings import Settings


def wire(action="list", character="satou", **extra):
    return json.dumps({
        "version": 1, "type": "suggestions.request",
        "request_id": "suggestions-test", "payload": {
            "character": character, "action": action, **extra,
        },
    }, ensure_ascii=False)


class GuiProtocolTests(unittest.TestCase):
    def test_valid_list(self):
        ident, payload = validate_suggestions_request(wire())
        self.assertEqual(ident, "suggestions-test")
        self.assertEqual(payload, {"character": "satou", "action": "list"})

    def test_valid_review_requires_exact_snapshot(self):
        packet = wire("approve", "capri", suggestion_id=5,
                      expected_content="Suka bermain Arknights.")
        self.assertEqual(validate_suggestions_request(packet)[1]["suggestion_id"], 5)

    def test_invalid_structure_fails_closed(self):
        cases = [
            wire("approve", suggestion_id=1),
            wire("dismiss", suggestion_id=True, expected_content="Suka Python."),
            wire("dismiss", suggestion_id=0, expected_content="Suka Python."),
            wire("dismiss", suggestion_id="1", expected_content="Suka Python."),
            wire("approve", suggestion_id=1, expected_content=""),
            wire("approve", suggestion_id=1, expected_content="OK\nBAD"),
            wire("approve", suggestion_id=1, expected_content="x"*281),
            wire("list", suggestion_id=1, expected_content="Suka Python."),
            wire("delete", suggestion_id=1, expected_content="Suka Python."),
            wire("list", "../capri"),
            wire("list", "other"),
            wire("list", []),
            wire("list", {"id": "satou"}),
            wire("list", extra="tamper"),
            wire("list").replace('"action": "list"', '"action": "list", "action": "approve"'),
            wire("list").replace('"character": "satou"', '"character": "satou", "character": "capri"'),
            wire("list").replace("suggestions.request", "chat.submit"),
            wire("list").replace("suggestions-test", "memory-test"),
            wire("list").replace('"version": 1', '"version": true'),
            "invalid-json",
            " " * 4097,
        ]
        for case in cases:
            with self.subTest(case=case[:90]):
                self.assertIsNone(validate_suggestions_request(case))

    def test_payload_validator_never_accepts_ambiguous_types(self):
        self.assertIsNone(validate_suggestions_payload(None))
        self.assertIsNone(validate_suggestions_payload({"character": [], "action": "list"}))
        self.assertIsNone(validate_suggestions_payload({"character": "satou", "action": []}))
        self.assertIsNone(validate_suggestions_payload({"character": "satou", "action": "approve",
            "suggestion_id": 1, "expected_content": "Good", "admin": True}))


class GuiReviewIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings = configure_character(Settings(
            data_dir=Path(self.tmp.name), enable_cloud=False,
            memory_suggest_enabled=True, companion_memory=False,
            companion_auto_capture=False, conversation_log=False,
            knowledge_enabled=False, profile=False), "satou")
        self.ai = Assistant(self.settings)
        self.store = self.ai._memory_suggestions()
        self.first_id = self.store.enqueue("satou", "Aku suka bermain Arknights.")
        self.assertIsNotNone(self.first_id)

    def action(self, kind, **extra):
        return self.ai.manage_memory_suggestions_gui({
            "character": "satou", "action": kind, **extra
        })

    def test_list_is_readonly(self):
        result = self.action("list")
        self.assertEqual(result["enabled"], True)
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["source_character"], "satou")
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])

    def test_approval_saves_once_and_refreshes_queue(self):
        entry = self.action("list")["items"][0]
        result = self.action("approve", suggestion_id=entry["id"],
                             expected_content=entry["content"])
        self.assertEqual(result["items"], [])
        curated = self.ai._structured_store.list_entries("shared", "capri")
        self.assertEqual(curated[0]["content"], "Suka bermain Arknights.")
        with self.assertRaisesRegex(ValueError, "reload"):
            self.action("approve", suggestion_id=entry["id"],
                        expected_content=entry["content"])

    def test_dismissal_is_not_reproposed(self):
        entry = self.action("list")["items"][0]
        self.action("dismiss", suggestion_id=entry["id"], expected_content=entry["content"])
        self.assertEqual(self.action("list")["items"], [])
        self.assertIsNone(self.store.enqueue("capri", "Aku suka bermain Arknights."))
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])

    def test_snapshot_mismatch_keeps_both_stores_unchanged(self):
        entry = self.action("list")["items"][0]
        with self.assertRaisesRegex(ValueError, "reload"):
            self.action("approve", suggestion_id=entry["id"], expected_content="Different content")
        self.assertEqual(len(self.action("list")["items"]), 1)
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])

    def test_other_game_is_not_a_conflict_in_gui_review(self):
        self.ai._structured_store.add("shared", "satou", "preference", "Game",
                                      "Suka bermain Hollow Knight.")
        entry = self.action("list")["items"][0]
        self.action("approve", suggestion_id=entry["id"],
                    expected_content=entry["content"])
        entries = self.ai._structured_store.list_entries("shared", "satou")
        self.assertEqual(len(entries), 2)
        self.assertEqual(self.action("list")["items"], [])

    def test_gui_still_blocks_exact_duplicate_game(self):
        self.ai._structured_store.add("shared", "satou", "preference", "Game",
                                      "Suka bermain Arknights.")
        entry = self.action("list")["items"][0]
        with self.assertRaisesRegex(ValueError, "matching or conflicting"):
            self.action("approve", suggestion_id=entry["id"],
                        expected_content=entry["content"])
        self.assertEqual(len(self.action("list")["items"]), 1)

    def test_wrong_character_does_not_mutate(self):
        entry = self.action("list")["items"][0]
        with self.assertRaisesRegex(ValueError, "Karakter aktif"):
            self.ai.manage_memory_suggestions_gui({
                "character": "capri", "action": "approve",
                "suggestion_id": entry["id"], "expected_content": entry["content"]})
        self.assertEqual(len(self.action("list")["items"]), 1)

    def test_disabled_mode_rejects_reviews_and_lists(self):
        self.ai.settings = replace(self.ai.settings, memory_suggest_enabled=False)
        with self.assertRaisesRegex(ValueError, "nonaktif"):
            self.action("list")

    def test_only_valid_protocol_actions_allowed(self):
        with self.assertRaisesRegex(ValueError, "tidak valid"):
            self.ai.manage_memory_suggestions_gui({
                "character": "satou", "action": "approve",
                "suggestion_id": True, "expected_content": "Suka bermain Arknights."})
        self.assertEqual(len(self.action("list")["items"]), 1)

    def test_busy_and_unbound_runtime_rejected(self):
        feed = Mock()
        engine = VoiceEngine(self.ai, visual_feed=feed)
        entry = self.action("list")["items"][0]
        request = {"character": "satou", "action": "approve",
                   "suggestion_id": entry["id"], "expected_content": entry["content"]}
        engine.phase = VoicePhase.SPEAKING
        engine._handle("suggestions_request", ("suggestions-test", request, feed))
        self.assertFalse(feed.publish_suggestions_result.call_args.args[2])
        self.assertEqual(len(self.action("list")["items"]), 1)
        other = Mock()
        engine.phase = VoicePhase.IDLE
        engine._handle("suggestions_request", ("suggestions-test", request, other))
        other.publish_suggestions_result.assert_not_called()
        engine._handle("suggestions_request", ("suggestions-test", request, feed))
        self.assertTrue(feed.publish_suggestions_result.call_args.args[2])
        self.assertEqual(self.action("list")["items"], [])

    def test_bridge_ack_survives_status_pressure(self):
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(poll=lambda: None)
        feed._messages = _VisualQueue(maxsize=16)
        feed._sequence = 0
        profile = self.action("list")
        self.assertTrue(feed.publish_suggestions_result(
            "suggestions-test", "satou", True, "Ok", profile))
        for _ in range(32):
            feed.publish("idle")
        packets = [json.loads(feed._messages.get_nowait())
                   for _ in range(feed._messages.qsize())]
        self.assertEqual(sum(x["type"] == "suggestions.result" for x in packets), 1)

    def test_bridge_dispatch_only_valid_suggestions(self):
        good = wire()
        bad = wire("approve", suggestion_id="1", expected_content="X")
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(
            stdout=io.BytesIO((bad+"\n"+good+"\n").encode()))
        feed._on_suggestions = Mock()
        feed._on_chat = Mock()
        feed._on_character = None
        feed._read_gui_loop()
        feed._on_suggestions.assert_called_once_with(
            "suggestions-test", {"character": "satou", "action": "list"})
        feed._on_chat.assert_not_called()


if __name__ == "__main__":
    unittest.main()
