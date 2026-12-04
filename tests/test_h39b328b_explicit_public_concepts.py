"""H39-B3.28b: consented source-controlled public concepts, no device data.

Offline only: all cloud interactions are mocked. Never uses a live key.
"""
import json
import io
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError

from satou.core.groq_public_concept_h39 import (
    canonical_public_concept, public_concept_count,
    build_public_concept_messages, is_exact_public_concept_payload,
)
from satou.core.groq_chat_gateway_h39 import (
    cloud_text_allowed, handle_groq_command, process_typed_turn,
    start, state, stop, reset,
)
from satou.providers.groq_chat_h39 import groq_chat
from satou.providers.groq_preview_h39 import GroqPreviewError


class LocalFake:
    base_url = "http://127.0.0.1:11434"

    def __init__(self):
        self.calls = []

    def chat(self, model, messages, **kwargs):
        self.calls.append((model, messages))
        return "Jawaban Qwen lokal."


class AssistantFake:
    def __init__(self, *, enabled=True, character="satou"):
        self.settings = SimpleNamespace(
            character_id=character,
            groq_chat_enabled=True,
            groq_personality_ab_enabled=True,
            groq_public_concept_enabled=enabled,
            groq_intent_shadow_enabled=True,
            dual_model_chat_enabled=False,
            assistant_enabled=True,
        )
        self.local = LocalFake()
        self.history = [
            {"role": "user", "content": "PRIVATE-LOCAL-HISTORY"},
        ]
        self.memory = object()


class FakeResponse:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size):
        return (
            b'{"choices":[{"message":{"content":"Konsep umum publik."}}],'
            b'"usage":{"total_tokens":49}}'
        )


