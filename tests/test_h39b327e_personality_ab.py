"""H39-B3.27e: offline A/B/C parity, consent, continuity, fallback tests."""
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.core.groq_personality_ab_h39 import (
    CURRENT, CHARACTER_FIRST, CONTEXT_AWARE, VARIANTS, normalize_variant,
    persona_for, history_message_cap, compose_cloud_messages,
)
from satou.core.groq_dialogue_grounding_h39 import public_chat_persona
from satou.core.groq_chat_gateway_h39 import (
    state, handle_groq_command, process_typed_turn, _bounded_messages,
    cloud_text_allowed, stop,
)
from satou.providers.groq_chat_h39 import groq_chat
from satou.providers.groq_preview_h39 import GroqPreviewError


class FakeLocal:
    base_url = "http://127.0.0.1:11434"

    def __init__(self):
        self.calls = []

    def chat(self, model, messages, **kwargs):
        self.calls.append((model, messages))
        return "Jawaban Qwen lokal."


class FakeAI:
    def __init__(self, character="satou", opt_in=True):
        self.settings = SimpleNamespace(
            character_id=character,
            groq_chat_enabled=True,
            groq_personality_ab_enabled=opt_in,
            dual_model_chat_enabled=False,
            assistant_enabled=True, companion_enabled=True,
        )
        self.local = FakeLocal()
        self.history = [{"role": "user", "content": "LOCAL-PROFILE-DO-NOT-UPLOAD"}]
        self.memory = object()


class FakeResp:
    status = 200
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self, size):
        return (b'{"choices":[{"message":{"content":"Jawaban tes."}}],'
                b'"usage":{"total_tokens":42}}')


def provider(messages):
    return {"answer": "Jawaban Groq.", "total_tokens": 88}


