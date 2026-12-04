"""H39-NE1F9: synthetic QA for optional Capri choice UIs and voice continuity.

No cloud, microphone, screen or tools. Checks preservation of Python-owned
session when presentation-only buttons are off, and the native bounded path.
"""
from __future__ import annotations

import queue
import threading
import time
from pathlib import Path
from types import SimpleNamespace
import unittest

from satou.voice.capri_guided_speech_h39ne1f7 import (
    PROMPT, FOLLOW_UP, resolve_guided_speech, start_guided_speech,
)
from satou.voice.engine import VoiceEngine

ROOT = Path(__file__).resolve().parents[1]
ANSWER = (
    "Diagnosa query PostgreSQL dimulai dengan EXPLAIN (ANALYZE, BUFFERS). "
    "Pelajari estimasi plan, index dan statistik sebelum mengganti konfigurasi.\n"
) * 5


def settings(show_buttons=False):
    return SimpleNamespace(
        character_id="capri", capri_chat_speech_mode="guided",
        capri_explanation_buttons=show_buttons,
        capri_suggestion_buttons=False,
        profile=False, tts_backend="supertonic",
        llm_streaming=False, capri_emotional_voice_mode="off",
    )


class Feed:
    def __init__(self):
        self.packets = []
        self.answers = []
        self.backends = []

    def publish_guided_options(self, ident, stage):
        self.packets.append((ident, stage))

    def publish_result(self, ident, message, **kwargs):
        self.answers.append((ident, message))

    def publish_chat_backend(self, ident, backend):
        self.backends.append((ident, backend))


