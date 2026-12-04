"""S6g.4: narrow spoken-clock recognition and prevent generic sleep-topic bleed."""
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.tools.clock import local_clock_reply
from satou.core.assistant import Assistant
from satou.voice.response_budget import voice_sleep_guidance, VOICE_SLEEP_GUIDANCE


class ClockTypoTests(unittest.TestCase):
    def test_observed_misrecognition_uses_computer_clock(self):
        now = datetime(2026, 11, 10, 22, 17, tzinfo=timezone.utc)
        for text in ("Jam terapa sekarang ya?", "Jam berapa sekarang ya?",
                     "Jam berapa ya?", "Sekarang jam berapa ya?"):
            with self.subTest(text=text):
                self.assertEqual(
                    local_clock_reply(text, now),
                    "Menurut jam komputer ini, sekarang pukul 22:17.",
                )

    def test_clock_does_not_intercept_other_subjects(self):
        for text in ("Normalnya orang tidur jam berapa?",
                     "Jam terapa aku tidur sekarang ya?",
                     "Jam berapa aku berangkat?",
                     "Apa yang terjadi jam 10?",
                     "Kenapa jam komputer salah?",
                     "Jam terapa sekarang, Pak."):
            with self.subTest(text=text):
                self.assertIsNone(local_clock_reply(text))

    def test_stream_clock_never_contacts_ollama(self):
        a = Assistant.__new__(Assistant)
        a.settings = SimpleNamespace(
            enable_cloud=False, companion_memory=False,
            conversation_log=False, name="Satou",
        )
        a.history = []
        a.local = Mock()
        a.memory = Mock()
        a._save_stream_turn = Mock()
        answer = list(a.reply_stream("Jam terapa sekarang ya?"))
        self.assertEqual(len(answer), 1)
        self.assertIn("Menurut jam komputer ini, sekarang pukul", answer[0])
        a.local.chat_stream.assert_not_called()
        a._save_stream_turn.assert_called_once()


class TopicGuidanceTests(unittest.TestCase):
    def test_sleep_rule_is_explicit_only(self):
        self.assertEqual(voice_sleep_guidance("Jam terapa sekarang ya?"), "")
        self.assertEqual(voice_sleep_guidance("Apa itu JavaScript?"), "")
        self.assertEqual(voice_sleep_guidance("Halo Satou."), "")
        self.assertEqual(voice_sleep_guidance("Normalnya orang tidur jam berapa?"), VOICE_SLEEP_GUIDANCE)

    def test_clock_like_non_sleep_question_does_not_receive_sleep_topic(self):
        a = Assistant.__new__(Assistant)
        a.settings = SimpleNamespace(
            name="Satou", enable_cloud=False, chat_model="local-chat",
            fast_model="local-fast", companion_memory=False,
            memory_response_mode="direct", num_ctx=4096, max_tokens=128,
            voice_max_tokens=256, voice_concise_max_tokens=160,
            keep_alive="30m", profile=False, conversation_log=False,
        )
        a.history = []
        a.local = Mock()
        a.local.chat_stream.return_value = iter(["Jawaban."])
        a.local.last_stats = {}
        a._memory_context = Mock(return_value=[])
        a._knowledge_context = Mock(return_value="")
        a._save_stream_turn = Mock()
        # A time-adjacent question that deliberately must go to the LLM.
        q = "Kenapa jam komputer salah?"
        with patch("satou.core.assistant.route", return_value=("chat", q)), \
             patch("satou.core.assistant.system_prompt", return_value="Persona"):
            self.assertEqual("".join(a.reply_stream(q)), "Jawaban.")
        messages = a.local.chat_stream.call_args.args[1]
        self.assertFalse(any("durasi kebutuhan tidur" in m["content"] for m in messages))


if __name__ == "__main__":
    unittest.main()
