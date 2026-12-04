"""H39-B3.28d: Qwen local-only grounding experiments, offline with no API."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.core.groq_chat_gateway_h39 import (
    cloud_text_allowed, handle_groq_command, process_local_only_turn,
    process_typed_turn, state, stop,
)
from satou.core.groq_personality_ab_h39 import CURRENT, persona_for
from satou.core.qwen_device_grounding_h39 import (
    fixed_device_grounding_hint,
    needs_device_grounding,
    review_qwen_device_claims,
    safe_device_grounding_status,
)


class LocalStub:
    base_url = "http://127.0.0.1:11434"

    def __init__(self, reply="Aku belum melihat layarmu. Screenshot adalah gambar layar."):
        self.reply = reply
        self.calls = []

    def chat(self, model, messages, **kwargs):
        self.calls.append((model, messages, kwargs))
        return self.reply


class FakeAI:
    def __init__(self, *, enabled=False, character="satou", reply=None):
        self.settings = SimpleNamespace(
            character_id=character,
            qwen_device_grounding_enabled=enabled,
            groq_chat_enabled=True,
            groq_public_concept_enabled=False,
            dual_model_chat_enabled=False,
        )
        self.local = LocalStub(
            reply or "Aku belum melihat layarmu. Screenshot adalah gambar layar."
        )
        self.history = [
            {"role": "user", "content": "PRIVATE-LOCAL-MEMORY"},
        ]
        self.memory = object()


class QwenDeviceGroundingTests(unittest.TestCase):
    def test_personal_device_query_selects_only_fixed_public_instruction(self):
        examples = (
            "Apa itu screenshot di layar saya?",
            "Apa yang muncul di layar saya?",
            "Coba lihat file saya.",
            "Bagaimana kamera saya?",
            "Apa yang ada di monitorku?",
        )
        for prompt in examples:
            with self.subTest(prompt=prompt):
                self.assertTrue(needs_device_grounding(prompt))
                hint = fixed_device_grounding_hint(prompt)
                self.assertIn("KONTEKS PERANGKAT", hint)
                self.assertIn("belum menerima bukti", hint)
                self.assertNotIn(prompt, hint)
        self.assertFalse(needs_device_grounding("Apa itu screenshot?"))
        self.assertFalse(needs_device_grounding("Bagaimana cara kerja kamera?"))
        self.assertFalse(needs_device_grounding("Halo Satou."))
        self.assertEqual(fixed_device_grounding_hint("Halo Satou."), "")

    def test_default_off_keeps_exact_previous_qwen_fallback_prompt(self):
        prompt = "Apa itu screenshot di layar saya?"
        ai = FakeAI(enabled=False)
        state(ai).active = True
        result, route = process_typed_turn(
            ai, prompt, cloud=lambda _: self.fail("Cloud called"),
        )
        self.assertEqual(route, "qwen-local-privacy")
        self.assertFalse(cloud_text_allowed(prompt))
        self.assertEqual(result, ai.local.reply)
        model, messages, opts = ai.local.calls[0]
        self.assertEqual(model, "qwen3.5:4b-q4_K_M")
        self.assertEqual(messages[0]["content"], persona_for(
            CURRENT, "satou", latest_text=prompt,
        ))
        self.assertEqual(messages[1]["content"], prompt)
        self.assertEqual(state(ai).qwen_grounding_reviews, 0)
        self.assertEqual(state(ai).last_qwen_grounding_flags, ())

    def test_opt_in_adds_public_hint_only_to_local_device_query(self):
        prompt = "Apa itu screenshot di layar saya?"
        for char in ("satou", "capri"):
            ai = FakeAI(enabled=True, character=char)
            state(ai).active = True
            result, route = process_typed_turn(
                ai, prompt, cloud=lambda _: self.fail("Cloud called"),
            )
            self.assertEqual(route, "qwen-local-privacy")
            self.assertEqual(result, ai.local.reply)
            model, messages, opts = ai.local.calls[0]
            self.assertIn(char.capitalize(), messages[0]["content"])
            self.assertIn("KONTEKS PERANGKAT", messages[0]["content"])
            self.assertIn("Jangan menebak", messages[0]["content"])
            self.assertNotIn(prompt, messages[0]["content"])
            self.assertNotIn("PRIVATE-LOCAL-MEMORY", str(messages))
            self.assertEqual(messages[1]["content"], prompt)
            self.assertEqual(opts["num_ctx"], 2048)
            self.assertEqual(opts["max_tokens"], 160)
            self.assertEqual(state(ai).qwen_grounding_reviews, 1)

    def test_opt_in_normal_social_chat_prompt_remains_unchanged(self):
        prompt = "Halo Satou."
        ai = FakeAI(enabled=True)
        state(ai).active = True
        process_typed_turn(
            ai, "Apa itu screenshot di layar saya?",
            cloud=lambda _: self.fail("Cloud called"),
        )
        # Preserve Groq network policy on normal nonprivate typed messages.
        captured = []
        reply, route = process_typed_turn(
            ai, prompt,
            cloud=lambda messages: (
                captured.append(messages)
                or {"answer": "Halo juga!", "total_tokens": 20}
            ),
        )
        self.assertEqual(route, "groq")
        self.assertEqual(reply, "Halo juga!")
        self.assertEqual(len(captured), 1)
        self.assertNotIn("KONTEKS PERANGKAT", str(captured))
        self.assertNotIn("PRIVATE-LOCAL-MEMORY", str(captured))

    def test_qwen_only_manual_chat_uses_same_grounding_without_cloud(self):
        ai = FakeAI(enabled=True)
        state(ai).active = False
        state(ai).local_only = True
        text = "Apa itu screenshot di layar saya?"
        response, route = process_local_only_turn(ai, text)
        self.assertEqual(route, "qwen-local-manual")
        self.assertEqual(response, ai.local.reply)
        self.assertIn("KONTEKS PERANGKAT", ai.local.calls[-1][1][0]["content"])

    def test_actual_owner_fallback_hallucination_patterns_flagged(self):
        prompt = "Apa itu screenshot di layar saya?"
        logged = (
            "Halo! Aku nggak bisa lihat layar HP kamu secara langsung. "
            "Kemungkinan besar hal tersebut karena fitur keamanan HP kamu sedang aktif. "
            "Kalau tombolnya muncul di pojok layar mungkin ada aplikasi yang merekam."
        )
        flags = review_qwen_device_claims(prompt, logged)
        self.assertIn("assumed_mobile_device", flags)
        self.assertIn("speculative_security_diagnosis", flags)
        observed_other = (
            "Screenshot itu gambar dari layar yang udah kita lihat barengan."
        )
        self.assertIn("unsupported_shared_screen",
                      review_qwen_device_claims(prompt, observed_other))
        observed_direct = "Aku sudah melihat layar kamu tadi."
        self.assertIn("unsupported_device_observation",
                      review_qwen_device_claims(prompt, observed_direct))

    def test_benign_lack_of_access_statement_is_not_false_direct_observation(self):
        prompt = "Apa itu screenshot di layar saya?"
        answer = (
            "Aku tidak bisa melihat layar kamu dari chat ini. "
            "Screenshot adalah gambar dari tampilan perangkat."
        )
        self.assertNotIn("unsupported_device_observation",
                         review_qwen_device_claims(prompt, answer))
        self.assertEqual(review_qwen_device_claims(
            "Apa itu screenshot?", "Aku melihat layar kamu."), ())

    def test_review_is_read_only_and_status_never_exposes_model_text(self):
        ai = FakeAI(
            enabled=True,
            reply="Aku sudah melihat layar kamu. Itu notifikasi keamanan.",
        )
        state(ai).active = True
        original = ai.local.reply
        reply, route = process_typed_turn(
            ai, "Apa itu screenshot di layar saya?",
            cloud=lambda _: self.fail("Cloud called"),
        )
        self.assertEqual(reply, original)
        self.assertEqual(route, "qwen-local-privacy")
        self.assertEqual(state(ai).qwen_grounding_reviews, 1)
        self.assertIn("unsupported_device_observation",
                      state(ai).last_qwen_grounding_flags)
        lines = []
        handle_groq_command("/groq-mode status", ai, emit=lines.append)
        status = lines[-1]
        self.assertIn("qwen_device_grounding=on", status)
        self.assertIn("qwen_grounding_reviews=1", status)
        self.assertIn("unsupported_device_observation", status)
        self.assertNotIn(original, status)
        self.assertNotIn("PRIVATE-LOCAL-MEMORY", status)
        self.assertEqual(safe_device_grounding_status(
            ("arbitrary-PRIVATE-USER-TEXT",)), "none")

    def test_offline_preview_never_contacts_provider(self):
        from scripts.preview_qwen_device_grounding_h39 import main
        lines = []
        with patch("urllib.request.urlopen",
                   side_effect=AssertionError("Network must stay off")):
            self.assertEqual(main(emit=lines.append), 0)
        self.assertIn("fixture_matches=4/4", lines[-1])
        self.assertIn("observed_claims_detected=true", lines[-1])
        self.assertNotIn("PRIVATE-LOCAL-MEMORY", "\\n".join(lines))

    def test_stop_purges_local_review_metadata(self):
        ai = FakeAI(enabled=True)
        state(ai).active = True
        process_typed_turn(
            ai, "Apa itu screenshot di layar saya?",
            cloud=lambda _: self.fail("Cloud called"),
        )
        self.assertEqual(state(ai).qwen_grounding_reviews, 1)
        stop(ai)
        self.assertEqual(state(ai).qwen_grounding_reviews, 0)
        self.assertEqual(state(ai).last_qwen_grounding_flags, ())
        self.assertEqual(ai.history[0]["content"], "PRIVATE-LOCAL-MEMORY")


if __name__ == "__main__":
    unittest.main()
