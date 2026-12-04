"""S15-C6.5: Capri Mic uses the existing F9 voice state machine.

All tests are offline. No OS keys, audio hardware, cloud calls, or real GUI.
"""
from __future__ import annotations

import io
import json
import queue
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.desktop_bridge.voice_feed import (
    VisualVoiceFeed, _VisualQueue, validate_gui_voice_control, validate_gui_chat,
)
from satou.voice.engine import VoiceEngine, VoicePhase


def voice_packet(*, ident="mic-test1", action="toggle", character="capri"):
    return json.dumps({
        "version": 1, "type": "voice.control", "request_id": ident,
        "payload": {"action": action, "character": character},
    }, separators=(",", ":"))


class MicValidationTests(unittest.TestCase):
    def test_only_explicit_capri_toggle_is_allowed(self):
        self.assertEqual(validate_gui_voice_control(voice_packet()),
                         ("mic-test1", "toggle"))
        bad = [
            voice_packet(ident="chat-test"),
            voice_packet(ident="../unsafe"),
            voice_packet(action="execute"),
            voice_packet(action="approve"),
            voice_packet(action="record"),
            voice_packet(character="satou"),
            voice_packet(character=""),
            voice_packet() + "\n" + voice_packet(),
            "{}",
            "{bad",
            "X" * 600,
        ]
        for data in bad:
            with self.subTest(data=data[:70]):
                self.assertIsNone(validate_gui_voice_control(data))
        for modifier in (
            lambda x: x.update(version=True),
            lambda x: x.update(version=2),
            lambda x: x.update(type="tools.decision"),
            lambda x: x.update(extra="unsafe"),
            lambda x: x["payload"].update(tool="read_file"),
            lambda x: x["payload"].update(action="toggle\nnext"),
        ):
            data = json.loads(voice_packet())
            modifier(data)
            self.assertIsNone(validate_gui_voice_control(json.dumps(data)))
        self.assertIsNone(validate_gui_chat(voice_packet()))

    def test_reader_queues_one_valid_request_without_touching_mic(self):
        seen = []
        raw = (
            voice_packet() + "\n" +
            voice_packet(action="tool.execute") + "\n" +
            voice_packet(ident="mic-next") + "\n"
        ).encode("utf-8")
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._process = SimpleNamespace(stdout=io.BytesIO(raw), poll=lambda: None)
        feed._closed = False
        feed._on_voice_control = lambda *args: seen.append(args)
        feed._on_chat = None
        feed._read_gui_loop()
        self.assertEqual(seen, [("mic-test1", "toggle"),
                                ("mic-next", "toggle")])

    def test_ready_and_mic_ack_survive_status_queue_pressure(self):
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._sequence = 0
        feed._messages = _VisualQueue(maxsize=3)
        feed._process = SimpleNamespace(poll=lambda: None)
        feed.publish_voice_ready()
        feed.publish_voice_control_result("mic-1", True, "recording", "started")
        feed.publish("idle")
        feed.publish("recording")
        rows = [json.loads(feed._messages.get_nowait()) for _ in range(3)]
        self.assertEqual([row["type"] for row in rows],
                         ["voice.ready", "voice.control.result", "voice.phase"])
        self.assertEqual(rows[-1]["payload"]["phase"], "recording")

    def test_results_are_bounded_and_never_contain_audio_or_text(self):
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._messages = queue.Queue(maxsize=16)
        feed._process = SimpleNamespace(poll=lambda: None)
        feed.publish_voice_ready()
        feed.publish_voice_control_result("mic-1", True, "recording", "started")
        feed.publish_voice_control_result("mic-2", False, "idle", "busy")
        feed.publish_voice_control_result("../unsafe", True, "recording", "started")
        feed.publish_voice_control_result("mic-3", True, "tool.execute", "started")
        packets = [json.loads(feed._messages.get_nowait()) for _ in range(3)]
        self.assertEqual([r["type"] for r in packets],
                         ["voice.ready", "voice.control.result", "voice.control.result"])
        self.assertEqual(packets[0]["payload"], {"ready": True})
        self.assertEqual(packets[1]["payload"],
                         {"ok": True, "phase": "recording", "reason": "started"})
        self.assertTrue(feed._messages.empty())
        self.assertNotIn("transcript", json.dumps(packets))
        self.assertNotIn("tool", json.dumps(packets))


class FakeFeed:
    def __init__(self):
        self.results = []

    def publish_voice_control_result(self, *args):
        self.results.append(args)