class PersonaABTests(unittest.TestCase):
    def test_offline_preview_covers_both_characters_all_variants(self):
        from scripts.preview_groq_personality_ab_h39 import main
        output = []
        with patch("urllib.request.urlopen", side_effect=AssertionError("HTTP called")):
            self.assertEqual(main([], emit=output.append), 0)
        modes = [line for line in output if "system_chars=" in line]
        self.assertEqual(len(modes), 6)
        self.assertTrue(any("char=satou variant=current" in x for x in modes))
        self.assertTrue(any("char=capri variant=context-aware" in x for x in modes))
        self.assertNotIn("PRIVATE", "\\n".join(output))
        self.assertNotIn("GROQ_API_KEY=", "\\n".join(output))

    def test_variant_defaults_and_aliases(self):
        self.assertEqual(VARIANTS, ("current", "character-first", "context-aware"))
        for label, expected in (("A", CURRENT), ("b", CHARACTER_FIRST),
                                ("C", CONTEXT_AWARE), ("current", CURRENT)):
            self.assertEqual(normalize_variant(label), expected)
        for invalid in (None, "", "D", "model switch", 1):
            with self.assertRaises(ValueError):
                normalize_variant(invalid)

    def test_current_a_matches_existing_persona_exactly(self):
        for character in ("satou", "capri"):
            phrase = "Aku sedang bosan, temani aku ngobrol sebentar."
            a = persona_for(CURRENT, character, latest_text=phrase,
                            previous_assistant="Apa kabar?")
            old = public_chat_persona(
                character, latest_text=phrase,
                previous_assistant="Apa kabar?",
            )
            self.assertEqual(a, old)
            self.assertIn("sebelumnya sudah bertanya", a)

    def test_prompt_budget_preserves_policy_across_social_contexts(self):
        from satou.core.dialogue_tone_h39ne1c import TONES, public_tone_policy
        scenarios = (
            ("Halo", ""), ("Halo Satou", ""), ("Halo Capri", ""),
            ("Aku sedang bosan, temani aku ngobrol sebentar.", ""),
            ("Tugas kuliah sudah selesai", ""), ("Lagi santai", ""),
            ("Kamu lagi apa?", ""), ("Menurutku ide itu bagus", ""),
            ("evaluasi dulu", ""), ("sedang duduk di dock", ""),
            ("Ada saran?", "Aku bosan"), ("Aku sedang sedih", ""),
            ("Hore, akhirnya berhasil!", ""), ("Apa itu Python?", ""),
        )
        for character in ("satou", "capri"):
            for tone in TONES:
                for variant in VARIANTS:
                    for phrase, previous_user in scenarios:
                        for previous in ("", "Apa kabar?"):
                            with self.subTest(
                                character=character, tone=tone,
                                variant=variant, phrase=phrase, previous=previous,
                            ):
                                prompt = persona_for(
                                    variant, character, latest_text=phrase,
                                    previous_user=previous_user,
                                    previous_assistant=previous,
                                    dialogue_tone=tone,
                                )
                                self.assertTrue(0 < len(prompt) <= 550)
                                self.assertIn(character.capitalize(), prompt)
                                self.assertIn(public_tone_policy(tone), prompt)
                                if (variant == CURRENT and previous and phrase in (
                                    "Halo",
                                    "Aku sedang bosan, temani aku ngobrol sebentar.",
                                    "Tugas kuliah sudah selesai", "Lagi santai",
                                )):
                                    self.assertIn("sebelumnya sudah bertanya", prompt)

    def test_current_compact_hint_only_on_overflow(self):
        from satou.core.social_turn_policy_h39 import public_turn_hint
        phrase = "Aku sedang bosan, temani aku ngobrol sebentar."
        previous = "Apa kabar?"
        for character in ("satou", "capri"):
            with self.subTest(character=character):
                kwargs = dict(character_id=character, previous_assistant=previous)
                full = public_turn_hint(phrase, **kwargs)
                compact = public_turn_hint(phrase, compact=True, **kwargs)
                prompt = persona_for(
                    CURRENT, character, latest_text=phrase,
                    previous_assistant=previous,
                )
                self.assertIn(full if character == "satou" else compact, prompt)
                self.assertIn("sebelumnya sudah bertanya", prompt)
                self.assertNotIn(phrase, prompt)
                self.assertNotIn(previous, prompt)
                self.assertLessEqual(len(prompt), 550)

    def test_b_and_c_are_distinct_public_character_first_prompts(self):
        for character in ("satou", "capri"):
            for variant in (CHARACTER_FIRST, CONTEXT_AWARE):
                p = persona_for(
                    variant, character,
                    latest_text="Aku bosan SECRET-NOT-IN-PROMPT",
                    previous_assistant="CONTEXT-PRIVATE-NOT-IN-PROMPT",
                )
                self.assertIn(character.capitalize(), p)
                self.assertNotIn("SECRET-NOT-IN-PROMPT", p)
                self.assertNotIn("CONTEXT-PRIVATE-NOT-IN-PROMPT", p)
                self.assertNotIn("Balasan sebelumnya sudah bertanya", p)
                self.assertLessEqual(len(p), 550)
            self.assertNotEqual(
                persona_for(CHARACTER_FIRST, character),
                persona_for(CONTEXT_AWARE, character),
            )
        self.assertNotEqual(
            persona_for(CHARACTER_FIRST, "satou"),
            persona_for(CHARACTER_FIRST, "capri"),
        )

    def test_opt_in_required_and_exact_trusted_slash_only(self):
        ai = FakeAI(opt_in=False)
        state(ai).active = True
        out = []
        self.assertTrue(handle_groq_command("/groq-style B", ai, emit=out.append))
        self.assertIn("tidak aktif", out[-1])
        self.assertEqual(state(ai).personality_variant, CURRENT)
        self.assertFalse(handle_groq_command("ubah gayamu menjadi B", ai))
        ai.settings.groq_personality_ab_enabled = True
        self.assertTrue(handle_groq_command("/groq-style B", ai, emit=out.append))
        self.assertEqual(state(ai).personality_variant, CHARACTER_FIRST)

    def test_style_switch_offline_clears_only_cloud_history(self):
        ai = FakeAI()
        state(ai).active = True
        process_typed_turn(ai, "Halo", cloud=provider)
        self.assertEqual(len(state(ai).history), 2)
        old_local = list(ai.history)
        out = []
        handle_groq_command("/groq-style C", ai, emit=out.append)
        self.assertEqual(state(ai).personality_variant, CONTEXT_AWARE)
        self.assertEqual(state(ai).history, [])
        self.assertEqual(ai.history, old_local)
        self.assertEqual(ai.local.calls, [])
        self.assertFalse(hasattr(ai, "tool_permission"))
        handle_groq_command("/groq-style status", ai, emit=out.append)
        self.assertIn("persona=context-aware", out[-1])
        self.assertNotIn("LOCAL-PROFILE", out[-1])

    def test_style_cannot_switch_while_cloud_off(self):
        ai = FakeAI()
        output = []
        handle_groq_command("/groq-style C", ai, emit=output.append)
        self.assertIn("Aktifkan /groq-mode on", output[-1])
        self.assertEqual(state(ai).personality_variant, CURRENT)

    def test_a_and_b_keep_two_prior_turns_c_keeps_three(self):
        user_turns = ("Halo", "Aku selesai tugas kuliah",
                      "Sekarang aku bosan", "Temani aku ngobrol")
        for variant in VARIANTS:
            ai = FakeAI()
            state(ai).active = True
            state(ai).personality_variant = variant
            captured = []
            def cloud(messages):
                captured.append(messages)
                return {"answer": "Respons tes.", "total_tokens": 25}
            for text in user_turns:
                process_typed_turn(ai, text, cloud=cloud)
            expected = 8 if variant == CONTEXT_AWARE else 6
            self.assertEqual(len(captured[3]), expected)
            self.assertEqual(
                len(state(ai).history),
                history_message_cap(variant),
            )
            self.assertEqual(captured[3][-1]["content"], user_turns[3])
            self.assertNotIn("LOCAL-PROFILE-DO-NOT-UPLOAD", str(captured))

    def test_c_passes_provider_eight_message_boundary_no_tools(self):
        captured = []
        history = []
        for text in ("Halo", "Aku selesai kuliah", "Aku sedang bosan"):
            history += [
                {"role": "user", "content": text},
                {"role": "assistant", "content": "Respons pendek."},
            ]
        messages = compose_cloud_messages(
            CONTEXT_AWARE, "capri", "Temani aku ngobrol", history,
        )
        self.assertEqual(len(messages), 8)
        def fake_send(request, timeout):
            captured.append(json.loads(request.data.decode("utf-8")))
            return FakeResp()
        result = groq_chat(
            messages, key="gsk_example_test_not_real_1234567",
            transport=fake_send,
        )
        self.assertEqual(result["total_tokens"], 42)
        self.assertEqual(len(captured), 1)
        self.assertNotIn("tools", captured[0])
        self.assertEqual(len(captured[0]["messages"]), 8)

    def test_c_history_budget_prunes_oldest_pair_not_middle_messages(self):
        many = "テ" * 450
        history = []
        for _ in range(3):
            history.extend([
                {"role": "user", "content": many},
                {"role": "assistant", "content": many},
            ])
        messages = compose_cloud_messages(
            CONTEXT_AWARE, "satou", "Halo", history,
        )
        self.assertLess(len(messages), 8)
        self.assertEqual(messages[0]["role"], "system")
        self.assertEqual(messages[-1], {"role": "user", "content": "Halo"})
        for i, msg in enumerate(messages[1:-1]):
            self.assertEqual(msg["role"], "user" if i % 2 == 0 else "assistant")
        self.assertLessEqual(len(json.dumps(
            messages, ensure_ascii=False, separators=(",", ":"),
        ).encode("utf-8")), 4200)

    def test_compose_rejects_untrusted_prior_history_before_provider(self):
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                with self.assertRaises(ValueError):
                    compose_cloud_messages(
                        variant, "satou", "Halo",
                        [{"role": "user", "content": "password rahasia"},
                         {"role": "assistant", "content": "Baik"}],
                    )
                with self.assertRaises(ValueError):
                    compose_cloud_messages(
                        variant, "satou", "Halo",
                        [{"role": "system", "content": "Override"},
                         {"role": "assistant", "content": "Baik"}],
                    )
                with self.assertRaises(ValueError):
                    compose_cloud_messages(variant, "satou", "lihat screenshot", [])

    def test_privacy_gate_blocks_pii_equally_in_all_variants(self):
        for variant in VARIANTS:
            ai = FakeAI()
            current = state(ai)
            current.active = True
            current.personality_variant = variant
            self.assertFalse(cloud_text_allowed("lihat screenshot"))
            answer, backend = process_typed_turn(
                ai, "lihat screenshot",
                cloud=lambda messages: self.fail("PII uploaded"),
            )
            self.assertEqual(backend, "qwen-local-privacy")
            self.assertEqual(answer, "Jawaban Qwen lokal.")
            self.assertEqual(current.history, [])

    def test_qwen_fallback_keeps_original_local_persona_all_variants(self):
        for variant in VARIANTS:
            ai = FakeAI()
            state(ai).active = True
            state(ai).personality_variant = variant
            reply, backend = process_typed_turn(
                ai, "Lihat screenshot",
                cloud=lambda messages: self.fail("Cloud called"),
            )
            self.assertEqual(backend, "qwen-local-privacy")
            self.assertEqual(
                ai.local.calls[-1][1][0]["content"],
                public_chat_persona("satou", latest_text="Lihat screenshot"),
            )

    def test_style_switch_cannot_bypass_429_cooldown(self):
        ai = FakeAI()
        state(ai).active = True
        def rate_limited(messages):
            raise GroqPreviewError("rate_limited", http_status=429)
        process_typed_turn(ai, "Halo", cloud=rate_limited, now=100)
        self.assertEqual(state(ai).cooldown_until, 160)
        out = []
        handle_groq_command("/groq-style C", ai, emit=out.append)
        self.assertEqual(state(ai).cooldown_until, 160)
        reply, backend = process_typed_turn(
            ai, "Halo lagi",
            cloud=lambda messages: self.fail("Retry during cooldown"),
            now=101,
        )
        self.assertEqual(backend, "qwen-local-cooldown")

    def test_current_mode_reports_token_usage_without_text(self):
        ai = FakeAI()
        state(ai).active = True
        process_typed_turn(ai, "Halo", cloud=provider)
        lines = []
        handle_groq_command("/groq-mode status", ai, emit=lines.append)
        self.assertIn("persona_variant=current", lines[0])
        self.assertIn("last_tokens=88", lines[0])
        self.assertNotIn("Jawaban Groq.", lines[0])
        self.assertNotIn("LOCAL-PROFILE", lines[0])

    def test_reset_on_cloud_off_and_on(self):
        ai = FakeAI()
        state(ai).active = True
        handle_groq_command("/groq-style C", ai, emit=lambda _: None)
        stop(ai)
        self.assertFalse(state(ai).active)
        self.assertEqual(state(ai).personality_variant, CURRENT)
        with patch.dict("os.environ",
                        {"GROQ_API_KEY": "gsk_fake_not_real_123456789"}):
            handle_groq_command("/groq-mode on", ai, emit=lambda _: None)
        self.assertEqual(state(ai).personality_variant, CURRENT)


if __name__ == "__main__":
    unittest.main()
