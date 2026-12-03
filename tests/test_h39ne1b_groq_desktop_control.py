"""H39-NE1B synthetic-only privacy/consent IPC and revoke race tests.

No live cloud requests, webcam, mic, user memory, or Windows input.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import ANY, patch
import unittest

from satou.desktop_bridge.voice_feed import validate_gui_groq_control
from satou.core.groq_chat_gateway_h39 import (
    GroqChatState, process_typed_turn, state, stop,
)
from satou.voice.engine import VoiceEngine, VoicePhase


IDENT = "groq-" + "a" * 32


def packet(action="on", confirmed=True, *, request_id=IDENT, extra=None):
    fields = {"action": action, "character": "capri", "confirmed": confirmed}
    if extra:
        fields.update(extra)
    return json.dumps({
        "version": 1, "type": "groq.control",
        "request_id": request_id, "payload": fields,
    })


class FakeFeed:
    def __init__(self, accepted=True):
        self.events = []
        self.accepted = accepted

    def publish_groq_control_result(self, ident, *, active, reason):
        self.events.append((ident, active, reason))
        return self.accepted


def engine_fixture():
    settings = SimpleNamespace(
        character_id="capri", companion_enabled=True, groq_chat_enabled=True,
    )
    ai = SimpleNamespace(settings=settings)
    feed = FakeFeed()
    engine = VoiceEngine.__new__(VoiceEngine)
    engine.settings = settings
    engine.assistant = ai
    engine._visual_feed = feed
    engine._voice_ready = True
    engine._phase = VoicePhase.IDLE
    engine._pending_transcript = None
    engine._pending_correction = None
    engine._worker = None
    engine._confirmation_worker = None
    engine._terminal_editing = False
    engine._avatar_tool = None
    engine._managed_gesture_session = SimpleNamespace(session_id=None)
    engine._gesture_mic_adapter = SimpleNamespace(owner=None)
    engine._cancel = threading.Event()
    engine._desktop_groq_turn = None
    return engine, ai, feed


class GroqDesktopIpcTests(unittest.TestCase):
    def test_exact_packet_is_valid(self):
        self.assertEqual(validate_gui_groq_control(packet()), (IDENT, "on", True))

    def test_off_does_not_require_confirmation(self):
        self.assertEqual(validate_gui_groq_control(packet("off", False)),
                         (IDENT, "off", False))

    def test_rejects_model_slash_and_missing_fresh_consent(self):
        for value in ("/groq-mode on", "on", packet("on", False),
                      packet(action="execute"), packet(extra={"tool": "run"}),
                      packet(request_id="groq-unsafe"), packet(request_id="chat-123")):
            self.assertIsNone(validate_gui_groq_control(value))

    def test_rejects_wrong_character_and_type_confusion(self):
        for payload in (
            {"action": "on", "character": "satou", "confirmed": True},
            {"action": "on", "character": "capri", "confirmed": "true"},
            {"action": "on", "character": "capri", "confirmed": 1},
            {"action": "on", "character": "capri", "confirmed": True, "prompt": "hello"},
        ):
            raw = json.dumps({"version": 1, "type": "groq.control",
                              "request_id": IDENT, "payload": payload})
            self.assertIsNone(validate_gui_groq_control(raw))

    def test_disallows_extra_envelope_fields(self):
        data = json.loads(packet())
        data["tools"] = []
        self.assertIsNone(validate_gui_groq_control(json.dumps(data)))

    def test_wrong_or_unbound_feed_cannot_enable(self):
        eng, ai, feed = engine_fixture()
        with patch("satou.core.groq_chat_gateway_h39.start") as start:
            eng._handle_gui_groq_control((IDENT, "on", True, FakeFeed()))
            eng._handle_gui_groq_control((IDENT, "on", False, feed))
            start.assert_not_called()
        self.assertFalse(state(ai).active)

    def test_managed_capri_and_fresh_confirmation_can_start(self):
        eng, ai, feed = engine_fixture()
        with patch("satou.core.groq_chat_gateway_h39.start",
                   side_effect=lambda owner: setattr(state(owner), "active", True)) as start:
            eng._handle_gui_groq_control((IDENT, "on", True, feed))
            start.assert_called_once_with(ai)
        self.assertEqual(feed.events, [(IDENT, True, "enabled")])

    def test_ack_failure_revokes_cloud_immediately(self):
        eng, ai, feed = engine_fixture()
        feed.accepted = False
        with patch("satou.core.groq_chat_gateway_h39.start",
                   side_effect=lambda owner: setattr(state(owner), "active", True)):
            eng._handle_gui_groq_control((IDENT, "on", True, feed))
        self.assertFalse(state(ai).active)

    def test_feature_flag_or_wrong_character_denied(self):
        for key, bad in (("groq_chat_enabled", False),
                         ("character_id", "satou"),
                         ("companion_enabled", False)):
            eng, ai, feed = engine_fixture()
            setattr(eng.settings, key, bad)
            with patch("satou.core.groq_chat_gateway_h39.start") as start:
                eng._handle_gui_groq_control((IDENT, "on", True, feed))
                start.assert_not_called()
            self.assertFalse(feed.events[-1][1])

    def test_pending_gesture_and_voice_block_on(self):
        for change in (
            lambda e: setattr(e._managed_gesture_session, "session_id", "live"),
            lambda e: setattr(e, "_phase", VoicePhase.RECORDING),
            lambda e: setattr(e, "_avatar_tool", object()),
            lambda e: setattr(e, "_pending_transcript", "pending"),
        ):
            eng, ai, feed = engine_fixture()
            change(eng)
            with patch("satou.core.groq_chat_gateway_h39.start") as start:
                eng._handle_gui_groq_control((IDENT, "on", True, feed))
                start.assert_not_called()
            self.assertEqual(feed.events[-1][2], "busy")

    def test_missing_key_returns_safe_reason_only(self):
        eng, ai, feed = engine_fixture()
        with patch("satou.core.groq_chat_gateway_h39.start",
                   side_effect=ValueError("GROQ_API_KEY secret")):
            eng._handle_gui_groq_control((IDENT, "on", True, feed))
        self.assertEqual(feed.events[-1], (IDENT, False, "not_configured"))

    def test_status_and_off_never_invoke_cloud_or_tools(self):
        eng, ai, feed = engine_fixture()
        session = state(ai)
        session.active = True
        session.history = [{"role": "user", "content": "synthetic"}]
        with patch("satou.core.groq_chat_gateway_h39.start") as start:
            eng._handle_gui_groq_control((IDENT, "status", False, feed))
            eng._handle_gui_groq_control((IDENT, "off", False, feed))
            start.assert_not_called()
        self.assertEqual(feed.events[0], (IDENT, True, "status"))
        self.assertEqual(feed.events[-1], (IDENT, False, "disabled"))
        self.assertFalse(session.active)
        self.assertEqual(session.history, [])

    def test_off_while_in_flight_cancels_groq_turn_only(self):
        eng, ai, feed = engine_fixture()
        state(ai).active = True
        eng._desktop_groq_turn = "chat-synthetic"
        eng._worker = SimpleNamespace(is_alive=lambda: True)
        eng._handle_gui_groq_control((IDENT, "off", False, feed))
        self.assertTrue(eng._cancel.is_set())
        self.assertFalse(state(ai).active)

    def test_off_does_not_cancel_unrelated_voice(self):
        eng, ai, feed = engine_fixture()
        state(ai).active = True
        eng._desktop_groq_turn = None
        eng._worker = SimpleNamespace(is_alive=lambda: True)
        eng._handle_gui_groq_control((IDENT, "off", False, feed))
        self.assertFalse(eng._cancel.is_set())

    def test_revoke_mid_http_discards_response_and_history(self):
        ai = SimpleNamespace(settings=SimpleNamespace(character_id="capri"))
        session = state(ai)
        session.active = True
        session.session_epoch = 10
        def fake_cloud(_messages):
            stop(ai)  # simulates UI OFF while HTTP is already in flight
            return {"answer": "synthetic answer", "total_tokens": 17}
        with patch("satou.core.groq_dialogue_grounding_h39.locally_grounded_model_reply",
                   return_value=None):
            answer, route = process_typed_turn(ai, "Halo!", cloud=fake_cloud)
        self.assertEqual((answer, route), ("", "cancelled"))
        self.assertEqual(session.history, [])
        self.assertFalse(session.active)

    def test_sensitive_typed_message_never_reaches_fake_cloud(self):
        ai = SimpleNamespace(settings=SimpleNamespace(character_id="capri"))
        state(ai).active = True
        calls = []
        def fake_cloud(messages):
            calls.append(messages)
            return {"answer": "not allowed"}
        with patch("satou.core.groq_chat_gateway_h39._local_fallback",
                   return_value="Jawaban Qwen lokal"):
            reply, backend = process_typed_turn(
                ai, "Tolong lihat layar komputer", cloud=fake_cloud)
        self.assertEqual((reply, backend),
                         ("Jawaban Qwen lokal", "qwen-local-privacy"))
        self.assertEqual(calls, [])

    def test_401_429_and_network_error_use_qwen_fallback(self):
        from satou.providers.groq_preview_h39 import GroqPreviewError
        for category in ("authentication_failed", "rate_limited",
                         "network_unavailable"):
            with self.subTest(category=category):
                ai = SimpleNamespace(settings=SimpleNamespace(character_id="capri"))
                state(ai).active = True
                def fake_cloud(_messages):
                    raise GroqPreviewError(category)
                with patch("satou.core.groq_chat_gateway_h39._local_fallback",
                           return_value="Qwen offline"):
                    reply, backend = process_typed_turn(
                        ai, "Halo!", cloud=fake_cloud, now=100.0)
                self.assertEqual(reply, "Qwen offline")
                self.assertEqual(backend, "qwen-local-" + category)
                self.assertEqual(state(ai).history, [])
                self.assertEqual(state(ai).cooldown_until,
                                 160.0 if category == "rate_limited" else 130.0)

    def test_after_off_next_typed_turn_is_qwen_local_only(self):
        from satou.core.groq_chat_gateway_h39 import process_local_only_turn
        ai = SimpleNamespace(settings=SimpleNamespace(character_id="capri"))
        state(ai).active = True
        stop(ai)
        with patch("satou.core.groq_chat_gateway_h39._local_fallback",
                   return_value="Qwen-only"):
            answer, backend = process_local_only_turn(ai, "Halo!")
        self.assertEqual((answer, backend), ("Qwen-only", "qwen-local-manual"))

    def test_cancel_mid_http_discards_response_and_history(self):
        ai = SimpleNamespace(settings=SimpleNamespace(character_id="capri"))
        session = state(ai)
        session.active = True
        cancellation = threading.Event()
        def fake_cloud(_messages):
            cancellation.set()
            return {"answer": "not delivered", "total_tokens": 17}
        with patch("satou.core.groq_dialogue_grounding_h39.locally_grounded_model_reply",
                   return_value=None):
            answer, route = process_typed_turn(
                ai, "Halo!", cloud=fake_cloud, cancel=cancellation)
        self.assertEqual((answer, route), ("", "cancelled"))
        self.assertEqual(session.history, [])


class GroqReceiptQueueTests(unittest.TestCase):
    def test_consent_receipt_survives_visual_pressure(self):
        from satou.desktop_bridge.voice_feed import VisualVoiceFeed, _VisualQueue
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(poll=lambda: None)
        feed._messages = _VisualQueue(maxsize=2)
        self.assertTrue(feed.publish_groq_control_result(
            IDENT, active=True, reason="enabled"))
        self.assertTrue(feed._messages.put_latest("visual-a"))
        self.assertTrue(feed._messages.put_latest("visual-b"))
        values = list(feed._messages.queue)
        self.assertEqual(len(values), 2)
        self.assertTrue(any(json.loads(value).get("type") ==
                            "groq.control.result" for value in values
                            if value.startswith("{")))

    def test_if_ack_queue_is_fully_protected_enabling_fails_closed(self):
        from satou.desktop_bridge.voice_feed import VisualVoiceFeed, _VisualQueue
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(poll=lambda: None)
        feed._messages = _VisualQueue(maxsize=1)
        self.assertTrue(feed.publish_groq_control_result(
            IDENT, active=True, reason="enabled"))
        self.assertFalse(feed.publish_groq_control_result(
            "groq-" + "b" * 32, active=False, reason="status"))


class ChatRoutingNoNetworkTests(unittest.TestCase):
    """Synthetic worker checks; do not start any real cloud client."""

    @staticmethod
    def worker():
        import queue
        settings = SimpleNamespace(
            character_id="capri", tts_backend="none",
            llm_streaming=False, supertonic_live_stream=False,
        )
        responses = []
        class ChatFeed:
            def publish_result(self, request_id, answer, *, error=False):
                responses.append(("result", request_id, answer, error))
            def publish_chat_backend(self, request_id, backend):
                responses.append(("backend", request_id, backend))
        ai = SimpleNamespace(
            settings=settings,
            reply_stream=lambda _text, *, cancel, voice_concise=False: iter(["lokal"]),
        )
        engine = VoiceEngine.__new__(VoiceEngine)
        engine.settings = settings
        engine.assistant = ai
        engine.events = queue.Queue()
        engine._await_confirmation_audio_idle = lambda: False
        # Synthetic owner feed; disable web lookup explicitly. __new__
        # bypasses the real constructor, so initialize its required fields.
        settings.assistant_enabled = False
        settings.web_search_mode = "off"
        feed = ChatFeed()
        engine._visual_feed = feed
        return engine, ai, feed, responses

    def test_completed_chat_clears_cloud_marker(self):
        engine, ai, feed, responses = self.worker()
        state(ai).active = True
        engine._desktop_groq_turn = "chat-abcdef"
        with patch("satou.core.groq_chat_gateway_h39.process_typed_turn",
                   return_value=("Balasan sintetis", "groq")):
            engine._process_gui_chat(
                "chat-abcdef", "Halo!", threading.Event(), feed)
        self.assertIsNone(engine._desktop_groq_turn)

    def test_chat_panel_cloud_only_when_active(self):
        engine, ai, feed, responses = self.worker()
        state(ai).active = True
        with patch("satou.core.groq_chat_gateway_h39.process_typed_turn",
                   return_value=("Balasan sintetis", "groq")) as cloud:
            engine._process_gui_chat(
                "chat-abcdef", "Halo!", threading.Event(), feed)
        cloud.assert_called_once()
        self.assertEqual(responses[0],
                         ("backend", "chat-abcdef", "groq"))
        self.assertEqual(responses[1],
                         ("result", "chat-abcdef", "Balasan sintetis", False))

    def test_workspace_terminal_is_local_even_when_groq_enabled(self):
        engine, ai, feed, responses = self.worker()
        state(ai).active = True
        with patch("satou.core.groq_chat_gateway_h39.process_typed_turn") as cloud:
            engine._process_gui_chat(
                "chat-ws-123", "Workspace dummy", threading.Event(), feed)
        cloud.assert_not_called()
        self.assertEqual(responses[0],
                         ("result", "chat-ws-123", "lokal", False))

    def test_after_off_chat_panel_routes_qwen_only(self):
        engine, ai, feed, responses = self.worker()
        state(ai).active = False
        state(ai).local_only = True
        with patch("satou.core.groq_chat_gateway_h39.process_local_only_turn",
                   return_value=("Qwen lokal", "qwen-local-manual")) as local:
            engine._process_gui_chat(
                "chat-abcdef", "Halo!", threading.Event(), feed)
        local.assert_called_once_with(ai, "Halo!", cancel=ANY)
        self.assertEqual(responses[0],
                         ("backend", "chat-abcdef", "qwen-local-manual"))

    def test_cancelled_cloud_response_is_never_displayed(self):
        engine, ai, feed, responses = self.worker()
        state(ai).active = True
        with patch("satou.core.groq_chat_gateway_h39.process_typed_turn",
                   return_value=("", "cancelled")):
            engine._process_gui_chat(
                "chat-abcdef", "Halo!", threading.Event(), feed)
        self.assertEqual(responses,
                         [("result", "chat-abcdef", "Balasan dibatalkan.", True)])


class DesktopWiringSourceTests(unittest.TestCase):
    def test_api_key_removed_before_managed_child_launch(self):
        src = (Path(__file__).resolve().parents[1] / "satou/desktop_bridge/voice_feed.py").read_text()
        self.assertIn('env.pop(key, None)', src)
        self.assertIn('("GROQ_API_KEY", "TAVILY_API_KEY", "SERPAPI_KEY"', src)
        self.assertIn('env["SATOU_VISUAL_EVENTS_STDIN"] = "1"', src)

    def test_voice_routes_only_after_explicit_transcript_consent(self):
        src = (Path(__file__).resolve().parents[1] / "satou/voice/engine.py").read_text()
        self.assertIn('if (getattr(self.settings, "character_id", "") == "capri"', src)
        self.assertIn('and (session.active or session.local_only))', src)
        self.assertIn('process_local_only_turn(self.assistant, text, cancel=cancel)', src)
        self.assertIn('chunks = self.assistant.reply_stream(', src)
        self.assertIn('text, cancel=cancel,', src)
        self.assertIn('managed_mic_route(self.assistant, self.settings, managed=True)', src)
        self.assertIn('tools and research stay local', src.lower())
        self.assertIn('process_typed_turn(self.assistant, transcript, cancel=cancel)',src)
        self.assertLess(src.index('planned = preview_voice_tool(transcript, registry)'),src.index('route = managed_mic_route('))

    def test_cli_binds_to_owner_queue_not_direct_cloud(self):
        src = (Path(__file__).resolve().parents[1] / "satou/cli.py").read_text()
        self.assertIn('feed.bind_groq_control_callback(', src)
        self.assertIn('("gui_groq_control", (ident, command, confirmed, feed))', src)


if __name__ == "__main__":
    unittest.main()
