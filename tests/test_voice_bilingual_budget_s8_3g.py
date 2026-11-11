"""S8.3-G: explicit bilingual speech guidance without truncating user requests."""
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace

from satou.voice.response_budget import voice_bilingual_guidance
from satou.core.assistant import Assistant


class BilingualGuidanceTests(unittest.TestCase):
    def test_explicit_id_en_request(self):
        text = "Jelaskan Python dalam bahasa Indonesia, then explain it in English."
        self.assertIn("dua bahasa", voice_bilingual_guidance(text))

    def test_indonesian_english_wording_variants(self):
        self.assertIn("dua bahasa", voice_bilingual_guidance(
            "Beri jawaban dalam bahasa Indonesia dan bahasa Inggris."
        ))
        self.assertIn("dua bahasa", voice_bilingual_guidance(
            "Explain first in Indonesian, then in English."
        ))
        self.assertIn("dua bahasa", voice_bilingual_guidance(
            "Jelaskan dalam BAHASA INDONESIA, kemudian in ENGLISH."
        ))

    def test_single_language_requests_do_not_trigger_bilingual(self):
        self.assertEqual(
            voice_bilingual_guidance("Please answer in English."), ""
        )
        self.assertEqual(
            voice_bilingual_guidance("Jawab dalam bahasa Indonesia."), ""
        )

    def test_unrequested_english_terms_are_ignored(self):
        self.assertEqual(voice_bilingual_guidance("Jelaskan Python dan JavaScript."), "")
        self.assertEqual(voice_bilingual_guidance("I can use English in coding."), "")
        self.assertEqual(voice_bilingual_guidance(""), "")

    def test_detailed_request_is_not_shortened(self):
        self.assertEqual(
            voice_bilingual_guidance("Jelaskan secara detail dalam bahasa Indonesia and in English."),
            "",
        )

    def test_stream_gets_guidance_but_original_token_limit(self):
        obj = Assistant.__new__(Assistant)
        obj.history = []
        obj.settings = SimpleNamespace(
            name="Satou", enable_cloud=False, chat_model="mock", fast_model="fast",
            companion_memory=False, memory_response_mode="direct",
            num_ctx=4096, max_tokens=128, voice_max_tokens=256,
            voice_concise_max_tokens=160, keep_alive="30m",
            profile=False, conversation_log=False,
        )
        obj.local = Mock()
        obj.local.chat_stream.return_value = iter(["Python adalah bahasa pemrograman."])
        obj.local.last_stats = {}
        obj._memory_context = Mock(return_value=[])
        obj._knowledge_context = Mock(return_value="")
        obj._save_stream_turn = Mock()
        request = "Jelaskan Python dalam bahasa Indonesia, then explain it in English."
        with patch("satou.core.assistant.route", return_value=("chat", request)), \
             patch("satou.core.assistant.system_prompt", return_value="Persona"):
            answer = "".join(obj.reply_stream(request))
        self.assertIn("Python", answer)
        args, kwargs = obj.local.chat_stream.call_args
        self.assertEqual(kwargs["max_tokens"], 256)
        self.assertTrue(any("dua bahasa" in message["content"] for message in args[1]))
        obj._save_stream_turn.assert_called_once()


if __name__ == "__main__":
    unittest.main()
