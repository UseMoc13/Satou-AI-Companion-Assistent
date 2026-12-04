"""H39-B3.27b: deterministic runtime identity, bounded persona and privacy."""
import unittest
from types import SimpleNamespace

from satou.core.groq_dialogue_grounding_h39 import (
    asks_current_model, locally_grounded_model_reply, public_chat_persona,
    GROQ_MODEL, QWEN_MODEL,
)
from satou.core.groq_chat_gateway_h39 import (
    state, process_typed_turn, process_local_only_turn, _bounded_messages,
    _local_fallback, _persona,
)


class NoNetworkLocal:
    base_url = "http://127.0.0.1:11434"
    def chat(self, *args, **kwargs):
        raise AssertionError("No local model should be called for runtime status")


class StubAI:
    def __init__(self, char="satou"):
        self.settings = SimpleNamespace(
            character_id=char, groq_chat_enabled=True,
            dual_model_chat_enabled=False, assistant_enabled=True,
        )
        self.local = NoNetworkLocal()


class DialogueGroundingTests(unittest.TestCase):
    def test_real_user_model_question_patterns_are_grounded(self):
        questions = (
            "Halo, sekarang kamu menggunakan model apa?",
            "sekarang kamu menggunakan model apa?",
            "Kamu pakai model apa?",
            "Model apa yang kamu gunakan sekarang?",
            "Model kamu apa?",
        )
        for question in questions:
            with self.subTest(question=question):
                self.assertTrue(asks_current_model(question))
        self.assertFalse(asks_current_model("Model apa yang bagus buat programming?"))
        self.assertFalse(asks_current_model("Jelaskan perbedaan model AI."))
        self.assertFalse(asks_current_model("Aku ingin membuat model 3D."))
        self.assertFalse(asks_current_model("Bisakah kamu jelaskan model database?"))

    def test_cloud_model_identity_answer_never_contacts_groq_or_ollama(self):
        for char in ("satou", "capri"):
            ai = StubAI(char)
            current = state(ai)
            current.active = True
            current.history.extend([
                {"role": "user", "content": "Halo"},
                {"role": "assistant", "content": "Hai"},
            ])
            before = list(current.history)
            def refuse_cloud(messages):
                self.fail("No request to Groq permitted for model status")
            answer, backend = process_typed_turn(
                ai, "Halo, sekarang kamu menggunakan model apa?",
                cloud=refuse_cloud, now=100,
            )
            self.assertEqual(backend, "local-runtime-status")
            self.assertIn(GROQ_MODEL, answer)
            self.assertIn(QWEN_MODEL, answer)
            self.assertEqual(before, current.history)

    def test_qwen_only_model_identity_answer_no_model_call(self):
        for char in ("satou", "capri"):
            ai = StubAI(char)
            state(ai).local_only = True
            answer, backend = process_local_only_turn(
                ai, "Halo, sekarang kamu menggunakan model apa?")
            self.assertEqual(backend, "local-runtime-status")
            self.assertIn("Qwen3.5 4B", answer)
            self.assertIn(QWEN_MODEL, answer)
            self.assertIn("Groq sedang nonaktif", answer)

    def test_runtime_answer_not_used_on_generic_technical_questions(self):
        self.assertIsNone(locally_grounded_model_reply(
            "Model apa yang bagus buat coding?", character_id="satou",
            route="groq"))
        self.assertIsNone(locally_grounded_model_reply(
            "Apa itu LLM?", character_id="satou", route="qwen-only"))
        self.assertIsNone(locally_grounded_model_reply(
            "Halo, sekarang kamu menggunakan model apa?",
            character_id="not-managed", route="groq"))
        self.assertIsNone(locally_grounded_model_reply(
            "Halo, sekarang kamu menggunakan model apa?",
            character_id="satou", route="legacy"))

    def test_distinct_personas_within_http_message_limit(self):
        for char in ("satou", "capri"):
            for text in ("Halo", "Aku sedang bosan, temani aku ngobrol sebentar."):
                with self.subTest(char=char, text=text):
                    ai = StubAI(char)
                    persona = _persona(ai, latest_text=text)
                    self.assertTrue(0 < len(persona) <= 550)
                    self.assertIn(char.capitalize(), persona)
                    self.assertIn("pertanyaan rutin", persona)
                    self.assertNotIn("GROQ_API_KEY", persona)
                    messages = _bounded_messages(ai, text)
                    self.assertEqual(messages[0]["content"], persona)
                    self.assertEqual(messages[-1]["content"], text)
                    self.assertEqual(len(messages), 2)
                    self.assertNotIn("tools", str(messages))
        self.assertNotEqual(public_chat_persona("satou"),
                            public_chat_persona("capri"))

    def test_style_hint_is_public_and_does_not_quote_private_text(self):
        content = "Aku bosan, kata rahasia yang tidak boleh tersimpan: sample-XYZ."
        hint = public_chat_persona("capri", latest_text=content)
        self.assertIn("bosan", hint)
        self.assertNotIn("sample-XYZ", hint)
        self.assertNotIn("kata rahasia", hint)
        self.assertLessEqual(len(hint), 550)
        self.assertNotIn("bosan", public_chat_persona("capri").split("memori pengguna.")[-1])

    def test_status_does_not_mutate_consent_or_permissions(self):
        ai = StubAI("satou")
        state(ai).active = True
        state(ai).last_failure = "rate_limited"
        old_failure = state(ai).last_failure
        answer, backend = process_typed_turn(
            ai, "Kamu pakai model apa?",
            cloud=lambda messages: self.fail("Remote call"),
        )
        self.assertEqual(backend, "local-runtime-status")
        self.assertEqual(state(ai).last_failure, old_failure)
        self.assertTrue(state(ai).active)
        self.assertFalse(hasattr(ai, "tool_permission"))


if __name__ == "__main__":
    unittest.main()