class MicVoiceOwnerTests(unittest.TestCase):
    def make_engine(self, *, character="capri", ready=True):
        feed = FakeFeed()
        assistant = SimpleNamespace(settings=SimpleNamespace(
            character_id=character, profile=False))
        voice = VoiceEngine(assistant, visual_feed=feed)
        voice._voice_ready = ready
        return voice, feed

    def test_click_routes_through_single_f9_start_stop_handlers(self):
        voice, feed = self.make_engine()
        def start():
            voice.phase = VoicePhase.RECORDING
        def stop(*, discard):
            self.assertFalse(discard)
            voice.phase = VoicePhase.PROCESSING
        with patch.object(voice, "_start_recording", side_effect=start) as starts, \
             patch.object(voice, "_stop_recording", side_effect=stop) as stops:
            self.assertTrue(voice._handle("gui_voice_control",
                                          ("mic-1", "toggle", feed)))
            starts.assert_called_once_with()
            self.assertEqual(voice.phase, VoicePhase.RECORDING)
            self.assertEqual(feed.results[-1],
                             ("mic-1", True, "recording", "started"))
            self.assertTrue(voice._handle("gui_voice_control",
                                          ("mic-2", "toggle", feed)))
            stops.assert_called_once_with(discard=False)
            self.assertEqual(voice.phase, VoicePhase.PROCESSING)
            self.assertEqual(feed.results[-1],
                             ("mic-2", True, "processing", "stopped"))

    def test_same_request_id_cannot_toggle_recorder_twice(self):
        voice, feed = self.make_engine()
        def start():
            voice.phase = VoicePhase.RECORDING
        with patch.object(voice, "_start_recording", side_effect=start) as starts, \
             patch.object(voice, "_stop_recording") as stops:
            voice._handle("gui_voice_control", ("mic-once", "toggle", feed))
            voice._handle("gui_voice_control", ("mic-once", "toggle", feed))
            starts.assert_called_once()
            stops.assert_not_called()
        self.assertEqual(feed.results, [
            ("mic-once", True, "recording", "started"),
            ("mic-once", False, "recording", "busy"),
        ])

    def test_fail_closed_on_busy_character_and_unready(self):
        for phase in (VoicePhase.PROCESSING, VoicePhase.SPEAKING,
                      VoicePhase.CONFIRMING):
            voice, feed = self.make_engine()
            voice.phase = phase
            with patch.object(voice, "_start_recording") as start:
                voice._handle("gui_voice_control", ("mic-test", "toggle", feed))
                start.assert_not_called()
            self.assertEqual(feed.results[-1],
                             ("mic-test", False, phase.value, "busy"))
        for kwargs in ({"character": "satou"}, {"ready": False}):
            voice, feed = self.make_engine(**kwargs)
            with patch.object(voice, "_start_recording") as start:
                voice._handle("gui_voice_control", ("mic-test", "toggle", feed))
                start.assert_not_called()
            self.assertEqual(feed.results[-1][-1], "busy")
        voice, feed = self.make_engine()
        voice._pending_transcript = "Unconfirmed audio content"
        voice._handle("gui_voice_control", ("mic-test", "toggle", feed))
        self.assertEqual(feed.results[-1][-1], "busy")
        voice, feed = self.make_engine()
        voice._terminal_editing = True
        voice._handle("gui_voice_control", ("mic-test", "toggle", feed))
        self.assertEqual(feed.results[-1][-1], "busy")
        voice, feed = self.make_engine()
        voice._worker = SimpleNamespace(is_alive=lambda: True)
        voice._handle("gui_voice_control", ("mic-test", "toggle", feed))
        self.assertEqual(feed.results[-1][-1], "busy")

    def test_wrong_feed_and_malformed_id_never_start(self):
        voice, feed = self.make_engine()
        with patch.object(voice, "_start_recording") as start:
            for ident, target in (
                ("mic-test", FakeFeed()), ("../bad", feed),
                ("chat-test", feed)
            ):
                voice._handle("gui_voice_control", (ident, "toggle", target))
            start.assert_not_called()
        self.assertEqual(feed.results, [])

    def test_microphone_error_is_handled_without_claiming_recording(self):
        voice, feed = self.make_engine()
        with patch.object(voice, "_start_recording",
                          side_effect=RuntimeError("private device path")):
            with patch.object(voice, "_close_recording", return_value=b""):
                voice._handle("gui_voice_control", ("mic-fail", "toggle", feed))
        self.assertEqual(voice.phase, VoicePhase.IDLE)
        self.assertEqual(feed.results[-1],
                         ("mic-fail", False, "idle", "error"))


if __name__ == "__main__":
    unittest.main()
