"""Offline tests of the authoritative character switch and transport."""
import io
import json
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.desktop_bridge.voice_feed import (
    VisualVoiceFeed, _VisualQueue, validate_character_request, validate_gui_chat,
)
from satou.settings import Settings
from satou.voice.engine import VoiceEngine, VoicePhase


def request(current="satou", target="capri", ident="switch-test", **extra):
    return json.dumps({"version": 1, "type": "character.switch",
                       "request_id": ident,
                       "payload": {"from_character": current, "target": target, **extra}})


class CharacterProtocolTests(unittest.TestCase):
    def test_valid_request_is_not_chat(self):
        self.assertEqual(validate_character_request(request()), ("switch-test", "satou", "capri"))
        self.assertIsNone(validate_gui_chat(request()))

    def test_invalid_target_or_extra_permission_rejected(self):
        for line in (request(target="../capri"), request(target=[]),
                     request(current="legacy"), request(ident="chat-1"),
                     request(tool="read"), request(target="!cloud"), "x"*513):
            self.assertIsNone(validate_character_request(line))

    def test_reader_separates_switch_from_chat(self):
        chat = json.dumps({"version": 1, "type": "chat.submit", "request_id": "chat-a",
                           "payload": {"text": "Halo"}})
        raw = "\n".join([request(), request(tool="read"), chat, ""])
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(stdout=io.BytesIO(raw.encode()))
        feed._on_chat = Mock()
        feed._on_character = Mock()
        feed._read_gui_loop()
        feed._on_character.assert_called_once_with("switch-test", "satou", "capri")
        feed._on_chat.assert_called_once_with("chat-a", "Halo")

    def test_ack_survives_status_overflow(self):
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(poll=lambda: None)
        feed._sequence = 0
        feed._messages = _VisualQueue(maxsize=16)
        for i in range(30):
            feed.publish("idle")
        self.assertTrue(feed.publish_character_result("switch-test", "capri", True, "Aktif"))
        for i in range(40):
            feed.publish("speaking" if i % 2 == 0 else "idle")
        packets = [json.loads(feed._messages.get_nowait()) for _ in range(feed._messages.qsize())]
        ack = [p for p in packets if p["type"] == "character.result"]
        self.assertEqual(len(ack), 1)
        self.assertEqual(ack[0]["payload"], {"character": "capri", "ok": True, "message": "Aktif"})
        self.assertEqual(packets[-1]["payload"], {"phase": "idle"})
        self.assertLessEqual(len(packets), 16)

    def test_closed_transport_does_not_ack(self):
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = True
        self.assertFalse(feed.publish_character_result("switch-test", "capri", True, "Aktif"))


class LiveCharacterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = configure_character(Settings(
            character_id="", data_dir=Path(self.temp.name), enable_cloud=False,
            conversation_log=False, companion_auto_capture=False,
            companion_memory=False, knowledge_enabled=False, profile=False), "satou")
        self.ai = Assistant(self.settings)
        self.ai.local = Mock()
        self.feed = Mock()
        self.feed.publish_character_result.return_value = True
        self.engine = VoiceEngine(self.ai, visual_feed=self.feed)

    def switch(self, current="satou", target="capri", feed=None):
        return self.engine._handle("character_switch",
                                   ("switch-test", current, target, self.feed if feed is None else feed))

    def test_switch_keeps_providers_stt_and_permissions(self):
        original_local = self.ai.local
        original_cloud = self.ai.cloud
        model = object()
        self.engine._model = model
        self.switch()
        self.assertEqual(self.engine.settings.character_id, "capri")
        self.assertIs(self.engine.settings, self.ai.settings)
        self.assertEqual(self.ai.settings, configure_character(self.settings, "capri"))
        self.assertIs(self.ai.local, original_local)
        self.assertIs(self.ai.cloud, original_cloud)
        self.assertIs(self.engine._model, model)
        self.assertEqual(self.ai.memory.character_id, "capri")
        self.ai.local.preload.assert_not_called()
        self.ai.local.chat.assert_not_called()

    def test_history_resumes_without_cross_character_leak(self):
        self.ai.history = [{"role": "user", "content": "Satou-only"}]
        self.switch()
        self.assertEqual(self.ai.history, [])
        self.ai.history = [{"role": "user", "content": "Capri-only"}]
        self.switch("capri", "satou")
        self.assertEqual(self.ai.history[0]["content"], "Satou-only")
        self.switch()
        self.assertEqual(self.ai.history[0]["content"], "Capri-only")

    def test_identity_updates_direct_and_stream(self):
        self.switch()
        answer, _ = self.ai.reply("Siapa namamu?")
        self.assertEqual(answer, "Namaku Capri.")
        self.assertEqual("".join(self.ai.reply_stream("Who are you?", threading.Event())),
                         "I'm Capri, your desktop AI assistant and companion.")
        self.ai.local.chat.assert_not_called()

    def test_busy_phases_never_switch(self):
        for phase in (VoicePhase.RECORDING, VoicePhase.CONFIRMING,
                      VoicePhase.PROCESSING, VoicePhase.SPEAKING):
            self.engine.phase = phase
            self.switch()
            self.assertEqual(self.engine.settings.character_id, "satou")
            self.assertFalse(self.feed.publish_character_result.call_args.args[2])

    def test_confirmation_and_turn_worker_must_both_be_idle(self):
        for attr in ("_worker", "_confirmation_worker"):
            w = Mock()
            w.is_alive.return_value = True
            setattr(self.engine, attr, w)
            self.switch()
            self.assertEqual(self.engine.settings.character_id, "satou")
            self.assertFalse(self.feed.publish_character_result.call_args.args[2])
            setattr(self.engine, attr, None)

    def test_stale_origin_rejected(self):
        self.switch("capri", "satou")
        self.assertEqual(self.engine.settings.character_id, "satou")
        self.assertEqual(self.feed.publish_character_result.call_args.args[1:3], ("satou", False))

    def test_unbound_feed_cannot_switch(self):
        other = Mock()
        self.switch(feed=other)
        other.publish_character_result.assert_not_called()
        self.feed.publish_character_result.assert_not_called()
        self.assertEqual(self.engine.settings.character_id, "satou")

    def test_failure_to_prepare_leaves_current_state(self):
        with patch.object(self.ai, "prepare_character_switch", side_effect=OSError("no db")):
            self.switch()
        self.assertIs(self.ai.settings, self.settings)
        self.assertIs(self.engine.settings, self.settings)
        self.assertFalse(self.feed.publish_character_result.call_args.args[2])

    def test_failed_ack_enqueue_does_not_commit(self):
        self.feed.publish_character_result.return_value = False
        self.switch()
        self.assertIs(self.engine.settings, self.settings)
        self.assertIs(self.ai.settings, self.settings)
        self.assertEqual(self.ai.memory.character_id, "satou")

    def test_same_character_no_history_reset(self):
        history = [{"role": "user", "content": "keep"}]
        self.ai.history = history
        self.switch("satou", "satou")
        self.assertIs(self.ai.history, history)
        self.assertTrue(self.feed.publish_character_result.call_args.args[2])

    def test_facts_shared_and_separate_after_switch(self):
        self.ai.memory.remember_fact("user", "likes", "Arknights")
        self.ai.memory.remember_fact("assistant", "other", "Satou note")
        self.switch()
        self.assertEqual(self.ai.memory.list_facts("assistant"), [])
        self.assertEqual(self.ai.memory.list_facts("user")[0][3], "Arknights")
        self.ai.memory.remember_fact("assistant", "other", "Capri note")
        self.switch("capri", "satou")
        self.assertEqual(self.ai.memory.list_facts("assistant")[0][3], "Satou note")


if __name__ == "__main__":
    unittest.main()
