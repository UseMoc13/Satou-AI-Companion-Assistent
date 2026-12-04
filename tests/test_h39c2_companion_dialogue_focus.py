"""H39-C2 — conversation focus and bounded history, offline tests.

No actual Groq, Ollama, Tavily, Supertonic or personal-memory access.
"""
import time
import unittest
from queue import Queue
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.core.capri_dialogue_focus_c2 import (
    dialogue_focus_hint, is_ambiguous_followup, orphan_followup_reply,
)
from satou.core.groq_personality_ab_h39 import (
    VARIANTS, compose_cloud_messages,
)
from satou.core.groq_chat_gateway_h39 import (
    clear_history_after_external_answer, process_typed_turn, state,
)
from satou.tools.capri_web_chat_h39ne1f14b import CapriWebChat
from satou.tools.web_search import SearchResult


class CompanionDialogueFocusTests(unittest.TestCase):
    def setUp(self):
        self.settings = SimpleNamespace(
            character_id="capri", capri_chat_speech_mode="guided",
            capri_web_search_mode="automatic", search_provider="tavily",
            tavily_api_key="fake-secret-test-only", web_search_results=3,
            web_search_timeout=10, assistant_enabled=True,
        )
        self.ai = SimpleNamespace(settings=self.settings)
        self.cancel = Event()
        self.history = [
            {"role": "user", "content": "Apa itu Python?"},
            {"role": "assistant", "content":
                "Python adalah bahasa pemrograman. "
                "Ia bisa dipakai untuk otomasi dan analisis data."},
        ]

    def test_followup_recognizes_exact_short_references_only(self):
        for prompt in (
            "Maksudnya?", "jelaskan lebih detail", "kenapa?",
            "contohnya?", "kesimpulannya?", "hasilnya?", "apa hasilnya", "jelaskan tentang yang tadi",
            "Coba jelaskan lebih detail tentang versi yang ditemukan",
        ):
            with self.subTest(prompt=prompt):
                self.assertTrue(is_ambiguous_followup(prompt))
        for prompt in (
            "Apa itu Python?", "Kenapa Python populer?",
            "Jelaskan PostgreSQL secara detail",
            "Aku merasa sedih hari ini",
        ):
            with self.subTest(prompt=prompt):
                self.assertFalse(is_ambiguous_followup(prompt))

    def test_short_followup_with_no_history_is_local_and_honest(self):
        current = state(self.ai)
        current.active = True
        called = Mock(side_effect=AssertionError("Cloud must not run"))
        answer, backend = process_typed_turn(
            self.ai, "Jelaskan lebih detail", cloud=called)
        self.assertEqual(backend, "local-context-clarification")
        self.assertIn("topik", answer)
        called.assert_not_called()
        self.assertEqual(current.history, [])

    def test_followup_reaches_groq_with_last_answer_and_fixed_focus(self):
        current = state(self.ai)
        current.active = True
        current.history[:] = list(self.history)
        captured = []

        def cloud(messages):
            captured.append(messages)
            return {"answer": "Python dapat dipakai untuk otomasi.", "total_tokens": 45}

        with patch(
            "satou.core.capri_approved_context_h39ne1e7k.approved_capri_context",
            return_value="",
        ):
            response, backend = process_typed_turn(
                self.ai, "Maksudnya?", cloud=cloud)
        self.assertEqual(backend, "groq")
        self.assertEqual(response, "Python dapat dipakai untuk otomasi.")
        self.assertEqual(captured[0][-3]["role"], "user")
        self.assertEqual(captured[0][-2], self.history[-1])
        self.assertIn("TERAKHIR", captured[0][0]["content"])
        self.assertNotIn("Python adalah bahasa pemrograman", captured[0][0]["content"])
        self.assertEqual(current.history[-1]["content"], response)

    def test_explicit_new_topic_must_not_have_followup_prompt(self):
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                messages = compose_cloud_messages(
                    variant, "capri", "Apa itu PostgreSQL?", self.history)
                self.assertIn("Definisi:", messages[0]["content"])
                self.assertTrue(
                    "BARU" in messages[0]["content"] or
                    "topik baru" in messages[0]["content"]
                )
                self.assertNotIn("Lanjutan:", messages[0]["content"])
                self.assertLessEqual(len(messages[0]["content"]), 550)

    def test_all_persona_variants_keep_context_cue_bounded(self):
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                messages = compose_cloud_messages(
                    variant, "capri", "Maksudnya?", self.history)
                self.assertEqual(len(messages), 4)
                system = messages[0]["content"]
                self.assertLessEqual(len(system), 550)
                self.assertTrue(
                    "TERAKHIR" in system or "Tetap pada topik" in system
                )
                self.assertNotIn("Ia bisa dipakai untuk otomasi", system)
                self.assertEqual(messages[-1]["content"], "Maksudnya?")

    def test_all_personas_keep_critical_not_always_agree_contract(self):
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                messages = compose_cloud_messages(
                    variant, "capri", "Apa itu Python?", [])
                prompt = messages[0]["content"]
                self.assertIn("Jangan asal setuju", prompt)
                self.assertIn("Hindari pertanyaan rutin", prompt)
                self.assertLessEqual(len(prompt), 550)

    def test_orphan_uses_no_device_or_memory_context(self):
        self.assertIsNotNone(orphan_followup_reply(
            "Jelaskan lebih detail", has_history=False))
        self.assertIsNone(orphan_followup_reply(
            "Jelaskan lebih detail", has_history=True))
        self.assertIsNone(orphan_followup_reply(
            "Jelaskan Python secara detail", has_history=False))
        self.assertIn("Definisi:", dialogue_focus_hint(
            "Apa itu Python?", has_history=False))

    def test_external_clear_preserves_optin_and_does_not_copy_tool_answer(self):
        current = state(self.ai)
        current.active = True
        current.history[:] = list(self.history)
        before = current.session_epoch
        clear_history_after_external_answer(self.ai)
        self.assertTrue(current.active)
        self.assertEqual(current.history, [])
        self.assertEqual(current.session_epoch, before + 1)
        # Multiple follow-up/tool replays without cloud turns are idempotent.
        clear_history_after_external_answer(self.ai)
        self.assertEqual(current.session_epoch, before + 1)

    def test_avatar_web_answer_clears_unrelated_cloud_context(self):
        from satou.voice.engine import VoiceEngine

        engine = object.__new__(VoiceEngine)
        engine.settings = self.settings
        engine.assistant = self.ai
        engine._visual_feed = Mock()
        engine.events = Queue()
        engine._capri_web_chat = CapriWebChat()
        engine._publish_guided_options = Mock()
        engine._await_confirmation_audio_idle = Mock(return_value=True)
        engine._speak_gui_answer = Mock()
        current = state(self.ai)
        current.active = True
        current.history[:] = list(self.history)
        search = Mock(return_value=[
            SearchResult(
                "Welcome to Python.org", "https://www.python.org/",
                "Latest: Python 3.15.2"),
        ])
        original = engine._capri_web_chat.reply
        with patch.object(
            engine._capri_web_chat, "reply",
            side_effect=lambda *args, **kwargs: original(
                *args, **kwargs, search=search),
        ):
            engine._process_gui_chat(
                "chat-c2-001", "Cari di internet versi Python terbaru",
                self.cancel, engine._visual_feed,
            )
        self.assertTrue(current.active)
        self.assertEqual(current.history, [])
        search.assert_called_once()
        engine._speak_gui_answer.assert_called_once()
        self.assertEqual(engine.events.get_nowait(), ("done", self.cancel))

    def test_f8_confirmed_public_voice_answer_clears_old_groq_context(self):
        from satou.voice.engine import VoiceEngine
        engine = object.__new__(VoiceEngine)
        self.settings.profile = False
        self.settings.voice_confirmation = True
        self.settings.stt_phrase_correction = False
        engine.settings = self.settings
        engine.assistant = self.ai
        engine.events = Queue()
        engine._visual_feed = Mock()
        engine._visual = Mock()
        engine._await_confirmation_audio_idle = Mock(return_value=True)
        engine._speak_gui_answer = Mock()
        engine._capri_web_chat = CapriWebChat()
        current = state(self.ai)
        current.active = True
        current.history[:] = list(self.history)
        search = Mock(return_value=[
            SearchResult(
                "Welcome to Python.org", "https://www.python.org/",
                "Latest: Python 3.15.2"),
        ])
        original = engine._capri_web_chat.reply
        with patch.object(
            engine._capri_web_chat, "reply",
            side_effect=lambda *args, **kwargs: original(
                *args, **kwargs, search=search),
        ):
            engine._process_turn(
                None, self.cancel,
                confirmed_text="cari di internet versi Python terbaru",
            )
        search.assert_called_once()
        self.assertTrue(current.active)
        self.assertEqual(current.history, [])
        engine._speak_gui_answer.assert_called_once()
        self.assertEqual(engine.events.get_nowait(), ("done", self.cancel))

    def test_local_avatar_dock_turn_invalidates_old_groq_topic(self):
        from satou.voice.engine import VoiceEngine
        engine = object.__new__(VoiceEngine)
        engine.settings = self.settings
        engine.assistant = self.ai
        engine._visual_feed = Mock()
        engine.events = Queue()
        engine._capri_web_chat = CapriWebChat()
        engine._publish_guided_options = Mock()
        engine._await_confirmation_audio_idle = Mock(return_value=True)
        engine._speak_gui_answer = Mock()

        current = state(self.ai)
        current.active = True
        current.history[:] = list(self.history)
        with (
            patch("satou.core.capri_avatar_presence_h39ne1f2.grounded_avatar_reply",
                  return_value=None),
            patch("satou.core.capri_dock_ack_h39ne1f4c.local_dock_ack",
                  return_value="Oke, aku nemenin di dock."),
        ):
            engine._process_gui_chat(
                "chat-c2-003", "aku duduk di dock",
                self.cancel, engine._visual_feed)
        self.assertTrue(current.active)
        self.assertEqual(current.history, [])
        self.assertEqual(
            engine._visual_feed.publish_result.call_args.args[1],
            "Oke, aku nemenin di dock.")
        self.assertEqual(engine.events.get_nowait(), ("done", self.cancel))

    def test_hasilnya_after_model_reply_reuses_last_model_answer(self):
        from satou.voice.engine import VoiceEngine
        engine = object.__new__(VoiceEngine)
        engine.settings = self.settings
        engine._visual_feed = Mock()
        engine.events = Queue()
        engine._capri_web_chat = CapriWebChat()
        engine._publish_guided_options = Mock()
        engine._await_confirmation_audio_idle = Mock(return_value=True)
        engine._speak_gui_answer = Mock()
        engine._capri_recent_model_answer = (
            "Python adalah bahasa pemrograman. "
            "Jadi, Python berguna untuk otomasi.",
            time.monotonic(),
        )
        engine._process_gui_chat(
            "chat-c2-002", "Hasilnya?",
            self.cancel, engine._visual_feed,
        )
        visible = engine._visual_feed.publish_result.call_args.args[1]
        self.assertIn("Python berguna untuk otomasi", visible)
        self.assertEqual(engine.events.get_nowait(), ("done", self.cancel))


if __name__ == "__main__":
    unittest.main()
