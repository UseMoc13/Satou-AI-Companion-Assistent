"""Synthetic tests; no live provider, private database or voice assets."""
import unittest
from types import SimpleNamespace
from threading import Event
from unittest.mock import Mock, patch
from satou.core.groq_chat_gateway_h39 import (
    state, process_typed_turn, process_local_only_turn,
    clear_history_after_external_answer, stop, reset,
)
from satou.core.capri_dialogue_focus_c2 import is_ambiguous_followup
from satou.memory.capri_fact_validation_c3a import review_memory_candidate
from satou.voice.emotional_delivery_h39ne1f3 import delivery_cue

class CompanionContextTests(unittest.TestCase):
    def setUp(self):
        self.ai = SimpleNamespace(settings=SimpleNamespace(character_id="capri"),
            local=SimpleNamespace(base_url="http://127.0.0.1:11434",
                                  chat=Mock(return_value="Ini jawaban lokal tentang contoh sintetis.")))
        self.session = state(self.ai)
        self.session.active = True
        self.cloud = Mock(return_value={"answer": "Jawaban publik singkat.", "total_tokens": 20})
        guard = patch("satou.core.capri_approved_context_h39ne1e7k.approved_capri_context", return_value="")
        guard.start()
        self.addCleanup(guard.stop)

    def local_turn(self):
        return process_typed_turn(self.ai, "Jelaskan database TEST-PRIVATE-ONLY", cloud=self.cloud)

    def test_private_followup_stays_local(self):
        self.assertEqual(self.local_turn()[1], "qwen-local-privacy")
        self.assertEqual(process_typed_turn(self.ai, "Jelaskan lagi!", cloud=self.cloud)[1], "qwen-local-context")
        self.cloud.assert_not_called()
        messages = self.ai.local.chat.call_args.args[1]
        self.assertEqual([x["role"] for x in messages], ["system", "user", "assistant", "user"])
        self.assertIn("TEST-PRIVATE-ONLY", messages[1]["content"])
        self.assertNotIn("TEST-PRIVATE-ONLY", messages[0]["content"])

    def test_public_topic_does_not_export_private_pair(self):
        self.local_turn()
        self.assertEqual(process_typed_turn(self.ai, "Apa itu pelangi?", cloud=self.cloud)[1], "groq")
        self.assertNotIn("TEST-PRIVATE-ONLY", str(self.cloud.call_args))
        self.assertIsNone(self.session.local_pair)

    def test_private_route_clears_cloud(self):
        self.session.history = [{"role": "user", "content": "Apa itu pelangi?"},
                                {"role": "assistant", "content": "Cahaya dibiaskan."}]
        self.local_turn()
        self.assertEqual(self.session.history, [])

    def test_external_answer_clears_context(self):
        self.local_turn()
        clear_history_after_external_answer(self.ai)
        self.assertIsNone(self.session.local_pair)
        self.assertEqual(process_typed_turn(self.ai, "Jelaskan lagi", cloud=self.cloud)[1],
                         "local-context-clarification")
        self.cloud.assert_not_called()

    def test_stop_and_reset(self):
        self.local_turn()
        stop(self.ai)
        self.assertIsNone(self.session.local_pair)
        process_local_only_turn(self.ai, "Apa itu pelangi?")
        self.assertIsNotNone(self.session.local_pair)
        reset(self.ai)
        self.assertIsNone(self.session.local_pair)

    def test_manual_local_followup(self):
        stop(self.ai)
        process_local_only_turn(self.ai, "Apa itu pelangi?")
        process_local_only_turn(self.ai, "Contohnya?")
        self.assertEqual(len(self.ai.local.chat.call_args.args[1]), 4)

    def test_cancelled_answer_not_retained(self):
        cancel = Event()
        def cancelled(*args, **kwargs):
            cancel.set()
            return "Jawaban dibatalkan."
        self.ai.local.chat.side_effect = cancelled
        self.assertEqual(process_typed_turn(self.ai, "Jelaskan database", cloud=self.cloud, cancel=cancel),
                         ("", "cancelled"))
        self.assertIsNone(self.session.local_pair)

    def test_oversize_local(self):
        self.ai.local.chat.return_value = "x" * 601
        self.local_turn()
        self.assertIsNone(self.session.local_pair)

    def test_oversize_cloud(self):
        self.session.history = [{"role": "user", "content": "Halo"},
                                {"role": "assistant", "content": "Hai."}]
        self.cloud.return_value["answer"] = "x" * 551
        process_typed_turn(self.ai, "Apa itu pelangi?", cloud=self.cloud)
        self.assertEqual(self.session.history, [])

    def test_revocation_orphan(self):
        self.session.last_memory_consent_digest = "old"
        self.session.history = [{"role": "user", "content": "Halo"},
                                {"role": "assistant", "content": "Hai."}]
        self.assertEqual(process_typed_turn(self.ai, "Jelaskan lagi", cloud=self.cloud)[1],
                         "local-context-clarification")
        self.cloud.assert_not_called()

    def test_followup_boundary(self):
        self.assertFalse(is_ambiguous_followup("Jelaskan lagi Python"))
        self.assertFalse(is_ambiguous_followup("jelaskan\nlagi"))
        self.assertTrue(is_ambiguous_followup("Jelaskan lebih detail!"))

    def test_voice_neutral_guards(self):
        for phrase in ("temanku sedih", "dia berhasil", 'kata "senang"', "apa arti sedih?",
                       "aku tidak lagi sedih", "seandainya aku berhasil"):
            self.assertEqual(delivery_cue(phrase), "neutral", phrase)
        self.assertEqual(delivery_cue("aku sedih"), "gentle")
        self.assertEqual(delivery_cue("hore berhasil"), "bright")

    def test_memory_uncertain_volatile(self):
        for phrase, reason in (("Aku belum yakin suka kopi", "uncertain_claim"),
                               ("Harga kopi hari ini mahal", "ephemeral_fact"),
                               ("Versi Python terkini", "ephemeral_fact")):
            self.assertEqual(review_memory_candidate("preference", phrase).reason, reason)
        self.assertFalse(review_memory_candidate("activity", "Hari ini aku lulus ujian").blocked)

    def test_changed_preference(self):
        result = review_memory_candidate("preference", "Aku sudah tidak suka kopi",
                                         (("preference", "Aku suka kopi"),))
        self.assertEqual(result.reason, "preference_conflict")
        self.assertFalse(result.cloud_share)
