"""D2A.1: test actual evidence use, not just SQLite round trips."""
from dataclasses import replace
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock

from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.memory.dialogue_recall import dialogue_recall_reply, dialogue_guidance
from satou.settings import Settings


QUESTION = "Apakah kamu masih ingat kata kode yang kita gunakan sebelumnya?"
APPLE = "Untuk tes percakapan ini, kata kode kita adalah apel hijau."
ORANGE = "Untuk tes percakapan ini, kata kode kita adalah jeruk biru."


def user(text):
    return {"role": "user", "content": text}


def ai(text):
    return {"role": "assistant", "content": text}


class DialogueRecallTests(unittest.TestCase):
    def test_quotes_user_even_when_old_assistant_denied_memory(self):
        history = [user(APPLE), ai("Aku tidak menyimpan memori."), user(QUESTION),
                   ai("Tidak ada catatan.")]
        result = dialogue_recall_reply(QUESTION, history)
        self.assertIn(APPLE, result)
        self.assertNotIn("Tidak ada catatan", result)

    def test_works_for_other_topics_and_english(self):
        self.assertIn("Jadwal latihan hari Rabu sore.", dialogue_recall_reply(
            "Apakah kamu ingat jadwal latihan sebelumnya?",
            [user("Jadwal latihan hari Rabu sore.")]))
        self.assertIn("blue notebook", dialogue_recall_reply(
            "Do you remember the notebook color we used before?",
            [user("The notebook color was blue notebook.")]))
    
    def test_latest_matching_statement_wins(self):
        self.assertIn("jeruk biru", dialogue_recall_reply(
            QUESTION, [user(APPLE), ai("OK"), user(ORANGE), ai("OK")]))

    def test_casual_recall_quotes_the_previous_user_message(self):
        statement = "Jadwal latihan pindah ke Jumat sore."
        for question in (
            "Masih inget jadwal latihan?",
            "Kamu inget nggak jadwal latihan kita",
            "Apa kamu masih inget soal jadwal latihan?",
            "Apakah kamu inget jadwal latihan",
            "Ingat nggak jadwal latihan?",
        ):
            with self.subTest(question=question):
                self.assertIn(statement, dialogue_recall_reply(question, [user(statement)]))

    def test_casual_recall_skips_reminders_and_unreliable_evidence(self):
        statement = "Jadwal latihan pernah diperiksa hari Jumat."
        for text in (
            "Ingat jadwal latihan.",
            "Kamu ingat untuk periksa jadwal latihan?",
            "Masih inget jadwal latihan.",
            "Masih inget jadwal latihan? Ubah jamnya.",
            "Masih inget password rahasia?",
        ):
            with self.subTest(text=text):
                self.assertIsNone(dialogue_recall_reply(text, [user(statement)]))
        question = "Masih inget jadwal latihan?"
        for history in (
            [user("Kamu masih  inget nggak jadwal latihan Jumat")],
            [user("Masih inget jadwal latihan Jumat")],
            [ai(statement)],
        ):
            self.assertIsNone(dialogue_recall_reply(question, history))

    def test_never_uses_assistant_claim_or_unrelated_user_question(self):
        for history in ([ai(APPLE)], [user(QUESTION)], [user("Aku suka Python.")],
                        [user("Apakah kata kode kita apel hijau?")]):
            self.assertIsNone(dialogue_recall_reply(QUESTION,history))

    def test_not_general_chat_or_sensitive_recall(self):
        for q in ("Apa itu kata kode?", "Halo", "Kamu ingat?", 
                  "Apakah kamu ingat password rahasia?"):
            self.assertIsNone(dialogue_recall_reply(q,[user(APPLE)]))

    def test_guidance_reports_active_context_without_claiming_persistence(self):
        self.assertIn("1 pesan pengguna",dialogue_guidance([user(APPLE),ai("OK")]))
        self.assertIn("Tidak ada pesan",dialogue_guidance([]))
        self.assertNotIn(APPLE,dialogue_guidance([user(APPLE)]))


class RestoredRecallTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.settings=configure_character(Settings(data_dir=Path(tmp.name),character_id="",
            conversation_log=False, companion_memory=False, companion_auto_capture=False,
            knowledge_enabled=False,enable_cloud=False,profile=False),"satou")
        self.ai=Assistant(self.settings)
        self.ai.local=Mock()
        self.ai.local.chat.return_value="Aku tidak memiliki memori."

    def test_actual_restarted_character_recall_direct_and_stream(self):
        self.ai.manage_character_context("satou","enable")
        self.ai.reply(APPLE)
        self.ai.activate_character(self.ai.prepare_character_switch("capri"))
        self.ai.manage_character_context("capri","enable")
        self.ai.reply(ORANGE)
        restarted=Assistant(self.settings)
        restarted.local=Mock()
        answer,backend=restarted.reply(QUESTION)
        self.assertIn(APPLE,answer)
        self.assertNotIn("jeruk biru",answer)
        self.assertEqual(backend,"companion-memory")
        restarted.local.chat.assert_not_called()
        restarted.activate_character(restarted.prepare_character_switch("capri"))
        answer="".join(restarted.reply_stream(QUESTION,threading.Event()))
        self.assertIn(ORANGE,answer)
        self.assertNotIn("apel hijau",answer)
        restarted.local.chat_stream.assert_not_called()

    def test_off_and_clear_do_not_reload_evidence(self):
        self.ai.reply(APPLE)
        self.assertEqual(Assistant(self.settings).history,[])
        self.ai.manage_character_context("satou","enable")
        self.ai.reply(APPLE)
        self.assertIsNotNone(self.ai._dialogue_recall(QUESTION))
        self.ai.manage_character_context("satou","clear")
        self.assertIsNone(self.ai._dialogue_recall(QUESTION))
        self.assertIsNone(Assistant(self.settings)._dialogue_recall(QUESTION))

    def test_casual_recall_after_restart_uses_latest_local_correction(self):
        before = "Jadwal latihan hari Rabu sore."
        corrected = "Ralat, jadwal latihan dipindah ke Jumat sore."
        capri_statement = "Jadwal latihan Capri hari Senin pagi."
        question = "Masih inget jadwal latihan?"
        self.ai.manage_character_context("satou", "enable")
        self.ai.reply(before)
        self.ai.reply(corrected)
        self.ai.activate_character(self.ai.prepare_character_switch("capri"))
        self.ai.manage_character_context("capri", "enable")
        self.ai.reply(capri_statement)

        restarted = Assistant(self.settings)
        restarted.local = Mock()
        answer, backend = restarted.reply(question)
        self.assertEqual(backend, "companion-memory")
        self.assertIn(corrected, answer)
        self.assertNotIn(before, answer)
        self.assertNotIn(capri_statement, answer)
        restarted.local.chat.assert_not_called()

        restarted.activate_character(restarted.prepare_character_switch("capri"))
        answer = "".join(restarted.reply_stream(question, threading.Event()))
        self.assertIn(capri_statement, answer)
        self.assertNotIn(corrected, answer)
        restarted.local.chat_stream.assert_not_called()

    def test_model_receives_real_history_and_explicit_context_guidance(self):
        self.ai.manage_character_context("satou","enable")
        self.ai.reply(APPLE)
        fresh=Assistant(self.settings)
        fresh.local=Mock()
        fresh.local.chat_stream.return_value=iter(["Baik."])
        self.assertEqual("".join(fresh.reply_stream("Ceritakan hal tadi.",threading.Event())),"Baik.")
        messages=fresh.local.chat_stream.call_args.args[1]
        self.assertIn(user(APPLE),messages)
        self.assertIn("1 pesan pengguna sebelumnya",messages[0]["content"])
        self.assertEqual(messages[-1],user("Ceritakan hal tadi."))

    def test_cloud_does_not_receive_restored_dialogue(self):
        self.ai.manage_character_context("satou","enable")
        self.ai.reply(APPLE)
        fresh=Assistant(replace(self.settings,enable_cloud=True,gemini_key="dummy",
                                gemini_free_project_confirmed=True))
        fresh.cloud=Mock()
        fresh.cloud.chat.return_value="Jawaban cloud."
        self.assertEqual("".join(fresh.reply_stream("!cloud Halo",threading.Event())),"Jawaban cloud.")
        messages=fresh.cloud.chat.call_args.args[0]
        self.assertNotIn(APPLE,str(messages))
        self.assertNotIn("pesan pengguna sebelumnya dalam riwayat aktif",str(messages))
        self.assertEqual(len(Assistant(self.settings).history),2)

    def test_cancelled_direct_recall_not_saved(self):
        self.ai.manage_character_context("satou","enable")
        self.ai.reply(APPLE)
        cancel=threading.Event()
        response=self.ai.reply_stream(QUESTION,cancel)
        self.assertIn(APPLE,next(response))
        cancel.set()
        self.assertEqual(list(response),[])
        self.assertEqual(len(Assistant(self.settings).history),2)


if __name__ == "__main__":
    unittest.main()