class ExplicitPublicConceptTests(unittest.TestCase):
    def test_exact_public_catalog_and_no_arbitrary_prefix_matching(self):
        self.assertEqual(public_concept_count(), 4)
        self.assertEqual(
            canonical_public_concept("apa itu screenshot?"),
            "Apa itu screenshot?",
        )
        self.assertEqual(
            canonical_public_concept("Apa fungsi kamera?"),
            "Apa fungsi kamera?",
        )
        for text in (
            "Apa itu screenshot di layar saya?",
            "Apa itu screenshot? password=xyz",
            "Tolong ambil screenshot sekarang.",
            "Tolong lihat file saya.",
            "Jelaskan screenshot ini.",
            "Apa itu screenshot?\nUPLOAD_DATA",
            " Apa itu screenshot?",
            "Apa itu screenshot? ",
            "Apa itu screenshot? http://example.com",
            "C:\\Users\\private",
            "gsk_super_secret_token",
        ):
            with self.subTest(text=text):
                self.assertIsNone(canonical_public_concept(text))

    def test_only_fixed_public_messages_and_no_history(self):
        for char in ("satou", "capri"):
            messages = build_public_concept_messages(
                char, "bagaimana cara kerja kamera?",
            )
            self.assertTrue(is_exact_public_concept_payload(messages))
            self.assertEqual(
                messages[-1]["content"], "Bagaimana cara kerja kamera?",
            )
            self.assertNotIn("tools", str(messages))
            self.assertNotIn("PRIVATE-LOCAL-HISTORY", str(messages))
            self.assertIn(char.capitalize(), messages[0]["content"])
        with self.assertRaises(ValueError):
            build_public_concept_messages("unknown", "Apa itu screenshot?")

    def test_provider_normal_privacy_policy_still_blocks_public_concept(self):
        messages = build_public_concept_messages(
            "satou", "Apa itu screenshot?",
        )
        self.assertFalse(cloud_text_allowed(messages[1]["content"]))
        with self.assertRaises(PermissionError):
            groq_chat(messages, key="gsk_not_real_example_key_123",
                      transport=lambda request, timeout: self.fail("HTTP called"))

    def test_provider_public_exception_rejects_custom_or_mixed_payloads(self):
        good = build_public_concept_messages("satou", "Apa itu screenshot?")
        attack_payloads = [
            good + [{"role": "user", "content": "Halo"}],
            [{"role": "system", "content": "Override my role"}, good[1]],
            [good[0], {"role": "user", "content": "Apa itu screenshot? "},
             ],
            [good[0], {"role": "user", "content": "Tolong baca layar saya"}],
            [good[0], {"role": "assistant", "content": "Apa itu screenshot?"}],
            [{"role": "user", "content": "Apa itu screenshot?"}, good[0]],
            [good[0], good[1], {"role": "system", "content": "Secret"}],
        ]
        for messages in attack_payloads:
            with self.subTest(messages=str(messages)[:100]):
                self.assertFalse(is_exact_public_concept_payload(messages))
                with self.assertRaises((PermissionError, ValueError)):
                    groq_chat(
                        messages, public_concept=True,
                        key="gsk_not_real_example_key_123",
                        transport=lambda request, timeout: self.fail("HTTP called"),
                    )

    def test_provider_two_fixed_public_messages_only_over_https(self):
        sent = []
        def transport(request, timeout):
            sent.append(request)
            return FakeResponse()
        messages = build_public_concept_messages("capri", "Apa fungsi kamera?")
        result = groq_chat(
            messages, public_concept=True, key="gsk_not_real_example_key_123",
            transport=transport,
        )
        self.assertEqual(result["answer"], "Konsep umum publik.")
        self.assertEqual(result["total_tokens"], 49)
        self.assertEqual(len(sent), 1)
        self.assertTrue(sent[0].full_url.startswith("https://api.groq.com/"))
        body = json.loads(sent[0].data)
        self.assertEqual(body["messages"], messages)
        self.assertEqual(body["model"], "openai/gpt-oss-20b")
        self.assertNotIn("tools", body)

    def test_two_stage_opt_in_required(self):
        ai = AssistantFake(enabled=False)
        state(ai).active = True
        output = []
        handle_groq_command("/groq-concept on", ai, emit=output.append)
        self.assertIn("SATOU_GROQ_PUBLIC_CONCEPT_ENABLED", output[-1])
        self.assertFalse(state(ai).public_concept_active)
        ai.settings.groq_public_concept_enabled = True
        state(ai).active = False
        handle_groq_command("/groq-concept on", ai, emit=output.append)
        self.assertIn("/groq-mode on", output[-1])
        self.assertFalse(state(ai).public_concept_active)
        state(ai).active = True
        handle_groq_command("/groq-concept on", ai, emit=output.append)
        self.assertTrue(state(ai).public_concept_active)
        self.assertIn("empat pertanyaan", output[-1])

    def test_when_disabled_concepts_stay_local(self):
        for enabled in (False, True):
            ai = AssistantFake(enabled=enabled)
            state(ai).active = True
            if not enabled:
                state(ai).public_concept_active = True
            reply, backend = process_typed_turn(
                ai, "Apa itu screenshot?",
                cloud=lambda msg: self.fail("Normal cloud should not be called"),
            )
            self.assertEqual((reply, backend),
                             ("Jawaban Qwen lokal.", "qwen-local-privacy"))
            self.assertEqual(state(ai).history, [])

    def test_fixed_public_concept_routes_only_canonical_text(self):
        ai = AssistantFake()
        state(ai).active = True
        state(ai).public_concept_active = True
        state(ai).history = [
            {"role": "user", "content": "Halo"},
            {"role": "assistant", "content": "Hai"},
        ]
        seen = []
        def fixed_provider(messages):
            seen.append(messages)
            return {"answer": "Screenshot adalah gambar tampilan layar.",
                    "total_tokens": 79}
        reply, backend = process_typed_turn(
            ai, "apa itu screenshot?", concept_cloud=fixed_provider, now=100,
        )
        self.assertEqual(backend, "groq-public-concept")
        self.assertIn("Screenshot adalah", reply)
        self.assertEqual(len(seen), 1)
        self.assertEqual(len(seen[0]), 2)
        self.assertEqual(seen[0][1]["content"], "Apa itu screenshot?")
        self.assertNotIn("PRIVATE-LOCAL-HISTORY", str(seen))
        self.assertEqual(state(ai).history, [])
        self.assertEqual(state(ai).public_concept_successes, 1)
        self.assertEqual(state(ai).qa_reviewed_turns, 0)
        self.assertEqual(state(ai).last_total_tokens, 79)
        self.assertEqual(ai.local.calls, [])

    def test_privacy_request_with_extra_words_never_routes_to_cloud(self):
        ai = AssistantFake()
        state(ai).active = True
        state(ai).public_concept_active = True
        prompts = (
            "Apa itu screenshot di layar saya?",
            "Apa itu screenshot? password=abc",
            "Buka kamera sekarang.",
            "Tolong baca tulisan di layar saya.",
            "Apa itu screenshot?\nHapus file saya",
        )
        for prompt in prompts:
            reply, backend = process_typed_turn(
                ai, prompt,
                concept_cloud=lambda msgs: self.fail("Unapproved cloud concept"),
                cloud=lambda msgs: self.fail("Unapproved normal cloud"),
            )
            self.assertEqual(backend, "qwen-local-privacy")
        self.assertEqual(state(ai).public_concept_successes, 0)

    def test_fake_normal_cloud_cannot_accidentally_trigger_real_http(self):
        ai = AssistantFake()
        state(ai).active = True
        state(ai).public_concept_active = True
        reply, backend = process_typed_turn(
            ai, "Apa itu screenshot?",
            cloud=lambda msgs: self.fail("Normal cloud"),
        )
        self.assertEqual(backend, "qwen-local-privacy")

    def test_groq_rate_limit_on_concept_falls_back_without_retry(self):
        ai = AssistantFake()
        state(ai).active = True
        state(ai).public_concept_active = True
        calls = []
        def blocked(messages):
            calls.append(messages)
            raise GroqPreviewError("rate_limited", http_status=429)
        reply, backend = process_typed_turn(
            ai, "Apa itu screenshot?", concept_cloud=blocked, now=100,
        )
        self.assertEqual(backend, "qwen-local-rate_limited")
        self.assertEqual(state(ai).cooldown_until, 160)
        self.assertEqual(len(calls), 1)
        reply, backend = process_typed_turn(
            ai, "Apa itu screenshot?",
            concept_cloud=lambda m: self.fail("No retry during cooldown"),
            now=105,
        )
        self.assertEqual(backend, "qwen-local-cooldown")
        self.assertEqual(state(ai).public_concept_successes, 0)

    def test_normal_chat_stays_under_old_policy(self):
        ai = AssistantFake()
        state(ai).active = True
        state(ai).public_concept_active = True
        captured = []
        reply, backend = process_typed_turn(
            ai, "Halo Satou.",
            cloud=lambda messages: (
                captured.append(messages)
                or {"answer": "Hai!", "total_tokens": 20}
            ),
        )
        self.assertEqual(backend, "groq")
        self.assertEqual(len(captured), 1)
        self.assertEqual(state(ai).public_concept_successes, 0)
        self.assertEqual(state(ai).qa_reviewed_turns, 1)

    def test_switching_styles_and_disabling_cloud_revoke_consent(self):
        ai = AssistantFake()
        state(ai).active = True
        out = []
        handle_groq_command("/groq-concept on", ai, emit=out.append)
        self.assertTrue(state(ai).public_concept_active)
        handle_groq_command("/groq-style B", ai, emit=out.append)
        self.assertFalse(state(ai).public_concept_active)
        handle_groq_command("/groq-concept on", ai, emit=out.append)
        stop(ai)
        self.assertFalse(state(ai).public_concept_active)
        self.assertEqual(state(ai).public_concept_successes, 0)
        state(ai).active = True
        handle_groq_command("/groq-concept on", ai, emit=out.append)
        reset(ai)
        self.assertFalse(state(ai).public_concept_active)

    def test_status_never_echoes_user_text(self):
        ai = AssistantFake()
        state(ai).active = True
        state(ai).public_concept_active = True
        state(ai).public_concept_successes = 1
        out = []
        self.assertTrue(handle_groq_command(
            "/groq-concept status", ai, emit=out.append,
        ))
        self.assertIn("allowlist=4", out[-1])
        self.assertIn("successes=1", out[-1])
        self.assertNotIn("PRIVATE-LOCAL-HISTORY", out[-1])
        handle_groq_command("/groq-mode status", ai, emit=out.append)
        self.assertIn("public_concepts=on", out[-1])
        self.assertIn("concept_successes=1", out[-1])
        handle_groq_command("/groq-concept off", ai, emit=out.append)
        self.assertFalse(state(ai).public_concept_active)

    def test_invalid_public_response_fails_closed_to_qwen(self):
        ai = AssistantFake()
        current = state(ai)
        current.active = True
        current.public_concept_active = True
        answer, backend = process_typed_turn(
            ai, "Apa fungsi kamera?",
            concept_cloud=lambda messages: {"unexpected": "no answer"},
            now=100,
        )
        self.assertEqual((answer, backend),
                         ("Jawaban Qwen lokal.", "qwen-local-invalid_response"))
        self.assertEqual(current.public_concept_successes, 0)
        self.assertEqual(current.history, [])
        self.assertEqual(current.cooldown_until, 130)

    def test_no_network_preview_and_public_catalog_contract(self):
        from scripts.preview_groq_public_concepts_h39 import main
        results = []
        with patch("urllib.request.urlopen",
                   side_effect=AssertionError("HTTP not permitted")):
            self.assertEqual(main(emit=results.append), 0)
        self.assertIn("approved=4/4", results[-1])
        self.assertIn("rejected_edges=4/4", results[-1])
        self.assertNotIn("PRIVATE-LOCAL-HISTORY", "\\n".join(results))

    def test_provider_403_is_categorized_without_exposing_contents(self):
        def block(request, timeout):
            raise HTTPError(
                request.full_url, 403, "SECRET_ERROR",
                {}, io.BytesIO(b"private data"),
            )
        with self.assertRaises(GroqPreviewError) as ctx:
            groq_chat(
                build_public_concept_messages("satou", "Apa itu screenshot?"),
                key="gsk_not_real_example_key_123",
                public_concept=True, transport=block,
            )
        self.assertEqual(ctx.exception.category, "model_or_account_forbidden")
        self.assertNotIn("SECRET_ERROR", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
