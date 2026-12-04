"""S13-D2D3F.3: no conflicting initiative instructions for activity reports."""
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.memory.dialogue_intent import compatible_initiative_guidance
from satou.settings import Settings


class InitiativeCompatibilityTests(unittest.TestCase):
    def test_activity_reframes_optional_hint_without_questions(self):
        hint = ("projects",
                "INISIATIF KONTEKSTUAL OPSIONAL: boleh menambahkan "
                "MAKSIMAL SATU pertanyaan singkat.")
        text = compatible_initiative_guidance(
            "Aku sedang mengerjakan proyek Python.", hint)
        self.assertIn("INISIATIF KONTEKSTUAL OPSIONAL", text)
        self.assertIn("Tidak perlu pertanyaan", text)
        self.assertNotIn("MAKSIMAL SATU pertanyaan", text)

    def test_explicit_request_keeps_original_hint(self):
        hint = ("projects", "Hint ini hanya untuk pengujian.")
        self.assertEqual(
            compatible_initiative_guidance(
                "Aku sedang mengerjakan proyek Python, bisa bantu?", hint),
            hint[1])

    def test_tentative_perception_keeps_uncertainty_without_raw_history(self):
        hint = ("projects",
                "Old project Orion. "
                "Kesan latar SEMENTARA, tidak terkonfirmasi: "
                "Mungkin sedang sibuk mengerjakan proyek. "
                "Jangan menganggap pasti. "
                "MAKSIMAL SATU pertanyaan singkat yang natural.")
        aligned = compatible_initiative_guidance(
            "Aku sedang mengerjakan proyek Python.", hint)
        self.assertIn("Kesan latar SEMENTARA", aligned)
        self.assertIn("Mungkin sedang sibuk", aligned)
        self.assertIn("tidak terkonfirmasi", aligned)
        self.assertNotIn("Orion", aligned)
        self.assertNotIn("MAKSIMAL SATU pertanyaan", aligned)

    def test_fake_unrecognized_perception_not_reflected(self):
        hint = ("projects",
                "Kesan latar SEMENTARA, tidak terkonfirmasi: "
                "Orion proyek pribadi tersimpan.")
        aligned = compatible_initiative_guidance(
            "Aku sedang mengerjakan proyek Python.", hint)
        self.assertNotIn("Orion", aligned)
        self.assertNotIn("Kesan latar SEMENTARA", aligned)

    def test_none_yields_no_hint(self):
        self.assertEqual(compatible_initiative_guidance(
            "Aku sedang mengerjakan proyek Python.", None), "")

    def test_activity_hint_does_not_copy_prior_project_details(self):
        hint = ("projects",
                "INISIATIF KONTEKSTUAL OPSIONAL: proyek lama Orion Rahasia")
        aligned = compatible_initiative_guidance(
            "Aku sedang mengerjakan proyek Python.", hint)
        self.assertNotIn("Orion Rahasia", aligned)
        self.assertNotIn("proyek lama", aligned)


class InitiativePromptParityTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        settings = configure_character(Settings(
            data_dir=Path(tmp.name), enable_cloud=False,
            initiative_mode="gentle", topic_tracking_enabled=True,
            companion_memory=False, companion_auto_capture=False,
            memory_suggest_enabled=False,
            memory_conversational_enabled=False,
            memory_auto_save_enabled=False, conversation_log=False,
            knowledge_enabled=False, perception_enabled=False,
            profile=False,
        ), "satou")
        self.ai = Assistant(settings)
        self.ai.local = Mock()
        self.ai.local.chat.return_value = "Oke, semoga lancar."
        self.ai.local.chat_stream.side_effect = (
            lambda *args, **kw: iter(("Oke, ", "semoga lancar.")))
        tracker = self.ai._topic_tracker()
        today = date.today()
        for day in (today - timedelta(days=1), today, today):
            tracker.observe("Aku sedang mengerjakan proyek.", today=day)

    def test_text_hint_respects_activity_policy(self):
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        system = self.ai.local.chat.call_args.args[1][0]["content"]
        self.assertIn("INISIATIF KONTEKSTUAL OPSIONAL", system)
        self.assertIn("KEBIJAKAN RESPONS AKTIVITAS", system)
        self.assertNotIn("MAXIMAL SATU pertanyaan singkat", system)
        self.assertNotIn("MAKSIMAL SATU pertanyaan singkat yang natural", system)
        self.assertEqual(self.ai.initiative_stats()["hints_today"], 1)

    def test_stream_hint_respects_activity_policy(self):
        out = "".join(self.ai.reply_stream("Aku sedang mengerjakan proyek Python."))
        system = self.ai.local.chat_stream.call_args.args[1][0]["content"]
        self.assertIn("INISIATIF KONTEKSTUAL OPSIONAL", system)
        self.assertIn("KEBIJAKAN RESPONS AKTIVITAS", system)
        self.assertNotIn("MAKSIMAL SATU pertanyaan singkat yang natural", system)
        self.assertEqual(out, "Oke, semoga lancar.")


if __name__ == "__main__":
    unittest.main()
