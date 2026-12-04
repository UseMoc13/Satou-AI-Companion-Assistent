"""H39-B3.27c: offline grounded social-turn tests, no HTTP or OS access."""
import unittest
from types import SimpleNamespace

from satou.core.social_turn_policy_h39 import (
    public_turn_hint, social_reply_review, social_turn_type,
)
from satou.core.groq_dialogue_grounding_h39 import public_chat_persona
from satou.core.groq_chat_gateway_h39 import state, _bounded_messages, _persona


class FakeAI:
    def __init__(self, character="satou"):
        self.settings = SimpleNamespace(character_id=character)
        self.history = [{"role": "user", "content": "PRIVATE-LOCAL-HISTORY"}]
        self.memory = object()


class SocialTurnControlTests(unittest.TestCase):
    def test_actual_observed_user_turns_are_separated(self):
        cases = (
            ("Halo Satou.", "satou", "greeting"),
            ("Halo Satou.", "capri", "wrong_greeting"),
            ("Aku sedang bosan, temani aku ngobrol sebentar.", "satou", "boredom"),
            ("Aku sedang bosan, temani aku ngobrol sebentar.", "capri", "boredom"),
            ("Aku baru selesai mengerjakan tugas kuliah.", "satou", "shared_news"),
            ("Apa itu screenshot?", "satou", "ordinary"),
            ("Kenapa orang merasa bosan?", "satou", "ordinary"),
            ("Aku sedang bosan, tolong buka file catatan", "satou", "ordinary"),
            ("Aku ingin membuat desain model", "capri", "ordinary"),
        )
        for text, char, expected in cases:
            with self.subTest(text=text, char=char):
                self.assertEqual(social_turn_type(text, character_id=char), expected)

    def test_turn_policy_forbids_generic_question_or_topic_menu(self):
        for char in ("satou", "capri"):
            hint = public_turn_hint(
                "Aku sedang bosan, temani aku ngobrol sebentar.",
                character_id=char,
            )
            self.assertIn("satu obrolan mini", hint)
            # Verify the meaning, not the specific Indonesian negation word.
            self.assertTrue(
                "bukan bertanya balik" in hint.lower()
                or "jangan bertanya" in hint.lower()
            )
            self.assertIn("menu topik", hint)
        greeting = public_turn_hint("Halo Satou.", character_id="satou")
        self.assertIn("sapaan", greeting)
        self.assertIn("bisa dibantu", greeting)

    def test_wrong_character_has_strong_local_identity_guidance(self):
        hint = public_turn_hint("Halo Satou.", character_id="capri")
        self.assertIn("nama karakter lain", hint)
        self.assertIn("Koreksi", hint)
        self.assertNotIn("Halo Satou", hint)
        hint2 = public_turn_hint("Halo Capri!", character_id="satou")
        self.assertIn("Koreksi", hint2)

    def test_repetition_prevention_based_only_on_last_cloud_reply(self):
        previous = "Halo! Apa kabar hari ini? Ada yang bisa dibantu?"
        hint = public_turn_hint(
            "Aku sedang bosan, temani aku ngobrol sebentar.",
            character_id="satou", previous_assistant=previous,
        )
        self.assertIn("sebelumnya sudah bertanya", hint)
        self.assertNotIn(previous, hint)
        no_repeat = public_turn_hint(
            "Aku sedang bosan, temani aku ngobrol sebentar.",
            character_id="satou", previous_assistant="Hei, aku di sini.",
        )
        self.assertNotIn("sebelumnya sudah bertanya", no_repeat)

    def test_persona_never_quotes_local_or_cloud_history(self):
        for char in ("satou", "capri"):
            ai = FakeAI(char)
            state(ai).history = [
                {"role": "user", "content": "Halo"},
                {"role": "assistant", "content": "Apa kabar? CLOUD-ANSWER-MARKER"},
            ]
            prompt = "Aku sedang bosan, temani aku ngobrol sebentar."
            messages = _bounded_messages(ai, prompt)
            self.assertEqual(messages[0]["role"], "system")
            system = messages[0]["content"]
            self.assertLessEqual(len(system), 550)
            self.assertIn("sebelumnya sudah bertanya", system)
            self.assertNotIn("PRIVATE-LOCAL-HISTORY", str(messages))
            self.assertNotIn("CLOUD-ANSWER-MARKER", system)
            self.assertNotIn(prompt, system)
            self.assertEqual(messages[-1]["content"], prompt)
            self.assertEqual(len(messages), 4)

    def test_all_public_turn_personas_fit_provider_character_limit(self):
        samples = (
            "Halo Satou.", "Halo Capri!",
            "Aku sedang bosan, temani aku ngobrol sebentar.",
            "Aku baru selesai mengerjakan tugas kuliah.",
            "Apa itu screenshot?",
        )
        for char in ("satou", "capri"):
            for sample in samples:
                for previous in ("", "Apa kabar hari ini?"):
                    with self.subTest(char=char, sample=sample, previous=previous):
                        p = public_chat_persona(
                            char, latest_text=sample,
                            previous_assistant=previous)
                        self.assertLessEqual(len(p), 550)
                        self.assertIn(char.capitalize(), p)
                        self.assertIn("pertanyaan rutin", p)

    def test_sensitive_text_is_not_mirrored_in_public_hint(self):
        prompt = "Aku lagi bosan, nomor pribadi 99888776655"
        hint = public_turn_hint(prompt, character_id="capri")
        self.assertNotIn("99888776655", hint)
        self.assertLessEqual(len(public_chat_persona(
            "capri", latest_text=prompt)), 550)

    def test_offline_review_flags_observed_generic_responses(self):
        self.assertIn("multiple_questions", social_reply_review(
            "Aku sedang bosan, temani aku ngobrol sebentar.",
            "Mau bahas film? Atau game? Apa kabar?",
            character_id="satou",
        ))
        self.assertIn("generic_followup", social_reply_review(
            "Halo Satou.", "Halo! Ada yang bisa saya bantu?",
            character_id="satou",
        ))
        self.assertIn("missing_name_correction", social_reply_review(
            "Halo Satou.", "Hai! Apa kabar hari ini?",
            character_id="capri",
        ))
        self.assertEqual(social_reply_review(
            "Halo Satou.", "Hei! Capri di sini, siap dengerin ceritamu.",
            character_id="capri",
        ), ())

    def test_does_not_edit_or_block_unrelated_technical_replies(self):
        self.assertEqual(
            social_reply_review(
                "Apa itu screenshot?", "Screenshot adalah tangkapan layar.",
                character_id="satou",
            ), (),
        )
        self.assertEqual(social_turn_type("Halo", character_id="unknown"),
                         "ordinary")
        self.assertEqual(public_turn_hint("Halo", character_id="unknown"), "")


if __name__ == "__main__":
    unittest.main()
