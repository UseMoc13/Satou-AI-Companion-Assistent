"""S6b voice brevity is opt-in and never trims streamed tokens/audio."""
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.voice.response_budget import voice_budget, CONCISE_VOICE_RULE, is_explicit_detailed_request, voice_list_guidance
from satou.core.assistant import Assistant
from satou.voice.engine import VoiceEngine


class VoiceBudgetRulesTests(unittest.TestCase):
    def test_default_retains_existing_voice_budget(self):
        self.assertEqual(voice_budget(256, 160, enabled=False), 256)

    def test_concise_mode_respects_both_limits(self):
        self.assertEqual(voice_budget(256, 160, enabled=True), 160)
        self.assertEqual(voice_budget(80, 160, enabled=True), 80)

    def test_invalid_limits_rejected(self):
        with self.assertRaises(ValueError):
            voice_budget(0, 160, enabled=True)
        with self.assertRaises(ValueError):
            voice_budget(256, 10, enabled=True)

    def test_explicit_detail_detection_is_narrow(self):
        self.assertTrue(is_explicit_detailed_request("Jelaskan 3 manfaat Python secara detail."))
        self.assertTrue(is_explicit_detailed_request("Explain this step by step"))
        self.assertTrue(is_explicit_detailed_request("Tolong jelaskan secara lengkap"))
        self.assertFalse(is_explicit_detailed_request("Aku sedang bermain Hollow Knight"))
        self.assertFalse(is_explicit_detailed_request("Halo, Satou"))

    def test_counted_list_guidance_respects_number(self):
        hint = voice_list_guidance("Jelaskan 3 manfaat Python secara singkat.")
        self.assertIn("tepat 3 manfaat", hint)
        self.assertIn("butir terpisah", hint)
        self.assertIn("tepat 2 contoh", voice_list_guidance("Berikan dua contoh database"))
        self.assertEqual(voice_list_guidance("Halo Satou"), "")
        self.assertEqual(voice_list_guidance("Jelaskan manfaat Python"), "")

    def test_prompt_does_not_demand_truncation_of_explicit_details(self):
        self.assertIn("mendetail", CONCISE_VOICE_RULE)
        self.assertIn("Jangan mengarang fakta", CONCISE_VOICE_RULE)


class ConciseAssistantStreamTests(unittest.TestCase):
    def assistant(self):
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
        obj.local.chat_stream.return_value = iter(["Halo ", "teman."])
        obj.local.last_stats = {}
        obj._memory_context = Mock(return_value=[])
        obj._knowledge_context = Mock(return_value="")
        obj._save_stream_turn = Mock()
        return obj

    def test_concise_stream_uses_prompt_and_token_limit(self):
        obj = self.assistant()
        with patch("satou.core.assistant.route", return_value=("chat", "Tolong sapa aku")), \
             patch("satou.core.assistant.system_prompt", return_value="Persona"):
            output = "".join(obj.reply_stream("Tolong sapa aku", voice_concise=True))
        self.assertEqual(output, "Halo teman.")
        args, kw = obj.local.chat_stream.call_args
        self.assertEqual(kw["max_tokens"], 160)
        self.assertTrue(any("Mode respons suara singkat" in m["content"] for m in args[1]))
        obj._save_stream_turn.assert_called_once_with("Tolong sapa aku", "Halo teman.")

    def test_counted_voice_prompt_adds_list_instruction(self):
        obj = self.assistant()
        request = "Jelaskan 3 manfaat Python secara singkat."
        with patch("satou.core.assistant.route", return_value=("chat", request)), \
             patch("satou.core.assistant.system_prompt", return_value="Persona"):
            output = "".join(obj.reply_stream(request, voice_concise=True))
        self.assertEqual(output, "Halo teman.")
        args, kw = obj.local.chat_stream.call_args
        self.assertEqual(kw["max_tokens"], 160)
        self.assertTrue(any("tepat 3 manfaat" in m["content"] for m in args[1]))

    def test_explicit_detail_uses_original_voice_budget(self):
        obj = self.assistant()
        request = "Jelaskan 3 manfaat Python secara detail."
        with patch("satou.core.assistant.route", return_value=("chat", request)), \
             patch("satou.core.assistant.system_prompt", return_value="Persona"):
            output = "".join(obj.reply_stream(request, voice_concise=True))
        self.assertEqual(output, "Halo teman.")
        args, kw = obj.local.chat_stream.call_args
        self.assertEqual(kw["max_tokens"], 256)
        self.assertTrue(any("Mode respons suara singkat" in m["content"] for m in args[1]))

    def test_default_stream_retains_256_and_no_extra_prompt(self):
        obj = self.assistant()
        with patch("satou.core.assistant.route", return_value=("chat", "Tolong sapa aku")), \
             patch("satou.core.assistant.system_prompt", return_value="Persona"):
            output = "".join(obj.reply_stream("Tolong sapa aku"))
        self.assertEqual(output, "Halo teman.")
        args, kw = obj.local.chat_stream.call_args
        self.assertEqual(kw["max_tokens"], 256)
        self.assertFalse(any("Mode respons suara singkat" in m["content"] for m in args[1]))

    def test_cancellation_does_not_commit_turn(self):
        obj = self.assistant()
        cancelled = threading.Event()
        cancelled.set()
        self.assertEqual(list(obj.reply_stream("Tolong sapa aku", cancelled, voice_concise=True)), [])
        obj.local.chat_stream.assert_not_called()
        obj._save_stream_turn.assert_not_called()


if __name__ == "__main__":
    unittest.main()