class GuidedSettingsTests(unittest.TestCase):
    def engine(self, buttons=False):
        feed = Feed()
        engine = VoiceEngine.__new__(VoiceEngine)
        engine.settings = settings(buttons)
        engine._visual_feed = feed
        engine._capri_guided_offer_id = None
        engine._capri_guided_speech_pending = None
        engine._desktop_groq_turn = None
        engine._await_confirmation_audio_idle = lambda: True
        engine.events = queue.Queue()
        sounds = []
        engine._speak = lambda message, cancel, **kw: sounds.append(message)
        return engine, feed, sounds

    def test_guided_session_and_text_selection_work_with_buttons_hidden(self):
        engine, feed, sounds = self.engine(False)
        engine._speak_gui_answer(
            "chat-abc001", ANSWER, threading.Event(), feed,
        )
        self.assertEqual(sounds, [PROMPT])
        self.assertEqual(feed.packets, [])
        self.assertIsNotNone(engine._capri_guided_speech_pending)
        self.assertEqual(engine._capri_guided_offer_id, "chat-abc001")

        # This exact follow-up must never call Groq, Qwen or a tool.
        engine.assistant = SimpleNamespace(
            reply=lambda *a, **k: self.fail("Provider must not be called"),
            reply_stream=lambda *a, **k: self.fail("Provider must not be called"),
        )
        engine._process_gui_chat(
            "chat-abc002", "cuplikan", threading.Event(), feed,
        )
        self.assertIn(FOLLOW_UP, feed.answers[-1][1])
        self.assertEqual(engine._capri_guided_speech_pending.stage, "full_offer")
        self.assertEqual(feed.packets, [])

        engine._process_gui_chat(
            "chat-abc003", "iya", threading.Event(), feed,
        )
        self.assertEqual(sounds[-1], ANSWER)
        self.assertEqual(feed.packets, [])
        self.assertIsNone(engine._capri_guided_speech_pending)

    def test_visible_buttons_publish_only_short_stage_not_content(self):
        engine, feed, sounds = self.engine(True)
        engine._speak_gui_answer(
            "chat-abc001", ANSWER, threading.Event(), feed,
        )
        self.assertEqual(feed.packets, [("chat-abc001", "choose")])
        self.assertNotIn("Diagnosa", str(feed.packets))
        engine._process_gui_chat(
            "chat-abc002", "opsi 3", threading.Event(), feed,
        )
        self.assertEqual(feed.packets[-1], ("chat-abc002", "full_offer"))
        engine._process_gui_chat(
            "chat-abc003", "tidak", threading.Event(), feed,
        )
        self.assertEqual(feed.packets[-1], ("chat-abc002", "off"))

    def test_natural_voice_wording_and_aliases_keep_both_channels(self):
        self.assertNotIn("opsi satu", PROMPT.lower())
        self.assertNotIn("opsi dua", PROMPT.lower())
        self.assertNotIn("opsi satu", FOLLOW_UP.lower())
        self.assertNotIn("opsi dua", FOLLOW_UP.lower())
        _, session = start_guided_speech(settings(False), ANSWER, now=100)
        for choice in ("cuplikan", "opsi 3", "3", "pilihan tiga"):
            result = resolve_guided_speech(
                settings(False), session, choice, now=110,
            )
            self.assertEqual(result.choice, "preview")
            self.assertIn(FOLLOW_UP, result.spoken)
            for accept in ("iya", "ya", "opsi 1", "lanjut", "lengkap"):
                follow = resolve_guided_speech(
                    settings(False), result.next_session, accept, now=111,
                )
                self.assertEqual(follow.choice, "full")
                self.assertEqual(follow.spoken, ANSWER)
            for decline in ("tidak", "opsi 2", "gak", "cukup"):
                follow = resolve_guided_speech(
                    settings(False), result.next_session, decline, now=111,
                )
                self.assertEqual(follow.choice, "decline")
                self.assertIsNone(follow.next_session)
        self.assertIsNone(resolve_guided_speech(
            settings(False), session, "buka file aku", now=111,
        ))

    def test_user_can_close_popup_without_mic_or_privilege(self):
        source = (ROOT / "apps/satou-desktop/CapriGuidedChoicesPopup.cs").read_text(
            encoding="utf-8")
        self.assertIn('new CapriVoiceActionButton("Tutup", palette, isCancel: true)', source)
        self.assertIn("closeButton.Click += (_, _) => Dismiss()", source)
        self.assertIn('Hanya sembunyikan tombol', source)
        self.assertIn("closeButton.Enabled = PendingId.Length > 0", source)
        self.assertIn("submitChoice", source)
        self.assertIn("submitSuggestion", source)
        self.assertIn("submitSuggestion?.Invoke(captured, index)", source)
        self.assertIn("PendingId = requestId;", source)
        self.assertIn("stage = \"suggestion\";", source)
        self.assertIn("choices.Any(choice => choice.OpenTool != ChatChoices.Tool.None)", source)
        self.assertNotIn("voice.confirm.action", source)
        self.assertNotIn("tools.decision", source)
        self.assertNotIn("groq.control", source)

    def test_native_suggestions_use_safe_existing_chat_route(self):
        panel = (ROOT / "apps/satou-desktop/ChatPanel.cs").read_text(
            encoding="utf-8")
        avatar = (ROOT / "apps/satou-desktop/AvatarForm.cs").read_text(
            encoding="utf-8")
        native = (ROOT / "apps/satou-desktop/ChatChoices.cs").read_text(
            encoding="utf-8")
        self.assertIn("CapriSuggestionChoicesReady?.Invoke(", panel)
        self.assertIn("TrySubmitSuggestedChoice(string sourceId, int index)", panel)
        self.assertIn("source.Id != sourceId", panel)
        self.assertIn("source.Choices.Any(choice => choice.OpenTool != ChatChoices.Tool.None)", panel)
        self.assertIn("SendQuestion(followUp, clearDraft: false)", panel)
        self.assertIn("chatPanel.CapriSuggestionChoicesReady += ShowCapriSuggestedChoices", avatar)
        self.assertIn("capriSuggestionButtonsEnabled", avatar)
        self.assertIn("GetCapriChoicePopup()", avatar)
        self.assertIn("if (sent) capriGuidedChoices?.Dismiss();", avatar)
        self.assertIn("Invitation.IsMatch(framing)", native)
        self.assertIn("!Instructions.IsMatch(framing)", native)
        self.assertIn("Tool.None", native)

    def test_independent_settings_closed_enum_and_child_env(self):
        settings_py = (ROOT / "satou/settings.py").read_text(encoding="utf-8")
        safe_cs = (ROOT / "apps/satou-desktop/SafeEnvSettings.cs").read_text(
            encoding="utf-8")
        settings_cs = (ROOT / "apps/satou-desktop/SettingsForm.cs").read_text(
            encoding="utf-8")
        launcher = (ROOT / "satou/desktop_bridge/voice_feed.py").read_text(
            encoding="utf-8")
        cli = (ROOT / "satou/cli.py").read_text(encoding="utf-8")
        for key in ("SATOU_CAPRI_EXPLANATION_BUTTONS",
                    "SATOU_CAPRI_SUGGESTION_BUTTONS"):
            self.assertIn(key, settings_py)
            self.assertIn(key, safe_cs)
            self.assertIn(key, settings_cs)
        self.assertIn('"SATOU_CAPRI_EXPLANATION_BUTTONS", True', settings_py)
        self.assertIn('"SATOU_CAPRI_SUGGESTION_BUTTONS", False', settings_py)
        self.assertIn('["SATOU_CAPRI_EXPLANATION_BUTTONS"] = "true"', safe_cs)
        self.assertIn('["SATOU_CAPRI_SUGGESTION_BUTTONS"] = "false"', safe_cs)
        self.assertIn("suggestion_buttons_enabled is True", launcher)
        self.assertIn('visual_options["suggestion_buttons_enabled"]', cli)
        # Fixed enum flag never changes authorization paths.
        gate = (ROOT / "satou/core/groq_chat_gateway_h39.py").read_text(
            encoding="utf-8")
        self.assertIn("if not cloud_text_allowed(text):", gate)
        self.assertIn('"qwen-local-privacy"', gate)


if __name__ == "__main__":
    unittest.main()
