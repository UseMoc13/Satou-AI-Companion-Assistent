"""H39-NE1F.8: fixed guided-choice popup and local chat bridge contracts.

Synthetic unit tests only: no Groq, Ollama, microphone, display or actual TTS.
"""
from __future__ import annotations

import json
import queue
import threading
from pathlib import Path
from types import SimpleNamespace
import unittest

from satou.desktop_bridge.voice_feed import VisualVoiceFeed
from satou.voice.capri_guided_speech_h39ne1f7 import (
    FOLLOW_UP, PROMPT, resolve_guided_speech, start_guided_speech,
)
from satou.voice.engine import VoiceEngine

ROOT = Path(__file__).resolve().parents[1]
ANSWER = (
    "Diagnostik PostgreSQL menggunakan EXPLAIN (ANALYZE, BUFFERS). "
    "Ukur lebih dulu query yang lambat, statistik, dan trade-off index.\n"
) * 6


def settings():
    return SimpleNamespace(
        character_id="capri", capri_chat_speech_mode="guided",
        profile=False, tts_backend="supertonic",
        llm_streaming=False, capri_emotional_voice_mode="off",
    )


class _Feed:
    def __init__(self):
        self.packets = []
        self.backends = []
        self.responses = []

    def publish_guided_options(self, ident, stage):
        self.packets.append((ident, stage))

    def publish_chat_backend(self, ident, name):
        self.backends.append((ident, name))

    def publish_result(self, ident, text, **kw):
        self.responses.append((ident, text))

    def publish_voice_text(self, *args):
        pass


def worker(feed):
    engine = VoiceEngine.__new__(VoiceEngine)
    engine.settings = settings()
    engine._visual_feed = feed
    engine._capri_guided_offer_id = None
    engine._capri_guided_speech_pending = None
    engine._desktop_groq_turn = None
    engine._await_confirmation_audio_idle = lambda: True
    engine.events = queue.Queue()
    engine._speak = lambda *args, **kwargs: None
    return engine


