"""S13-D2D3F.1 — conservative pre-generation intent classification tests.

No local Ollama, cloud, microphone, or persisted user memory is required.
"""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.memory.dialogue_intent import (
    activity_response_policy, classify_dialogue_intent,
)
from satou.settings import Settings


class IntentClassificationTests(unittest.TestCase):
    def test_plain_updates_receive_activity_policy(self):
        for utterance in (
            "Aku sedang mengerjakan proyek Python.",
            "Aku lagi main Arknights.",
            "Saya sedang belajar Python.",
        ):
            with self.subTest(utterance=utterance):
                self.assertEqual(classify_dialogue_intent(utterance),
                                 "activity_update")
                self.assertIn("JANGAN menawarkan bantuan",
                              activity_response_policy(utterance))

    def test_explicit_requests_and_questions_bypass_activity_policy(self):
        for utterance in (
            "Aku sedang mengerjakan proyek Python, bisa bantu?",
            "Tolong bantu debugging kode Python.",
            "Bagaimana cara memperbaiki bug Python?",
            "Aku sedang mengerjakan proyek Python. Ada saran?",
        ):
            with self.subTest(utterance=utterance):
                self.assertEqual(classify_dialogue_intent(utterance),
                                 "explicit_request")
                self.assertEqual(activity_response_policy(utterance), "")

    def test_private_and_ambiguous_inputs_are_never_intercepted(self):
        for utterance in (
            "Aku sedang mengerjakan proyek rahasia.",
            "Aku sedang mengerjakan proyek Python, jangan diingat.",
            "Aku sedang mengerjakan proyek\nPython.",
            "Halo Satou!",
            "Aku pernah mengerjakan proyek Python.",
        ):
            with self.subTest(utterance=utterance):
                self.assertEqual(classify_dialogue_intent(utterance), "other")
                self.assertEqual(activity_response_policy(utterance), "")


class IntentIntegrationTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        settings = configure_character(Settings(
            data_dir=Path(td.name), enable_cloud=False,
            initiative_mode="gentle", profile=False,
            companion_memory=False, companion_auto_capture=False,
            memory_auto_save_enabled=False, memory_suggest_enabled=False,
            memory_conversational_enabled=False, conversation_log=False,
            knowledge_enabled=False, perception_enabled=False,
            topic_tracking_enabled=True,
        ), "satou")
        self.ai = Assistant(settings)
        self.ai.local = Mock()
        self.ai.local.chat.return_value = "Oke, semoga lancar."
        self.ai.local.chat_stream.side_effect = (
            lambda *args, **kwargs: iter(("Oke, ", "semoga lancar.")))

    def test_text_system_prompt_has_intent_policy(self):
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        prompt = self.ai.local.chat.call_args.args[1][0]["content"]
        self.assertIn("KEBIJAKAN RESPONS AKTIVITAS", prompt)
        self.assertIn("JANGAN mengajukan pertanyaan", prompt)

    def test_explicit_help_not_restricted(self):
        self.ai.reply("Aku sedang mengerjakan proyek Python, bisa bantu?")
        prompt = self.ai.local.chat.call_args.args[1][0]["content"]
        self.assertNotIn("KEBIJAKAN RESPONS AKTIVITAS", prompt)

    def test_stream_uses_same_policy_without_rewriting(self):
        output = "".join(self.ai.reply_stream(
            "Aku sedang mengerjakan proyek Python."))
        prompt = self.ai.local.chat_stream.call_args.args[1][0]["content"]
        self.assertIn("KEBIJAKAN RESPONS AKTIVITAS", prompt)
        self.assertEqual(output, "Oke, semoga lancar.")

    def test_mode_off_remains_unchanged(self):
        self.ai.settings = replace(self.ai.settings, initiative_mode="off")
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        prompt = self.ai.local.chat.call_args.args[1][0]["content"]
        self.assertNotIn("KEBIJAKAN RESPONS AKTIVITAS", prompt)

    def test_topic_tracking_opt_out_disables_policy(self):
        self.ai.settings = replace(self.ai.settings,
                                   topic_tracking_enabled=False)
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        prompt = self.ai.local.chat.call_args.args[1][0]["content"]
        self.assertNotIn("KEBIJAKAN RESPONS AKTIVITAS", prompt)


if __name__ == "__main__":
    unittest.main()
