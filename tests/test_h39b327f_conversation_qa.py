"""H39-B3.27f: no-network QA aggregation, privacy and A/B isolation."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.core.groq_chat_gateway_h39 import (
    handle_groq_command, process_typed_turn, state, stop,
)
from satou.evaluation.groq_conversation_quality_h39 import (
    audit_social_turn, safe_quality_summary,
)


class LocalStub:
    base_url = "http://127.0.0.1:11434"
    def __init__(self):
        self.calls = []
    def chat(self, model, messages, **kwargs):
        self.calls.append((model, messages))
        return "Qwen offline."


class FakeAI:
    def __init__(self, char="satou"):
        self.settings = SimpleNamespace(
            character_id=char, groq_chat_enabled=True,
            groq_personality_ab_enabled=True,
            dual_model_chat_enabled=False,
            assistant_enabled=True, companion_enabled=True,
        )
        self.local = LocalStub()
        self.history = [{"role": "user", "content": "LOCAL-HISTORY-PRIVATE"}]
        self.memory = object()


class DialogueQATests(unittest.TestCase):
    def test_observed_generic_greeting_is_detected(self):
        prompt = "Halo Satou."
        for reply in ("Halo! Ada yang bisa saya bantu hari ini?",
                      "Hai! Ada cerita apa?",
                      "Hai! Ada apa yang bisa kukomplainin hari ini?"):
            with self.subTest(reply=reply):
                flags = audit_social_turn(
                    prompt, reply, character_id="satou")
                self.assertIn("generic_greeting_question", flags)

    def test_boredom_repeated_topic_questions_are_detected(self):
        prompt = "Aku sedang bosan, temani aku ngobrol sebentar."
        samples = (
            "Tentu, siap jadi teman ngobrol. Ada cerita seru atau topik yang lagi pikiran?",
            "Tentu! Kamu mau ngobrol tentang apa aja? Mungkin hobi, film, atau kuliah?",
            "Ada topik tertentu yang pengen kamu bahas, atau mau sekadar cerita?",
        )
        for text in samples:
            with self.subTest(text=text):
                self.assertIn("generic_topic_question", audit_social_turn(
                    prompt, text, character_id="satou",
                ))

    def test_single_idea_requested_but_list_of_three_detected(self):
        prompt = "Coba teruskan obrolan tadi dengan satu ide menarik."
        reply = ("Oke, tiga pilihan:\n"
                 "1. Makanan misteri\n"
                 "2. Kamera mini\n"
                 "3. Rekomendasi buku\n"
                 "Pilih salah satu!")
        flags = audit_social_turn(prompt, reply, character_id="satou")
        self.assertIn("multiple_ideas_for_single_request", flags)
        self.assertNotIn("multiple_ideas_for_single_request",
                         audit_social_turn(
                             prompt, "Coba bikin cerita berantai.",
                             character_id="satou"))

    def test_unrequested_help_on_shared_news_is_detected(self):
        flags = audit_social_turn(
            "Aku baru selesai mengerjakan tugas kuliah.",
            "Wah, selamat! Aku bisa membantu dengan ide atau ngecek struktur tulisan.",
            character_id="capri",
        )
        self.assertIn("unsolicited_help_offer", flags)
        self.assertNotIn("unsolicited_help_offer", audit_social_turn(
            "Aku baru selesai mengerjakan tugas kuliah.",
            "Selamat! Semoga bisa istirahat.",
            character_id="capri",
        ))

    def test_technical_and_private_mentions_are_not_scored_as_social(self):
        cases = (
            ("Apa itu screenshot?", "Apa itu screenshot? Ini tangkapan layar."),
            ("Tolong jelaskan API", "Ada yang bisa saya bantu tentang API?"),
        )
        for prompt, reply in cases:
            self.assertEqual(audit_social_turn(
                prompt, reply, character_id="satou"), ())

    def test_flags_are_read_only_and_do_not_rewrite_groq_response(self):
        ai = FakeAI()
        state(ai).active = True
        reply = "Ada cerita seru atau topik yang lagi pikiran?"
        seen = []
        def cloud(messages):
            seen.append(messages)
            return {"answer": reply, "total_tokens": 120}
        output, backend = process_typed_turn(
            ai, "Aku sedang bosan, temani aku ngobrol sebentar.",
            cloud=cloud, now=100,
        )
        self.assertEqual(output, reply)
        self.assertEqual(backend, "groq")
        self.assertEqual(len(seen), 1)
        self.assertEqual(state(ai).qa_reviewed_turns, 1)
        self.assertIn("generic_topic_question", state(ai).last_social_flags)
        self.assertEqual(state(ai).qa_token_sum, 120)
        self.assertEqual(state(ai).qa_known_token_turns, 1)

    def test_aggregate_survives_next_good_turn_and_status_is_private(self):
        ai = FakeAI()
        state(ai).active = True
        process_typed_turn(
            ai, "Halo Satou.",
            cloud=lambda m: {"answer": "Hai! Ada cerita apa?",
                             "total_tokens": 35},
        )
        process_typed_turn(
            ai, "Aku sedang bosan, temani aku ngobrol sebentar.",
            cloud=lambda m: {"answer": "Bayangkan seekor kucing kecil jadi pilot pesawat.",
                             "total_tokens": 45},
        )
        self.assertEqual(state(ai).last_social_flags, ())
        self.assertEqual(state(ai).qa_reviewed_turns, 2)
        self.assertEqual(state(ai).qa_flag_counts["generic_greeting_question"], 1)
        lines = []
        handle_groq_command("/groq-mode status", ai, emit=lines.append)
        message = lines[-1]
        self.assertIn("social_flags=none", message)
        self.assertIn("qa_reviewed=2", message)
        self.assertIn("qa_flags=generic_greeting_question:1", message)
        self.assertIn("qa_token_sum=80", message)
        self.assertIn("qa_token_turns=2", message)
        self.assertNotIn("LOCAL-HISTORY-PRIVATE", message)
        self.assertNotIn("cerita apa", message)
        self.assertNotIn("kucing", message)

    def test_variant_switch_resets_qa_but_not_rate_cooldown(self):
        ai = FakeAI()
        state(ai).active = True
        process_typed_turn(
            ai, "Halo Satou.",
            cloud=lambda m: {"answer": "Hai! Ada cerita apa?",
                             "total_tokens": 55},
        )
        state(ai).cooldown_until = 900
        result = []
        handle_groq_command("/groq-style C", ai, emit=result.append)
        self.assertEqual(state(ai).cooldown_until, 900)
        self.assertEqual(state(ai).qa_reviewed_turns, 0)
        self.assertEqual(state(ai).qa_token_sum, 0)
        self.assertEqual(state(ai).qa_flag_counts, {})
        self.assertEqual(state(ai).history, [])
        self.assertEqual(ai.history[0]["content"], "LOCAL-HISTORY-PRIVATE")

    def test_fallback_and_direct_status_do_not_add_qa_turns(self):
        ai = FakeAI()
        state(ai).active = True
        process_typed_turn(
            ai, "Apa itu screenshot?",
            cloud=lambda m: self.fail("Cloud called"),
        )
        process_typed_turn(
            ai, "Halo, sekarang kamu menggunakan model apa?",
            cloud=lambda m: self.fail("Cloud called"),
        )
        self.assertEqual(state(ai).qa_reviewed_turns, 0)
        self.assertEqual(state(ai).qa_token_sum, 0)
        self.assertEqual(len(ai.local.calls), 1)

    def test_api_rate_limit_does_not_add_successful_qa_turn(self):
        from satou.providers.groq_preview_h39 import GroqPreviewError
        ai = FakeAI()
        state(ai).active = True
        def limited(messages):
            raise GroqPreviewError("rate_limited", http_status=429)
        output, backend = process_typed_turn(
            ai, "Halo", cloud=limited, now=100,
        )
        self.assertEqual(backend, "qwen-local-rate_limited")
        self.assertEqual(state(ai).qa_reviewed_turns, 0)
        self.assertEqual(state(ai).qa_flag_counts, {})

    def test_stop_clears_all_anonymous_qa_data(self):
        ai = FakeAI()
        state(ai).active = True
        process_typed_turn(
            ai, "Halo Satou.",
            cloud=lambda m: {"answer": "Hai! Ada cerita apa?",
                             "total_tokens": 22},
        )
        stop(ai)
        self.assertEqual(state(ai).qa_reviewed_turns, 0)
        self.assertEqual(state(ai).qa_flag_counts, {})
        self.assertEqual(state(ai).qa_token_sum, 0)

    def test_summary_is_safe_allowlist(self):
        self.assertEqual(
            safe_quality_summary({"generic_greeting_question": 2}),
            "generic_greeting_question:2",
        )
        self.assertEqual(
            safe_quality_summary({"UNTRUSTED_USER_CHAT": 99, "topic_menu": 1}),
            "topic_menu:1",
        )
        self.assertEqual(safe_quality_summary({}), "none")


if __name__ == "__main__":
    unittest.main()
