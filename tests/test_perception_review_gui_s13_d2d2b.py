"""D2D2B: GUI can review/dismiss only a current provisional impression.

No AI providers or Windows UI; all memory stores are isolated in tempdirs.
"""
import io
import json
from dataclasses import replace
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import tempfile
import unittest

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.desktop_bridge.voice_feed import VisualVoiceFeed, _VisualQueue
from satou.memory.perception_gui import (
    validate_perception_request, validate_perception_payload,
)
from satou.memory.perception_ledger import PerceptionLedger
from satou.memory.perception_signals import PerceptionSignals
from satou.settings import Settings
from satou.voice.engine import VoiceEngine, VoicePhase


def wire(action="list", character="satou", **extras):
    return json.dumps({
        "version": 1, "type": "perception.request",
        "request_id": "perception-test",
        "payload": {"character": character, "action": action, **extras},
    }, ensure_ascii=False)


class ProtocolTests(unittest.TestCase):
    def test_valid_list_and_snapshot_dismiss(self):
        self.assertEqual(validate_perception_request(wire()), (
            "perception-test", {"character": "satou", "action": "list"}))
        actual = validate_perception_request(wire("dismiss",
            perception_id="busy_recently", expected_last_day="2026-11-22",
            expected_mentions=2))
        self.assertEqual(actual[1]["perception_id"], "busy_recently")

    def test_rejects_mutations_without_user_snapshot(self):
        cases = (
            wire("dismiss"),
            wire("dismiss", perception_id="busy_recently"),
            wire("dismiss", perception_id="busy_recently", expected_last_day="2026-11-22"),
            wire("dismiss", perception_id="busy_recently", expected_last_day="2026-11-22",
                 expected_mentions=True),
            wire("dismiss", perception_id="busy_recently", expected_last_day="2026-11-22",
                 expected_mentions=13),
            wire("dismiss", perception_id="private_health", expected_last_day="2026-11-22",
                 expected_mentions=1),
            wire("dismiss", perception_id="busy_recently", expected_last_day="../secret",
                 expected_mentions=1),
            wire("clear"),
            wire("approve"),
            wire("list", extra="danger"),
            wire("list", "other"),
            wire("list").replace('"version": 1', '"version": true'),
            wire("list").replace("perception-test", "suggestions-test"),
            wire("list").replace("perception.request", "chat.submit"),
            wire("list").replace('"action": "list"', '"action": "list", "action": "dismiss"'),
            wire("list").replace('"character": "satou"',
                                 '"character": "satou", "character": "capri"'),
            "not-json",
            " " * 2049,
        )
        for item in cases:
            with self.subTest(item=item[:90]):
                self.assertIsNone(validate_perception_request(item))

    def test_payload_fail_closed(self):
        for item in (None, [], {"character": "satou", "action": True},
                     {"character": [], "action": "list"},
                     {"character": "satou", "action": []},
                     {"character": "satou", "action": {}},
                     {"character": "capri", "action": "list", "profile": "private"}):
            self.assertIsNone(validate_perception_payload(item))


class PerceptionReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.config = configure_character(Settings(
            data_dir=self.root, enable_cloud=False,
            topic_tracking_enabled=True, perception_enabled=True,
            memory_suggest_enabled=False,
            memory_conversational_enabled=False,
            companion_auto_capture=False, companion_memory=False,
            conversation_log=False, knowledge_enabled=False, profile=False,
        ), "satou")
        self.ai = Assistant(self.config)
        self.ai.local = Mock()
        self.ai.local.chat.return_value = "Oke."

    def action(self, command="list", **extra):
        return self.ai.manage_perception_review_gui(
            {"character": "satou", "action": command, **extra})

    def create(self):
        answer, backend = self.ai.reply("Aku sedang mengerjakan proyek Python untuk kuliah.")
        self.assertEqual(backend, "chat")
        return self.action()["items"]

    def test_list_is_nonmutating_and_never_promotes_hypothesis(self):
        self.assertEqual(self.action()["items"], [])
        self.assertFalse((self.root / "perception_ledger.db").exists())
        a = self.create()
        self.assertEqual({x["id"] for x in a}, {"project_in_progress", "academic_project"})
        self.assertFalse(any(x["confirmed_fact"] for x in a))
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])
        self.assertEqual(self.ai.memory.list_facts("user"), [])

    def test_snapshot_dismiss_updates_only_selected_hypothesis(self):
        records = self.create()
        chosen = next(x for x in records if x["id"] == "project_in_progress")
        refreshed = self.action("dismiss", perception_id=chosen["id"],
                                expected_last_day=chosen["last_day"],
                                expected_mentions=chosen["mentions"])
        self.assertEqual({x["id"] for x in refreshed["items"]}, {"academic_project"})
        self.assertEqual(self.ai._structured_store.list_entries("shared", "satou"), [])

    def test_stale_snapshot_dismiss_is_denied_without_changes(self):
        records = self.create()
        chosen = next(x for x in records if x["id"] == "project_in_progress")
        self.ai.reply("Aku lagi mengerjakan proyek.")
        with self.assertRaisesRegex(ValueError, "muat ulang"):
            self.action("dismiss", perception_id=chosen["id"],
                        expected_last_day=chosen["last_day"],
                        expected_mentions=chosen["mentions"])
        self.assertIn("project_in_progress", {x["id"] for x in self.action()["items"]})

    def test_forged_and_wrong_character_requests_fail(self):
        self.create()
        with self.assertRaises(ValueError):
            self.ai.manage_perception_review_gui({"character": "capri", "action": "list"})
        with self.assertRaises(ValueError):
            self.action("approve")
        with self.assertRaises(ValueError):
            self.action("dismiss", perception_id="busy_recently",
                        expected_last_day="2026-11-22", expected_mentions=True)
        self.assertEqual(len(self.action()["items"]), 2)

    def test_existing_hypotheses_still_reviewable_after_optout(self):
        self.create()
        self.ai.settings = replace(self.ai.settings, perception_enabled=False,
                                   topic_tracking_enabled=False)
        self.assertFalse(self.action()["enabled"])
        self.assertEqual(len(self.action()["items"]), 2)
        first = self.action()["items"][0]
        self.action("dismiss", perception_id=first["id"],
                    expected_last_day=first["last_day"],
                    expected_mentions=first["mentions"])
        self.assertEqual(len(self.action()["items"]), 1)

    def test_no_db_creation_from_readonly_gui(self):
        data = self.action()
        self.assertEqual(data["items"], [])
        self.assertFalse((self.root / "perception_ledger.db").exists())

    def test_idle_gate_and_unbound_feed_refuses_writes(self):
        records = self.create()
        chosen = records[0]
        data = {"character": "satou", "action": "dismiss",
                "perception_id": chosen["id"],
                "expected_last_day": chosen["last_day"],
                "expected_mentions": chosen["mentions"]}
        feed = Mock()
        engine = VoiceEngine(self.ai, visual_feed=feed)
        engine.phase = VoicePhase.SPEAKING
        engine._handle("perception_request", ("perception-test", data, feed))
        self.assertFalse(feed.publish_perception_result.call_args.args[2])
        self.assertEqual(len(self.action()["items"]), 2)
        engine.phase = VoicePhase.IDLE
        other = Mock()
        engine._handle("perception_request", ("perception-test", data, other))
        other.publish_perception_result.assert_not_called()
        engine._handle("perception_request", ("perception-test", data, feed))
        self.assertTrue(feed.publish_perception_result.call_args.args[2])
        self.assertEqual(len(self.action()["items"]), 1)

    def test_bridge_result_is_valid_bounded_local_message(self):
        self.create()
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(poll=lambda: None)
        feed._messages = _VisualQueue(maxsize=16)
        feed._sequence = 0
        data = self.action()
        self.assertTrue(feed.publish_perception_result(
            "perception-test", "satou", True, "OK", data))
        for _ in range(16):
            feed.publish("idle")
        packets = [json.loads(feed._messages.get_nowait())
                   for _ in range(feed._messages.qsize())]
        self.assertEqual(sum(x["type"] == "perception.result" for x in packets), 1)

    def test_bridge_accepts_only_valid_packets(self):
        good = wire()
        bad = wire("dismiss", perception_id="fake",
                   expected_last_day="2026-11-22", expected_mentions=1)
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(
            stdout=io.BytesIO((bad+"\n"+good+"\n").encode()))
        feed._on_perception = Mock()
        feed._on_chat = Mock()
        feed._on_character = None
        feed._read_gui_loop()
        feed._on_perception.assert_called_once_with(
            "perception-test", {"character": "satou", "action": "list"})
        feed._on_chat.assert_not_called()

    def test_snapshot_is_optimistically_locked_in_one_transaction(self):
        ledger = PerceptionLedger(self.root / "direct-ledger.db")
        ledger.observe(PerceptionSignals(("busy_recently",)), today=date(2026, 11, 20))
        self.assertFalse(ledger.dismiss_if_current(
            "busy_recently", "2026-11-20", 2, today=date(2026, 11, 20)))
        self.assertTrue(ledger.dismiss_if_current(
            "busy_recently", "2026-11-20", 1, today=date(2026, 11, 20)))
        self.assertFalse(ledger.dismiss_if_current(
            "busy_recently", "2026-11-20", 1, today=date(2026, 11, 20)))


if __name__ == "__main__":
    unittest.main()
