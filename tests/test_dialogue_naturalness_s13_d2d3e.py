"""S13-D2D3E — opt-in natural reply prompt cues.

Tests verify system-prompt evidence boundaries and state transitions,
not nondeterministic claims about actual Ollama wording. All local
memory files are inside a temporary directory.
"""
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.memory.dialogue_naturalness import (
    _same_last_utterance, natural_activity_guidance,
)
from satou.settings import Settings


class NaturalStylePolicyTests(unittest.TestCase):
    def test_direct_activity_with_hint_has_single_question_limit(self):
        guide = natural_activity_guidance(
            "Aku lagi mengerjakan proyek Python.", hint_offered=True)
        self.assertIn("GAYA DIALOG NATURAL", guide)
        self.assertIn("MAKSIMAL SATU pertanyaan", guide)
        self.assertIn("Boleh menjawab TANPA pertanyaan", guide)
        self.assertIn("Hint inisiatif boleh dipakai atau diabaikan", guide)

    def test_activity_guidance_discourages_help_loops_and_false_memory(self):
        guide = natural_activity_guidance(
            "Aku lagi mengerjakan proyek Python.", hint_offered=True)
        self.assertIn("bukan sebagai tiket debugging", guide)
        self.assertIn("Jangan mengarang riwayat", guide)
        self.assertIn("beberapa hari terakhir", guide)
        self.assertIn("bahasa Indonesia sederhana", guide)
        self.assertIn("jangan menyimpulkan pengguna sibuk", guide.lower())

    def test_cooldown_and_repeat_discourage_semantic_paraphrases(self):
        history = [
            {"role": "user", "content": "Aku sedang mengerjakan proyek Python."},
            {"role": "assistant", "content": "Butuh bantuan debug?"},
        ]
        guide = natural_activity_guidance(
            "Aku sedang mengerjakan proyek Python.",
            history, hint_offered=False)
        self.assertIn("Tidak perlu menawarkan bantuan lagi", guide)
        self.assertIn("parafrasa", guide)
        self.assertIn("TANPA pertanyaan baru", guide)

    def test_repeat_help_offer_adds_privacy_safe_cooldown(self):
        history = [
            {"role": "user", "content": "Aku sedang mengerjakan proyek Python."},
            {"role": "assistant",
             "content": "Kalau butuh bantuan coding, aku siap bantu. "
                        "Proyek Rahasia Orion."},
        ]
        guide = natural_activity_guidance(
            "Aku sedang mengerjakan proyek Python.",
            history, hint_offered=False)
        self.assertIn("Tawaran bantuan SUDAH muncul", guide)
        self.assertNotIn("Orion", guide)
        self.assertNotIn("Proyek Rahasia", guide)

    def test_repeat_without_offer_does_not_claim_help_was_offered(self):
        history = [
            {"role": "user", "content": "Aku sedang mengerjakan proyek Python."},
            {"role": "assistant", "content": "Oke, semoga lancar."},
        ]
        guide = natural_activity_guidance(
            "Aku sedang mengerjakan proyek Python.",
            history, hint_offered=False)
        self.assertNotIn("Tawaran bantuan SUDAH muncul", guide)

    def test_unrelated_prior_help_not_used_for_cooldown(self):
        history = [
            {"role": "user", "content": "Aku sedang mengerjakan proyek Laravel."},
            {"role": "assistant", "content": "Kalau butuh bantuan, kabari."},
        ]
        guide = natural_activity_guidance(
            "Aku sedang mengerjakan proyek Python.",
            history, hint_offered=False)
        self.assertNotIn("Tawaran bantuan SUDAH muncul", guide)

    def test_no_hint_discourages_unrequested_followups(self):
        guide = natural_activity_guidance(
            "Aku lagi mengerjakan proyek Python.", hint_offered=False)
        self.assertIn("Tidak ada kesempatan inisiatif baru", guide)
        self.assertIn("jangan memulai pertanyaan proaktif", guide)

    def test_identical_activity_plus_prior_question_produces_no_repeat_signal(self):
        history = [
            {"role":"user", "content":"Aku sedang mengerjakan proyek Python."},
            {"role":"assistant", "content":"Proyek Orion? Apa perlu bantuan?"},
        ]
        repeat, asked = _same_last_utterance(
            "Aku sedang mengerjakan proyek Python.", history)
        self.assertEqual((repeat, asked), (True, True))
        guide = natural_activity_guidance(
            "Aku sedang mengerjakan proyek Python.", history,
            hint_offered=False)
        self.assertIn("SAMA dengan giliran sebelumnya", guide)
        self.assertIn("SUDAH mengandung pertanyaan", guide)
        self.assertNotIn("Orion", guide)
        self.assertNotIn("Apa perlu bantuan", guide)

    def test_exact_repeat_works_without_punctuation_or_case_change(self):
        repeated, asked = _same_last_utterance(
            "AKU sedang mengerjakan   proyek Python.",
            [{"role":"user", "content":"Aku sedang mengerjakan proyek Python."},
             {"role":"assistant", "content":"Oke."}])
        self.assertEqual((repeated, asked), (True, False))

    def test_unrelated_or_wrong_role_history_is_not_a_repeat(self):
        variants = (
            [],
            [{"role":"user", "content":"Aku sedang mengerjakan proyek Python."}],
            [{"role":"user", "content":"Aku sedang mengerjakan proyek Laravel."},
             {"role":"assistant", "content":"Apa tantangannya?"}],
            [{"role":"assistant", "content":"Aku sedang mengerjakan proyek Python."},
             {"role":"user", "content":"Apa tantangannya?"}],
            [{"role":"user", "content":"Aku sedang mengerjakan proyek Python."},
             {"role":"assistant", "content":None}],
        )
        for history in variants:
            with self.subTest(history=history):
                self.assertEqual(_same_last_utterance(
                    "Aku sedang mengerjakan proyek Python.", history),
                    (False, False))

    def test_questions_requests_private_and_nonactivities_do_not_receive_guidance(self):
        for text in (
            "Apa yang kamu ingat tentang proyekku?",
            "Tolong bantu aku debug Python.",
            "Aku sedang mengerjakan proyek rahasia.",
            "Aku sedang mengerjakan proyek Python, jangan diingat.",
            "Aku sedang mengerjakan proyek\nPython.",
            "Halo Satou!",
            "Aku dulu mengerjakan proyek Python.",
            "Aku mungkin lagi main Arknights.",
            "",
        ):
            with self.subTest(text=text):
                self.assertEqual(natural_activity_guidance(text), "")

    def test_correction_status_is_acknowledged_without_unprompted_question(self):
        guide = natural_activity_guidance("Aku tidak sibuk lagi.")
        self.assertIn("GAYA DIALOG NATURAL", guide)
        self.assertIn("Tidak ada kesempatan inisiatif baru", guide)

    def test_no_raw_history_or_project_names_copied_into_style_signal(self):
        marker = "SecretProjectOrionMarker"
        history = [
            {"role":"user", "content":"Aku lagi mengerjakan proyek Python."},
            {"role":"assistant", "content":f"Apa {marker} yang kamu kerjakan?"},
        ]
        hint = natural_activity_guidance(
            "Aku lagi mengerjakan proyek Python.", history)
        self.assertNotIn(marker, hint)
        self.assertNotIn("lagi mengerjakan proyek Python", hint)


class NaturalStyleAssistantTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        cfg = configure_character(Settings(
            data_dir=self.root, enable_cloud=False,
            initiative_mode="gentle", topic_tracking_enabled=True,
            topic_categories="projects,studies,work,coding,games",
            topic_retention_days=7, perception_enabled=False,
            memory_suggest_enabled=False, memory_conversational_enabled=False,
            memory_auto_save_enabled=False, companion_auto_capture=False,
            companion_memory=False, conversation_log=False,
            knowledge_enabled=False, profile=False,
        ), "satou")
        self.ai = Assistant(cfg)
        self.ai.local = Mock()
        self.ai.local.chat.return_value = "Ada yang ingin dibantu?"
        self.ai.local.chat_stream.side_effect = (
            lambda *a, **kw: iter(("Ada yang ", "ingin dibantu?")))

    def seed_project(self):
        tracker = self.ai._topic_tracker()
        yesterday, today = date.today()-timedelta(days=1), date.today()
        for day in (yesterday,today,today):
            tracker.observe("Aku sedang mengerjakan proyek.", today=day)

    def system_message(self):
        return self.ai.local.chat.call_args.args[1][0]["content"]

    def test_first_hint_then_second_same_prompt_gets_no_repeat_question_cue(self):
        self.seed_project()
        message = "Aku sedang mengerjakan proyek Python."
        self.ai.reply(message)
        first = self.system_message()
        self.assertIn("INISIATIF KONTEKSTUAL OPSIONAL", first)
        self.assertIn("GAYA DIALOG NATURAL", first)
        self.assertEqual(self.ai.initiative_stats()["hints_today"], 1)

        self.ai.local.chat.return_value = "Baik, lanjutkan saja."
        self.ai.reply(message)
        second = self.system_message()
        self.assertNotIn("INISIATIF KONTEKSTUAL OPSIONAL", second)
        self.assertIn("SUDAH mengandung pertanyaan", second)
        self.assertIn("Tidak ada kesempatan inisiatif baru", second)
        self.assertEqual(self.ai.initiative_stats()["hints_today"], 1)
        self.assertEqual(self.ai.initiative_stats()["turns"], 2)

    def test_old_project_name_withheld_even_in_repeated_turn(self):
        self.seed_project()
        self.ai.history = [
            {"role":"user", "content":"Aku sedang mengerjakan proyek Python."},
            {"role":"assistant", "content":"Proyek Orion? Kalau mau, aku bantu."},
        ]
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        msgs = self.ai.local.chat.call_args.args[1]
        self.assertEqual([m["role"] for m in msgs], ["system", "user"])
        self.assertIn("SUDAH mengandung pertanyaan", msgs[0]["content"])
        self.assertNotIn("Orion", str(msgs))

    def test_first_turn_without_multiday_history_is_not_forced_question(self):
        self.ai.reply("Aku lagi mengerjakan proyek Python.")
        system = self.system_message()
        self.assertNotIn("INISIATIF KONTEKSTUAL OPSIONAL", system)
        self.assertIn("Tidak ada kesempatan inisiatif baru", system)

    def test_mode_off_leaves_response_prompt_unchanged(self):
        self.ai.settings = replace(self.ai.settings, initiative_mode="off")
        self.ai.reply("Aku lagi mengerjakan proyek Python.")
        self.assertNotIn("GAYA DIALOG NATURAL", self.system_message())
        self.assertNotIn("Tidak ada kesempatan inisiatif baru",
                         self.system_message())

    def test_explicit_fast_and_cloud_override_do_not_inject_style(self):
        self.ai.reply("!fast Aku sedang mengerjakan proyek Python.")
        self.assertNotIn("GAYA DIALOG NATURAL", self.system_message())
        self.ai.settings = replace(self.ai.settings, enable_cloud=True)
        self.ai._free_cloud_chat = Mock(return_value=None)
        self.ai.reply("!cloud Aku sedang mengerjakan proyek Python.")
        self.assertNotIn("GAYA DIALOG NATURAL", self.system_message())

    def test_technical_question_still_uses_normal_help_prompt(self):
        self.ai.reply("Tolong bantu memperbaiki bug Python.")
        self.assertNotIn("GAYA DIALOG NATURAL", self.system_message())

    def test_explicit_no_save_turn_does_not_contact_model(self):
        answer, backend = self.ai.reply(
            "Aku sedang mengerjakan proyek Python, jangan diingat.")
        self.assertEqual(backend, "companion-privacy")
        self.ai.local.chat.assert_not_called()
        self.assertFalse((self.root/"initiative_cadence.db").exists())

    def test_canceled_voice_stream_still_no_new_history_or_quota(self):
        self.seed_project()
        iterator = self.ai.reply_stream("Aku sedang mengerjakan proyek Python.")
        self.assertEqual(next(iterator), "Ada yang ")
        sys_prompt = self.ai.local.chat_stream.call_args.args[1][0]["content"]
        self.assertIn("GAYA DIALOG NATURAL", sys_prompt)
        iterator.close()
        self.assertEqual(self.ai.history, [])
        self.assertFalse((self.root/"initiative_cadence.db").exists())

    def test_completed_stream_applies_same_cue_as_text(self):
        self.seed_project()
        result = "".join(self.ai.reply_stream(
            "Aku sedang mengerjakan proyek Python."))
        self.assertEqual(result, "Ada yang ingin dibantu?")
        stream_msgs = self.ai.local.chat_stream.call_args.args[1]
        self.assertIn("GAYA DIALOG NATURAL", stream_msgs[0]["content"])
        self.assertEqual(self.ai.initiative_stats()["hints_today"], 1)

    def test_no_new_model_calls_or_approved_memories(self):
        self.seed_project()
        self.ai.reply("Aku sedang mengerjakan proyek Python.")
        self.ai.local.chat.assert_called_once()
        self.assertEqual(self.ai._structured_store.list_entries("shared","satou"),[])
        self.assertEqual(self.ai.memory.list_facts("user"),[])