class GuidedButtonsTests(unittest.TestCase):
    def test_number_choices_match_label_and_stage(self):
        _, pending = start_guided_speech(settings(), ANSWER, now=100)
        pairs = (
            ("opsi 1", "conclusion"),
            ("opsi 2", "full"),
            ("opsi 3", "preview"),
            ("1", "conclusion"),
            ("2", "full"),
            ("3", "preview"),
            ("pilihan dua", "full"),
        )
        for typed, kind in pairs:
            result = resolve_guided_speech(settings(), pending, typed, now=110)
            self.assertEqual(result.choice, kind, typed)
        next_step = resolve_guided_speech(
            settings(), pending, "opsi 3", now=110).next_session
        self.assertEqual(
            resolve_guided_speech(settings(), next_step, "opsi 1", now=115).choice,
            "full",
        )
        self.assertEqual(
            resolve_guided_speech(settings(), next_step, "opsi 2", now=115).choice,
            "decline",
        )
        self.assertIsNone(resolve_guided_speech(
            settings(), pending, "opsi 1 hapus file", now=115))
        self.assertIn("kesimpulannya", PROMPT)
        self.assertIn("penjelasan lengkap", PROMPT)
        self.assertIn("Mau aku lanjutkan", FOLLOW_UP)
        self.assertNotIn("Opsi satu", PROMPT)
        self.assertNotIn("opsi dua", FOLLOW_UP)

    def test_one_way_options_contains_only_id_and_stage(self):
        # Do not create a real child process or network request.
        feed = VisualVoiceFeed.__new__(VisualVoiceFeed)
        feed._closed = False
        feed._process = SimpleNamespace(poll=lambda: None)
        feed._messages = queue.Queue()
        feed.publish_guided_options("chat-abc123", "choose")
        raw = feed._messages.get_nowait()
        packet = json.loads(raw)
        self.assertEqual(set(packet), {"version", "type", "request_id", "payload"})
        self.assertEqual(packet["type"], "voice.guided.options")
        self.assertEqual(packet["payload"], {"stage": "choose"})
        self.assertNotIn("Diagnostik PostgreSQL", raw)
        feed.publish_guided_options("chat-abc123", "full_offer")
        self.assertEqual(json.loads(feed._messages.get_nowait())["payload"],
                         {"stage": "full_offer"})
        for bad_id, bad_stage in (("not-chat", "choose"),
                                  ("chat-abc123", "grant_tool"),
                                  ("chat-abc123", "full"),
                                  ("chat-abc123\n", "off")):
            feed.publish_guided_options(bad_id, bad_stage)
        self.assertTrue(feed._messages.empty())

    def test_owner_publish_after_start_then_next_stage_and_off(self):
        feed = _Feed()
        engine = worker(feed)
        play = []
        engine._speak = lambda text, cancel, **kw: play.append(text)
        engine._speak_gui_answer("chat-abc123", ANSWER, threading.Event(), feed)
        self.assertEqual(feed.packets, [("chat-abc123", "choose")])
        self.assertEqual(play, [PROMPT])
        self.assertEqual(engine._capri_guided_speech_pending.stage, "choose")
        engine._process_gui_chat(
            "chat-def456", "opsi 3", threading.Event(), feed,
        )
        self.assertEqual(feed.backends[-1], ("chat-def456", "local-guided"))
        self.assertEqual(feed.packets[-1], ("chat-def456", "full_offer"))
        self.assertEqual(engine._capri_guided_speech_pending.stage, "full_offer")
        engine._process_gui_chat(
            "chat-ghi789", "opsi 2", threading.Event(), feed,
        )
        self.assertEqual(feed.packets[-1], ("chat-def456", "off"))
        self.assertIsNone(engine._capri_guided_speech_pending)
        self.assertIsNone(engine._capri_guided_offer_id)

    def test_owner_unrelated_text_dismisses_choice(self):
        feed = _Feed()
        engine = worker(feed)
        _, engine._capri_guided_speech_pending = start_guided_speech(
            engine.settings, ANSWER, now=100,
        )
        engine._capri_guided_offer_id = "chat-abc123"
        # The helper never writes prompt/answer/secret to UI.
        engine._publish_guided_options()
        self.assertEqual(feed.packets, [("chat-abc123", "off")])

    def test_popup_reuses_uncertain_voice_button_skin_and_guarded_submit(self):
        popup = (ROOT / "apps/satou-desktop/CapriGuidedChoicesPopup.cs").read_text(
            encoding="utf-8")
        avatar = (ROOT / "apps/satou-desktop/AvatarForm.cs").read_text(
            encoding="utf-8")
        panel = (ROOT / "apps/satou-desktop/ChatPanel.cs").read_text(
            encoding="utf-8")
        self.assertIn("new CapriVoiceActionButton", popup)
        self.assertIn('new[] { "Kesimpulan", "Lengkap", "Cuplikan" }', popup)
        self.assertIn('new[] { "Ya, lanjut", "Tidak, cukup", "" }', popup)
        self.assertIn('ClientSize = new Size(144, 134)', popup)
        self.assertIn('new Size(132, 28)', popup)
        self.assertIn('new Point(6, 5 + i * 32)', popup)
        self.assertIn('submitChoice("opsi " + (index + 1))', popup)
        self.assertIn('closeButton.Click += (_, _) => Dismiss()', popup)
        self.assertIn('"Tutup", palette, isCancel: true', popup)
        self.assertIn("CapriVoiceConfirmationPlacement.Choose(", popup)
        self.assertIn('new Size(144, 6 + (active + 1) * 32)', popup)
        self.assertIn("hints.SetToolTip(buttons[i]", popup)
        self.assertIn("buttons[i].AccessibleName", popup)
        self.assertNotIn("Controls.Add(heading)", popup)
        self.assertNotIn("Controls.Add(explanation)", popup)
        self.assertNotIn("new Size(308,", popup)
        self.assertIn('ready = false; // one-shot even under rapid double-click', popup)
        self.assertIn("voice.guided.options", avatar)
        self.assertIn("TrySubmitGuidedChoice(option)", avatar)
        self.assertIn("CanSwitchCharacter", panel)
        self.assertIn("return TrySubmitQuick(option);", panel)
        self.assertNotIn("tools.decision", popup)
        self.assertNotIn("groq.control", popup)
        self.assertNotIn("voice.confirm.action", popup)
        self.assertIn('capriGuidedChoices?.SetReady(value == "idle" &&', avatar)
        self.assertIn("!capriMicChoiceSuspended", avatar)
        self.assertIn("capriGuidedChoices?.SuspendForMicReview(true)", avatar)

    def test_privacy_and_legacy_modes_not_modified(self):
        gateway = (ROOT / "satou/core/groq_chat_gateway_h39.py").read_text(
            encoding="utf-8")
        self.assertIn("if not cloud_text_allowed(text):", gateway)
        self.assertIn('"qwen-local-privacy"', gateway)
        legacy = (ROOT / "satou/voice/capri_chat_speech_h39ne1f6.py").read_text(
            encoding="utf-8")
        self.assertIn('("full", "smart_summary", "chat_only", "guided")', legacy)
        # No new cloud API or tool capability in the guided policy.
        guided = (ROOT / "satou/voice/capri_guided_speech_h39ne1f7.py").read_text(
            encoding="utf-8")
        self.assertNotIn("groq_chat(", guided)
        self.assertNotIn("ai.local.chat(", guided)


if __name__ == "__main__":
    unittest.main()
