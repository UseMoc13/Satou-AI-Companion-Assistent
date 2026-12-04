"""S11-C: strictly scoped text chat from GUI to the existing local model.

No .NET, microphone, internet, real file writes, or screen access in these tests.
"""
from __future__ import annotations

import io
import json
import queue
import threading
import unittest
from unittest.mock import Mock, patch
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

    def test_subtitle_packets_are_display_only_and_bounded(self):
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._messages = queue.Queue(maxsize=16)
        feed._process = SimpleNamespace(poll=lambda: None)
        feed.publish_voice_text("voice.preview", "voice-preview", "Halo 😊")
        feed.publish_voice_text("voice.question", "chat-voice-1", "Halo")
        feed.publish_voice_text("voice.partial", "chat-voice-1", "x" * 5000)
        feed.publish_voice_text("tool.execute", "chat-voice-1", "bad")
        feed.publish_voice_text("voice.question", "../bad", "bad")
        packets = [json.loads(feed._messages.get_nowait()) for _ in range(3)]
        self.assertEqual([x["type"] for x in packets],
                         ["voice.preview", "voice.question", "voice.partial"])
        self.assertEqual(packets[0]["payload"]["text"], "Halo 😊")
        self.assertEqual(len(packets[-1]["payload"]["text"]), 4000)
        self.assertTrue(feed._messages.empty())
        self.assertIsNone(validate_gui_chat(json.dumps(packets[1])))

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
            self.settings = SimpleNamespace(profile=False)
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
        with patch.object(voice, "_speak") as speak:
            self.assertTrue(voice._handle("gui_chat", ("chat-1", "Apa kabar?", feed)))
            self.assertEqual(voice.phase, VoicePhase.PROCESSING)
            voice._worker.join(3)
            self.assertFalse(voice._worker.is_alive())
            speak.assert_called_once_with("Satou menjawab", voice._cancel)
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
        with patch.object(voice, "_speak") as speak:
            voice._handle("gui_chat", ("chat-cancel", "Tolong jelaskan", feed))
            voice._worker.join(3)
            speak.assert_not_called()
        self.assertEqual(feed.messages, [
            ("chat-cancel", "Pertanyaan teks dibatalkan.", True),
        ])
        action, payload = voice.events.get_nowait()
        self.assertTrue(voice._handle(action, payload))
        self.assertEqual(voice.phase, VoicePhase.IDLE)

    def test_text_delivered_before_audio_and_esc_preserves_answer(self):
        assistant = self.StubAssistant()
        feed = self.FakeFeed()
        voice = VoiceEngine(assistant)
        playing = threading.Event()
        released = threading.Event()

        def play(text, settings, cancel, on_speaking):
            self.assertEqual(feed.messages, [("chat-audio", text, False)])
            on_speaking()
            playing.set()
            released.wait(3)
            return "supertonic"

        with patch("satou.voice.tts.speak", side_effect=play) as speak:
            voice._handle("gui_chat", ("chat-audio", "Halo", feed))
            try:
                self.assertTrue(playing.wait(2))
                action, payload = voice.events.get(timeout=2)
                self.assertEqual(action, "speaking")
                voice._handle(action, payload)
                self.assertEqual(voice.phase, VoicePhase.SPEAKING)
                voice._handle("gui_chat", ("chat-busy", "Pertanyaan lain", feed))
                self.assertTrue(feed.messages[-1][2])
                voice._handle("esc")
                self.assertTrue(voice._cancel.is_set())
            finally:
                released.set()
                voice._worker.join(3)
            speak.assert_called_once()
        self.assertEqual(assistant.queries, ["Halo"])
        self.assertEqual(feed.messages[0], ("chat-audio", "Satou menjawab", False))
        self.assertEqual(len(feed.messages), 2)
        action, payload = voice.events.get(timeout=2)
        self.assertEqual(action, "done")
        voice._handle(action, payload)
        self.assertEqual(voice.phase, VoicePhase.IDLE)

    def test_tts_failure_keeps_successful_text_and_releases_turn(self):
        feed = self.FakeFeed()
        voice = VoiceEngine(self.StubAssistant())
        with patch.object(voice, "_speak", side_effect=RuntimeError("audio device")):
            voice._handle("gui_chat", ("chat-tts-error", "Halo", feed))
            voice._worker.join(3)
        self.assertEqual(feed.messages, [("chat-tts-error", "Satou menjawab", False)])
        action, payload = voice.events.get(timeout=2)
        self.assertEqual(action, "warning")
        self.assertIn("TTS chat teks gagal", payload)
        action, payload = voice.events.get(timeout=2)
        self.assertEqual(action, "done")
        voice._handle(action, payload)
        self.assertEqual(voice.phase, VoicePhase.IDLE)

    def test_empty_or_cancelled_answer_is_not_spoken(self):
        for chunks in ([], ["   "]):
            with self.subTest(chunks=chunks):
                feed = self.FakeFeed()
                assistant = self.StubAssistant()
                assistant.reply_stream = Mock(return_value=iter(chunks))
                voice = VoiceEngine(assistant)
                with patch.object(voice, "_speak") as speak:
                    voice._process_gui_chat("chat-empty", "Halo", threading.Event(), feed)
                    speak.assert_not_called()
                self.assertEqual(feed.messages, [("chat-empty", "Respons model kosong.", True)])

    def test_cancellation_after_text_delivery_skips_audio(self):
        feed = self.FakeFeed()
        voice = VoiceEngine(self.StubAssistant())
        cancel = threading.Event()
        original_publish = feed.publish_result

        def publish_and_cancel(*args, **kwargs):
            original_publish(*args, **kwargs)
            cancel.set()

        feed.publish_result = publish_and_cancel
        with patch.object(voice, "_speak") as speak:
            voice._process_gui_chat("chat-late-cancel", "Halo", cancel, feed)
            speak.assert_not_called()
        self.assertEqual(feed.messages, [("chat-late-cancel", "Satou menjawab", False)])

    def test_typed_streaming_tts_uses_existing_answer_once_and_publishes_chunks(self):
        assistant = self.StubAssistant()
        assistant.settings.tts_backend = "supertonic"
        assistant.settings.llm_streaming = True
        assistant.settings.supertonic_live_stream = True
        feed = self.FakeFeed()
        feed.publish_voice_text = Mock()
        voice = VoiceEngine(assistant)
        def stream(tokens, settings, cancel, on_speaking, on_chunk):
            self.assertEqual("".join(tokens), "Satou menjawab")
            on_speaking()
            on_chunk("Satou")
            on_chunk("menjawab")
        with patch("satou.voice.supertonic_live.speak_supertonic_stream", side_effect=stream) as speak:
            voice._process_gui_chat("chat-stream", "Halo", threading.Event(), feed)
            speak.assert_called_once()
        self.assertEqual(assistant.queries, ["Halo"])
        self.assertEqual(feed.messages, [("chat-stream", "Satou menjawab", False)])
        self.assertEqual(feed.publish_voice_text.call_args_list[-1].args,
                         ("voice.partial", "chat-stream", "Satou menjawab"))

    def test_mic_chat_publishes_question_and_final_answer(self):
        assistant = self.StubAssistant()
        assistant.settings.tts_backend = "windows"
        assistant.settings.name = "Satou"
        assistant.reply = Mock(return_value=("Halo juga", "chat"))
        feed = Mock()
        voice = VoiceEngine(assistant, visual_feed=feed)
        with patch.object(voice, "_speak") as speak:
            voice._process_turn(None, threading.Event(), confirmed_text="Halo")
            speak.assert_called_once()
        kind, request_id, question = feed.publish_voice_text.call_args.args
        self.assertEqual((kind, question), ("voice.question", "Halo"))
        feed.publish_result.assert_called_once_with(request_id, "Halo juga")

    def test_pending_mic_confirmation_is_preview_not_chat_submission(self):
        assistant = self.StubAssistant()
        feed = Mock()
        voice = VoiceEngine(assistant, visual_feed=feed)
        voice.phase = VoicePhase.PROCESSING
        voice._handle("confirm_required", "Halo Satou")
        feed.publish_voice_text.assert_called_once_with("voice.preview", "voice-preview", "Halo Satou")
        feed.publish_result.assert_not_called()
        self.assertEqual(assistant.queries, [])
        self.assertEqual(voice.phase, VoicePhase.CONFIRMING)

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
