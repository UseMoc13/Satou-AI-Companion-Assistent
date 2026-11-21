"""S11-C: strictly scoped text chat from GUI to the existing local model.

No .NET, microphone, internet, real file writes, or screen access in these tests.
"""
from __future__ import annotations

import io
import json
import queue
import threading
import unittest
from types import SimpleNamespace

from satou.desktop_bridge.voice_feed import validate_gui_chat, VisualVoiceFeed
from satou.voice.engine import VoiceEngine, VoicePhase


def packet(question: object, request_id: str = "chat-test1") -> str:
    return json.dumps({
        "version": 1, "type": "chat.submit", "request_id": request_id,
        "payload": {"text": question},
    }, ensure_ascii=False)


class GuiChatProtocolTests(unittest.TestCase):
    def test_regular_question_accepted(self):
        self.assertEqual(validate_gui_chat(packet("Halo Satou?")),
                         ("chat-test1", "Halo Satou?"))

    def test_unsafe_commands_and_cloud_overrides_rejected(self):
        for question in [
            "/tool-run delete", "/screen capture", "!cloud hello",
            "!fast restart", " !local secret", "abc\nxyz",
            "\x00", "", " " * 7, "x" * 501,
        ]:
            with self.subTest(question=question[:25]):
                self.assertIsNone(validate_gui_chat(packet(question)))

    def test_invalid_envelopes_fail_closed(self):
        for data in [
            packet("Halo", "../invalid"),
            packet({"tool": "run"}),
            "{bad",
            '{"version":2,"type":"chat.submit","request_id":"chat-a","payload":{"text":"ok"}}',
            '{"version":1,"type":"tool.execute","request_id":"chat-a","payload":{"text":"ok"}}',
            '{"version":1,"type":"chat.submit","request_id":"chat-a","payload":{"text":"ok"},"extra":1}',
            packet("💬" * 500),
        ]:
            with self.subTest(data=data[:30]):
                self.assertIsNone(validate_gui_chat(data))

    def test_reply_packet_carries_no_permission_grants(self):
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._sequence = 0
        feed._messages = queue.Queue(maxsize=16)
        feed._process = SimpleNamespace(poll=lambda: None)
        feed.publish_result("chat-aa", "Hai dari Satou!")
        data = json.loads(feed._messages.get_nowait())
        self.assertEqual(data["type"], "chat.result")
        self.assertEqual(data["payload"], {"text": "Hai dari Satou!"})
        self.assertEqual(set(data), {"version", "type", "request_id", "payload"})
        self.assertNotIn("tool", json.dumps(data))


class GuiChatPipeRoundTripTests(unittest.TestCase):
    """Exercise real bound methods; the old missing 'self' must fail here."""

    def test_writer_transfers_phase_and_result_over_newline_jsonl(self):
        outgoing = io.BytesIO()
        process = SimpleNamespace(stdin=outgoing, poll=lambda: None)
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._process = process
        feed._closed = False
        feed._sequence = 0
        feed._messages = queue.Queue(maxsize=16)
        feed.publish("processing")
        feed.publish_result("chat-demo1", "Halo! Aku Satou.")
        feed._messages.put(None)
        feed._write_loop()
        lines = [json.loads(line) for line in outgoing.getvalue().splitlines()]
        self.assertEqual([x["type"] for x in lines],
                         ["voice.phase", "chat.result"])
        self.assertEqual(lines[1]["payload"]["text"], "Halo! Aku Satou.")

    def test_reader_accepts_question_but_not_tool_or_oversized_input(self):
        valid = packet("Halo Satou?", "chat-one")
        disallowed = packet("/tool-run delete", "chat-two")
        oversized = "x" * 4000
        raw = (valid + "\n" + disallowed + "\n" +
               oversized + "\n" + packet("Setelah error", "chat-three") +
               "\n").encode("utf-8")
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(stdout=io.BytesIO(raw))
        received = []
        feed._on_chat = lambda ident, question: received.append((ident, question))
        feed._read_gui_loop()
        self.assertEqual(received, [
            ("chat-one", "Halo Satou?"),
            ("chat-three", "Setelah error"),
        ])


class GuiChatVoiceLoopTests(unittest.TestCase):
    class StubAssistant:
        def __init__(self):
            self.settings = SimpleNamespace()
            self.queries = []

        def reply_stream(self, text, cancel=None):
            self.queries.append(text)
            yield "Satou menjawab"
            if cancel is not None and cancel.is_set():
                return

    class FakeFeed:
        def __init__(self):
            self.messages = []

        def publish_result(self, request_id, answer, *, error=False):
            self.messages.append((request_id, answer, error))

    def test_gui_chat_uses_existing_voice_turn_slot_and_local_router(self):
        assistant = self.StubAssistant()
        feed = self.FakeFeed()
        voice = VoiceEngine(assistant)
        self.assertTrue(voice._handle("gui_chat", ("chat-1", "Apa kabar?", feed)))
        self.assertEqual(voice.phase, VoicePhase.PROCESSING)
        voice._worker.join(3)
        self.assertFalse(voice._worker.is_alive())
        self.assertEqual(assistant.queries, ["Apa kabar?"])
        self.assertEqual(feed.messages, [("chat-1", "Satou menjawab", False)])
        action, payload = voice.events.get_nowait()
        self.assertEqual(action, "done")
        self.assertTrue(voice._handle(action, payload))
        self.assertEqual(voice.phase, VoicePhase.IDLE)

    def test_cancelled_typed_chat_unblocks_gui_with_error(self):
        assistant = self.StubAssistant()
        feed = self.FakeFeed()
        voice = VoiceEngine(assistant)
        class CancelledAssistant(self.StubAssistant):
            def reply_stream(self, text, cancel=None):
                cancel.set()
                yield "partial output"
        voice.assistant = CancelledAssistant()
        voice._handle("gui_chat", ("chat-cancel", "Tolong jelaskan", feed))
        voice._worker.join(3)
        self.assertEqual(feed.messages, [
            ("chat-cancel", "Pertanyaan teks dibatalkan.", True),
        ])
        action, payload = voice.events.get_nowait()
        self.assertTrue(voice._handle(action, payload))
        self.assertEqual(voice.phase, VoicePhase.IDLE)

    def test_chat_cannot_preempt_voice_confirmation(self):
        assistant = self.StubAssistant()
        feed = self.FakeFeed()
        voice = VoiceEngine(assistant)
        voice.phase = VoicePhase.CONFIRMING
        voice._handle("gui_chat", ("chat-2", "Halo?", feed))
        self.assertEqual(assistant.queries, [])
        self.assertEqual(feed.messages[0][2], True)
        self.assertEqual(voice.phase, VoicePhase.CONFIRMING)

    def test_direct_tool_command_rejected_before_running_worker(self):
        assistant = self.StubAssistant()
        feed = self.FakeFeed()
        voice = VoiceEngine(assistant)
        voice._handle("gui_chat", ("chat-3", "/screen capture", feed))
        self.assertEqual(assistant.queries, [])
        self.assertEqual(voice.phase, VoicePhase.IDLE)


if __name__ == "__main__":
    unittest.main()
