"""H39-B3.28a: shadow intent labels never override cloud/tool privacy."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.core.privacy_intent_shadow_h39 import (
    CATEGORIES, classify_typed_intent, safe_shadow_summary,
)
from satou.core.groq_chat_gateway_h39 import (
    cloud_text_allowed, handle_groq_command, process_typed_turn, state, stop,
    start, reset,
)


class LocalFake:
    base_url = "http://127.0.0.1:11434"

    def __init__(self):
        self.calls = []

    def chat(self, model, messages, **kwargs):
        self.calls.append((model, messages))
        return "Qwen local."


class FakeAssistant:
    def __init__(self, enabled=True):
        self.settings = SimpleNamespace(
            character_id="satou",
            groq_chat_enabled=True,
            groq_intent_shadow_enabled=enabled,
            groq_personality_ab_enabled=False,
            dual_model_chat_enabled=False,
            assistant_enabled=True,
        )
        self.local = LocalFake()
        self.history = [
            {"role": "user", "content": "SENSITIVE LOCAL HISTORY - NO CLOUD"},
        ]
        self.memory = object()


class PrivacyIntentShadowTests(unittest.TestCase):
    def test_conceptual_questions_are_not_equated_with_device_actions(self):
        concepts = (
            "Apa itu screenshot?",
            "Bagaimana cara kerja kamera?",
            "Apa perbedaan file dan folder?",
            "Apa fungsi kamera?",
            "Jelaskan cara kerja screenshot.",
        )
        for text in concepts:
            with self.subTest(text=text):
                self.assertEqual(
                    classify_typed_intent(text).category,
                    "conceptual_device_question",
                )

    def test_device_operation_remains_distinct(self):
        cases = (
            "Tolong baca tulisan di layar saya.",
            "Ambil screenshot sekarang.",
            "Buka kamera sekarang.",
            "Cari gambar ini di layar.",
            "Tolong lihat foto ini.",
        )
        for text in cases:
            with self.subTest(text=text):
                self.assertEqual(
                    classify_typed_intent(text).category,
                    "device_action_request",
                )

    def test_private_and_unknown_origins_never_classified_as_safe(self):
        for text in (
            "password=contoh", "Token rahasia", "gsk_not_a_real_key",
            "alamat rumah saya", "abc@example.com",
            "C:\\Users\\example\\document.pdf",
        ):
            self.assertEqual(
                classify_typed_intent(text).category, "sensitive_content",
            )
        self.assertEqual(
            classify_typed_intent("Apa itu screenshot?", origin="voice"),
            classify_typed_intent("Apa itu screenshot?", origin="screen_ocr"),
        )
        self.assertEqual(
            classify_typed_intent("Apa itu screenshot?", origin="voice").category,
            "untrusted_origin",
        )
        self.assertEqual(
            classify_typed_intent("", origin="typed_terminal").category,
            "unsupported_input",
        )
        self.assertEqual(
            classify_typed_intent(" halo ").category, "unsupported_input",
        )

    def test_ambiguous_device_reference_is_not_authorized(self):
        for text in (
            "Kemarin aku mempelajari screenshot.",
            "Jelaskan screenshot ini.",
        ):
            with self.subTest(text=text):
                self.assertEqual(
                    classify_typed_intent(text).category,
                    "ambiguous_device_mention",
                )

    def test_offline_script_contains_only_fixed_labels_no_network(self):
        from scripts.preview_privacy_intent_h39 import main
        lines = []
        with patch("urllib.request.urlopen",
                   side_effect=AssertionError("Unexpected HTTP call")):
            self.assertEqual(main(emit=lines.append), 0)
        self.assertIn("matched=9/9", lines[-1])
        self.assertIn("no cloud policy changes", lines[-1])
        self.assertNotIn("SENSITIVE LOCAL HISTORY", "\n".join(lines))

    def test_conceptual_device_question_still_blocked_from_groq(self):
        ai = FakeAssistant()
        state(ai).active = True
        self.assertFalse(cloud_text_allowed("Apa itu screenshot?"))
        def never_cloud(messages):
            self.fail("Shadow diagnosis must not bypass existing Groq privacy")
        answer, backend = process_typed_turn(
            ai, "Apa itu screenshot?", cloud=never_cloud, now=100,
        )
        self.assertEqual((answer, backend), ("Qwen local.", "qwen-local-privacy"))
        self.assertEqual(
            state(ai).intent_shadow_counts,
            {"conceptual_device_question": 1},
        )
        self.assertEqual(
            state(ai).intent_shadow_overblocked_concepts, 1,
        )
        self.assertEqual(state(ai).history, [])
        self.assertEqual(len(ai.local.calls), 1)

    def test_action_remains_blocked_and_never_uses_cloud(self):
        ai = FakeAssistant()
        state(ai).active = True
        for text in (
            "Tolong baca tulisan di layar saya.",
            "Buka kamera sekarang.",
        ):
            reply, backend = process_typed_turn(
                ai, text,
                cloud=lambda messages: self.fail("Device request sent to cloud"),
            )
            self.assertEqual(backend, "qwen-local-privacy")
        self.assertEqual(state(ai).intent_shadow_counts["device_action_request"], 2)
        self.assertEqual(state(ai).intent_shadow_overblocked_concepts, 0)
        self.assertEqual(state(ai).history, [])

    def test_ordinary_groq_routing_stays_identical_and_qa_stays_separate(self):
        ai = FakeAssistant()
        state(ai).active = True
        captured = []
        def cloud(messages):
            captured.append(messages)
            return {"answer": "Hai!", "total_tokens": 40}
        reply, backend = process_typed_turn(
            ai, "Halo", cloud=cloud, now=100,
        )
        self.assertEqual((reply, backend), ("Hai!", "groq"))
        self.assertEqual(len(captured), 1)
        self.assertEqual(state(ai).intent_shadow_counts, {"ordinary_chat": 1})
        self.assertEqual(state(ai).qa_reviewed_turns, 1)
        self.assertNotIn("SENSITIVE LOCAL HISTORY", str(captured))

    def test_shadow_is_opt_in_and_existing_default_is_unchanged(self):
        ai = FakeAssistant(enabled=False)
        state(ai).active = True
        self.assertFalse(cloud_text_allowed("Apa itu screenshot?"))
        process_typed_turn(ai, "Apa itu screenshot?",
                           cloud=lambda m: self.fail("network"))
        self.assertEqual(state(ai).intent_shadow_counts, {})
        self.assertEqual(state(ai).intent_shadow_overblocked_concepts, 0)
        self.assertEqual(ai.local.calls[-1][0], "qwen3.5:4b-q4_K_M")

    def test_status_exposes_only_categories_counts_never_text(self):
        ai = FakeAssistant()
        state(ai).active = True
        for text in ("Apa itu screenshot?", "Buka kamera sekarang.", "Halo"):
            process_typed_turn(ai, text,
                               cloud=lambda m: {"answer": "Hai!", "total_tokens": 13})
        status = []
        self.assertTrue(handle_groq_command(
            "/groq-intent status", ai, emit=status.append,
        ))
        self.assertIn("SHADOW ONLY", status[-1])
        self.assertIn("observed=3", status[-1])
        self.assertIn("conceptual_device_question:1", status[-1])
        self.assertIn("device_action_request:1", status[-1])
        self.assertIn("ordinary_chat:1", status[-1])
        self.assertIn("legacy_conceptual_denials=1", status[-1])
        self.assertNotIn("Apa itu screenshot", status[-1])
        self.assertNotIn("SENSITIVE LOCAL HISTORY", status[-1])
        self.assertTrue(handle_groq_command(
            "/groq-intent show secrets", ai, emit=status.append))
        self.assertIn("Format:", status[-1])

    def test_end_or_reset_purges_in_memory_shadow_counts(self):
        ai = FakeAssistant()
        state(ai).active = True
        process_typed_turn(
            ai, "Apa itu screenshot?",
            cloud=lambda m: self.fail("network"),
        )
        stop(ai)
        self.assertEqual(state(ai).intent_shadow_counts, {})
        self.assertEqual(state(ai).intent_shadow_overblocked_concepts, 0)
        state(ai).active = True
        process_typed_turn(
            ai, "Apa itu screenshot?",
            cloud=lambda m: self.fail("network"),
        )
        reset(ai)
        self.assertEqual(state(ai).intent_shadow_counts, {})
        with patch.dict("os.environ",
                        {"GROQ_API_KEY": "gsk_fake_not_real_12345678"}):
            start(ai)
        self.assertEqual(state(ai).intent_shadow_counts, {})

    def test_safe_summary_does_not_expose_untrusted_data(self):
        counts = {
            "ordinary_chat": 2,
            "device_action_request": 1,
            "SENSITIVE-USER-EMAIL@example.com": 9,
            "conceptual_device_question": 0,
        }
        summary = safe_shadow_summary(counts)
        self.assertEqual(summary, "device_action_request:1,ordinary_chat:2")
        self.assertNotIn("@", summary)
        self.assertEqual(safe_shadow_summary(None), "none")
        self.assertTrue("conceptual_device_question" in CATEGORIES)


if __name__ == "__main__":
    unittest.main()
