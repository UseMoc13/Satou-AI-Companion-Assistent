"""S6g.3: advisory natural voice answers; no rewriting of STT or streamed text."""
from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.core.assistant import Assistant
from satou.voice.response_budget import VOICE_NATURALNESS_RULE


class NaturalVoiceReplyTests(unittest.TestCase):
    def make_assistant(self):
        assistant = Assistant.__new__(Assistant)
        assistant.history = []
        assistant.settings = SimpleNamespace(
            name="Satou", enable_cloud=False, chat_model="local-chat",
            fast_model="local-fast", companion_memory=False,
            memory_response_mode="direct", num_ctx=4096, max_tokens=128,
            voice_max_tokens=256, voice_concise_max_tokens=160,
            keep_alive="30m", profile=False, conversation_log=False,
        )
        assistant.local = Mock()
        assistant.local.chat_stream.return_value = iter(["Jawaban ", "asli."])
        assistant.local.last_stats = {}
        assistant._memory_context = Mock(return_value=[])
        assistant._knowledge_context = Mock(return_value="")
        assistant._save_stream_turn = Mock()
        return assistant

    def run_voice(self, text, *, concise=False):
        assistant = self.make_assistant()
        with patch("satou.core.assistant.route", return_value=("chat", text)), \
             patch("satou.core.assistant.system_prompt", return_value="Persona"):
            output = "".join(assistant.reply_stream(text, voice_concise=concise))
        return assistant, output

    def test_regular_streaming_voice_adds_advice_without_rewriting_reply(self):
        assistant, output = self.run_voice("Normalnya orang tidur jam berapa?")
        self.assertEqual(output, "Jawaban asli.")
        args, kw = assistant.local.chat_stream.call_args
        system_messages = [msg["content"] for msg in args[1] if msg["role"] == "system"]
        self.assertIn(VOICE_NATURALNESS_RULE, system_messages)
        self.assertTrue(any("durasi kebutuhan" in m for m in system_messages))
        self.assertTrue(any("aturan universal" in m for m in system_messages))
        self.assertEqual(kw["max_tokens"], 256)
        assistant._save_stream_turn.assert_called_once_with(
            "Normalnya orang tidur jam berapa?", "Jawaban asli."
        )

    def test_concise_mode_keeps_same_guidance_and_token_budget(self):
        assistant, output = self.run_voice("Apa itu JavaScript?", concise=True)
        self.assertEqual(output, "Jawaban asli.")
        args, kw = assistant.local.chat_stream.call_args
        self.assertTrue(any(m["content"] == VOICE_NATURALNESS_RULE for m in args[1]))
        self.assertTrue(any("Mode respons suara singkat" in m["content"] for m in args[1]))
        self.assertEqual(kw["max_tokens"], 160)

    def test_model_receives_exact_transcript_not_automatic_halo_correction(self):
        assistant, _ = self.run_voice("Alo Satou.")
        args, _ = assistant.local.chat_stream.call_args
        self.assertEqual(args[1][-1], {"role": "user", "content": "Alo Satou."})
        assistant._save_stream_turn.assert_called_once_with("Alo Satou.", "Jawaban asli.")

    def test_natural_guidance_is_advice_not_answer_validation(self):
        self.assertIn("Jangan mengarang", VOICE_NATURALNESS_RULE)
        self.assertIn("Jangan mengubah atau menebak", VOICE_NATURALNESS_RULE)


if __name__ == "__main__":
    unittest.main()
