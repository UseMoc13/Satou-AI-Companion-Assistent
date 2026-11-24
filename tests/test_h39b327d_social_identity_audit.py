"""H39-B3.27d: offline regression for narrow identity reply and audit flags."""
import unittest
from types import SimpleNamespace

from satou.core.social_turn_policy_h39 import (
    local_character_identity_reply, social_reply_review, social_turn_type,
)
from satou.core.groq_chat_gateway_h39 import (
    state, process_typed_turn, handle_groq_command, stop,
)


class MockOllama:
    base_url = "http://127.0.0.1:11434"
    def __init__(self):
        self.calls = 0
    def chat(self, model, messages, **kwargs):
        self.calls += 1
        return "Jawaban lokal."


class MockAI:
    def __init__(self, character="satou"):
        self.settings = SimpleNamespace(character_id=character)
        self.local = MockOllama()
        self.history = [{"role": "user", "content": "LOCAL-SECRET-DO-NOT-UPLOAD"}]


class IdentityAuditTests(unittest.TestCase):
    def test_capri_wrong_name_greeting_local_no_remote_or_user_name_history(self):
        ai = MockAI("capri")
        state(ai).active = True

        def no_cloud(messages):
            self.fail("Incorrect identity greeting must never reach cloud")

        reply, backend = process_typed_turn(
            ai, "Halo Satou.", cloud=no_cloud, now=100,
        )
        self.assertEqual(backend, "local-character-identity")
        self.assertIn("Capri", reply)
        self.assertIn("bukan Satou", reply)
        self.assertFalse("Satou" in str(state(ai).history))
        self.assertEqual(ai.local.calls, 0)
        self.assertEqual(state(ai).history, [])

        observed = []
        def cloud(messages):
            observed.extend(messages)
            return {"answer": "Mantap, kamu sudah selesai!", "total_tokens": 18}
        reply, backend = process_typed_turn(
            ai, "Aku baru selesai mengerjakan tugas kuliah.",
            cloud=cloud, now=101,
        )
        self.assertEqual(backend, "groq")
        self.assertNotIn("Halo Satou.", str(observed))
        self.assertNotIn("LOCAL-SECRET-DO-NOT-UPLOAD", str(observed))
        self.assertEqual(observed[0]["role"], "system")
        self.assertIn("Capri", observed[0]["content"])

    def test_satou_wrong_name_greeting_corrects_capri(self):
        ai = MockAI("satou")
        state(ai).active = True
        reply, backend = process_typed_turn(
            ai, "Halo Capri!", cloud=lambda messages: self.fail("cloud request"))
        self.assertEqual(backend, "local-character-identity")
        self.assertIn("Satou", reply)
        self.assertIn("bukan Capri", reply)

    def test_correct_greeting_remains_groq(self):
        ai = MockAI("satou")
        state(ai).active = True
        calls = []
        def cloud(messages):
            calls.append(messages)
            return {"answer": "Halo! Senang kamu datang.", "total_tokens": 18}
        reply, backend = process_typed_turn(ai, "Halo Satou.", cloud=cloud)
        self.assertEqual(backend, "groq")
        self.assertEqual(len(calls), 1)
        self.assertEqual(state(ai).history[0]["content"], "Halo Satou.")

    def test_wrong_greeting_is_strict_narrow_match(self):
        self.assertIsNone(local_character_identity_reply(
            "Halo Satou, tolong jelaskan teknologi AI", character_id="capri"))
        self.assertIsNone(local_character_identity_reply(
            "Halo Satou, password saya rahasia", character_id="capri"))
        self.assertIsNone(local_character_identity_reply(
            "Apa itu Satou?", character_id="capri"))
        self.assertEqual(social_turn_type(
            "Halo Satou, aku sedang mengerjakan tugas", character_id="capri"),
            "ordinary")
        self.assertIsNone(local_character_identity_reply(
            "Halo Satou.", character_id="satou"))

    def test_private_text_rejected_before_identity(self):
        ai = MockAI("capri")
        state(ai).active = True
        reply, backend = process_typed_turn(
            ai, "Halo Satou, password rahasia",
            cloud=lambda messages: self.fail("Cloud received private message"),
        )
        self.assertEqual(backend, "qwen-local-privacy")
        self.assertEqual(ai.local.calls, 1)

    def test_quality_flags_read_only_on_real_cloud_result(self):
        ai = MockAI("satou")
        state(ai).active = True
        def cloud(messages):
            return {"answer": "Bosan ya? Kalau mau, kita ngobrol tentang film atau game? "
                    "Mau yang mana?", "total_tokens": 44}
        reply, backend = process_typed_turn(
            ai, "Aku sedang bosan, temani aku ngobrol sebentar.",
            cloud=cloud, now=100,
        )
        self.assertEqual(backend, "groq")
        self.assertIn("film atau game", reply)
        self.assertIn("topic_menu", state(ai).last_social_flags)
        self.assertIn("multiple_questions", state(ai).last_social_flags)
        status = []
        handle_groq_command("/groq-mode status", ai, emit=status.append)
        self.assertIn("social_flags=", status[0])
        self.assertIn("topic_menu", status[0])
        self.assertNotIn(reply, status[0])
        self.assertNotIn("LOCAL-SECRET-DO-NOT-UPLOAD", status[0])

    def test_good_reply_has_no_quality_flags(self):
        ai = MockAI("satou")
        state(ai).active = True
        process_typed_turn(
            ai, "Aku sedang bosan, temani aku ngobrol sebentar.",
            cloud=lambda messages: {
                "answer": "Kita bisa membayangkan bagaimana rasanya punya "
                          "seekor kucing kecil yang jadi penjelajah angkasa.",
                "total_tokens": 30,
            },
        )
        self.assertEqual(state(ai).last_social_flags, ())
        status = []
        handle_groq_command("/groq-mode status", ai, emit=status.append)
        self.assertIn("social_flags=none", status[0])

    def test_opt_out_clears_last_flags(self):
        ai = MockAI("capri")
        state(ai).active = True
        state(ai).last_social_flags = ("topic_menu",)
        stop(ai)
        self.assertEqual(state(ai).last_social_flags, ())
        status = []
        handle_groq_command("/groq-mode status", ai, emit=status.append)
        self.assertIn("social_flags=none", status[0])

    def test_observed_satou_capri_responses_are_flagged_without_rewrites(self):
        prompt = "Aku sedang bosan, temani aku ngobrol sebentar."
        observed_satou = (
            "Bosan, ya? Kalau mau, kita ngobrol tentang film yang baru "
            "kamu tonton atau musik yang lagi hits? Bisa juga cerita soal kuliah."
        )
        observed_capri = (
            "Mulai cerita tentang kucing yang suka menulis novel atau "
            "bagaimana pizza bisa jadi guru kehidupan?"
        )
        self.assertIn("topic_menu", social_reply_review(
            prompt, observed_satou, character_id="satou"))
        self.assertIn("topic_menu", social_reply_review(
            prompt, observed_capri, character_id="capri"))

    def test_review_flags_never_rewrite_reply(self):
        bad_reply = "Bosan? Kalau mau, kita bahas film atau game? Atau musik?"
        flags = social_reply_review(
            "Aku sedang bosan, temani aku ngobrol sebentar.",
            bad_reply, character_id="satou",
        )
        self.assertIn("topic_menu", flags)
        self.assertIn("multiple_questions", flags)
        self.assertEqual(bad_reply, "Bosan? Kalau mau, kita bahas film atau game? Atau musik?")


if __name__ == "__main__":
    unittest.main()
