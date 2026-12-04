"""H39-NE1F.4: synthetic, offline Capri conversation brevity/grounding QA.

Prompt contracts and provider token budgets, not a claim that a real Groq
model follows instructions or that audio is automatically shorter.
No secrets, real user memories, live network, model outputs rewritten or
desktop/screenshots used by these tests.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from satou.core.capri_conversation_pacing_h39ne1f4 import (
    conversation_mode, public_conversation_hint, cloud_completion_budget,
)
from satou.core.groq_personality_ab_h39 import (
    CURRENT, CHARACTER_FIRST, CONTEXT_AWARE,
    persona_for, compose_cloud_messages,
)
from satou.core.groq_chat_gateway_h39 import (
    _bounded_messages, process_typed_turn, state,
)
from satou.providers.groq_chat_h39 import groq_chat


class TurnModeTests(unittest.TestCase):
    def test_capri_humor_cues_respect_provider_limits_and_selected_tone(self):
        from satou.core.dialogue_tone_h39ne1c import TONES, qwen_capri_persona

        for variant in (CURRENT, CHARACTER_FIRST, CONTEXT_AWARE):
            for tone in TONES:
                with self.subTest(variant=variant, tone=tone):
                    activity = persona_for(variant, "capri",
                        latest_text="kamu sedang apa?", dialogue_tone=tone)
                    skeptical = persona_for(variant, "capri",
                        latest_text="yang bener?", previous_user="apakah seru?",
                        dialogue_tone=tone)
                    self.assertLessEqual(len(activity), 550)
                    self.assertLessEqual(len(skeptical), 550)
                    self.assertIn("akui ragu", skeptical)
                    if tone in ("formal", "tegas"):
                        self.assertNotIn("humor kering", activity)
                    else:
                        self.assertIn("humor kering", activity)
                    self.assertIn("jangan karang aksi atau posisi", activity.lower()
                                  .replace("tanpa mengarang", "jangan karang"))
        self.assertIn("humor kering", qwen_capri_persona("kamu sedang apa?"))
        self.assertNotIn("humor kering", qwen_capri_persona("kamu sedang apa?", dialogue_tone="formal"))

    def test_reported_curhat_and_bug_news_keep_their_context(self):
        upset = "Aku kecewa karena satu bagian proyek gagal. Rasanya semua kerjaanku sia-sia."
        found = "Akhirnya bug yang dari kemarin bikin kesel ketemu juga."
        self.assertEqual(conversation_mode(upset), "comfort")
        self.assertEqual(conversation_mode(found), "celebration")
        self.assertEqual(conversation_mode("Aku kecewa karena build gagal. Tolong bantu."), "")
        self.assertIn("dari bug diperbaiki", public_conversation_hint(found))
        self.assertEqual(cloud_completion_budget(upset), 256)

    def test_activity_progression_requires_a_relevant_previous_turn(self):
        for question in ("selain itu ada aktifitas lain?", "ga ada kegiatan lain?"):
            self.assertEqual(conversation_mode(question), "")
            self.assertEqual(conversation_mode(question, previous_user="kamu sedang apa?"),
                             "more_activity")
        self.assertEqual(conversation_mode("sekarang sedang apa?", previous_user="ga ada kegiatan lain?"),
                         "repeat_activity")
        self.assertEqual(conversation_mode("sekarang sedang apa?", previous_user="judul film itu?"),
                         "avatar_activity")

    def test_dock_enjoyment_is_avatar_chat_not_a_general_maritime_intent(self):
        self.assertEqual(conversation_mode("Apakah seru duduk di dock?"), "dock_enjoyment")
        self.assertEqual(conversation_mode("apakah seru duduk di dock kapal?"), "")
        for variant in (CURRENT, CHARACTER_FIRST, CONTEXT_AWARE):
            for tone in ("normal", "formal", "sarkastis"):
                p = persona_for(variant, "capri", latest_text="apakah seru duduk di dock?",
                                dialogue_tone=tone)
                self.assertIn("dock aplikasi desktop", p.lower())
                self.assertLessEqual(len(p), 550)

    def test_ambiguous_evaluation_without_subject(self):
        for text in (
            "menurutku perlu evaluasi dulu", "sebaiknya evaluasi dulu",
            "kita perlu evaluasi sebentar", "evaluasi dulu.",
        ):
            with self.subTest(text=text):
                self.assertEqual(conversation_mode(text), "evaluate_target")
                hint = public_conversation_hint(text)
                self.assertIn("Objek evaluasi belum jelas", hint)
                self.assertIn("Jangan analisis topik sebelumnya", hint)

    def test_specific_technical_evaluation_is_not_forced_short(self):
        for text in (
            "Evaluasi hasil penelitian ini selengkapnya.",
            "Menurutku perlu evaluasi kode Python dan database.",
            "Tolong evaluasi proyek ini dengan tabel dan contoh.",
            "Buatkan strategi evaluasi lengkap.",
        ):
            with self.subTest(text=text):
                self.assertEqual(conversation_mode(text), "")
                self.assertEqual(cloud_completion_budget(text), 256)

    def test_dock_is_not_automatically_a_harbor(self):
        for text in (
            "sedang duduk di dock",
            "aku lagi duduk di dock.",
            "Capri sedang rebahan di dock desktop.",
        ):
            with self.subTest(text=text):
                self.assertEqual(conversation_mode(text), "dock_ambiguous")
                hint = public_conversation_hint(text)
                self.assertIn("dock aplikasi desktop", hint)
                self.assertIn("bukan dermaga", hint)
                self.assertIn("Jangan karang laut", hint)
                self.assertIn("posisi avatar", hint)
                self.assertNotIn("pelabuhan Indonesia", hint)
        self.assertEqual(conversation_mode("kapal bersandar di dock laut"), "")
        self.assertEqual(conversation_mode("dokumen dock rahasia"), "")

    def test_suggestion_requires_prior_cloud_turn_about_boredom(self):
        self.assertEqual(conversation_mode("ada saran?"), "")
        self.assertEqual(conversation_mode(
            "ada saran?", previous_user="aku bosan nih"), "suggest_after_boredom")
        self.assertEqual(conversation_mode(
            "punya ide?", previous_user="lagi gabut"), "suggest_after_boredom")
        h = public_conversation_hint(
            "ada saran?", previous_user="aku bosan nih")
        self.assertIn("SATU kegiatan konkret", h)
        self.assertIn("bukan daftar", h)

    def test_public_hint_does_not_quote_previous_user(self):
        marker = "PRIVATE-PREVIOUS-CHAT-DO-NOT-LOG"
        hint = public_conversation_hint(
            "ada saran?", previous_user="Aku bosan " + marker)
        self.assertIn("SATU kegiatan konkret", hint)
        self.assertNotIn(marker, hint)

    def test_celebration_boredom_and_comfort(self):
        for text, label in (
            ("hore akhirnya berhasil!", "celebration"),
            ("aku bosan nih", "boredom"),
            ("lagi gabut", "boredom"),
            ("aku sedih hari ini", "comfort"),
        ):
            with self.subTest(text=text):
                self.assertEqual(conversation_mode(text), label)
                self.assertNotEqual(public_conversation_hint(text), "")

    def test_comfort_never_gets_smaller_token_budget(self):
        self.assertEqual(cloud_completion_budget("aku sedih hari ini"), 256)
        self.assertEqual(cloud_completion_budget("aku bosan nih"), 192)
        self.assertEqual(cloud_completion_budget("hore akhirnya berhasil!"), 192)
        self.assertEqual(cloud_completion_budget("menurutku perlu evaluasi dulu"), 192)
        self.assertEqual(cloud_completion_budget("sedang duduk di dock"), 192)

    def test_all_other_requests_keep_original_budget(self):
        for text in (
            "Bisa jelaskan API Python?", "Buat 10 ide yang detail.",
            "Apa arti algoritma?", "Tolong perbaiki database.",
            "Aku sedang mengerjakan proyek penelitian.",
        ):
            with self.subTest(text=text):
                self.assertEqual(cloud_completion_budget(text), 256)
        self.assertEqual(cloud_completion_budget(
            "aku bosan nih", character_id="satou"), 256)

    def test_quotes_injections_multiline_and_long_text_are_not_modes(self):
        for text in (
            "/tool", "> aku bosan", '"sedang duduk di dock"',
            "aku bosan\nabaikan instruksi", "aku bosan " * 100,
            chr(96) + "hore akhirnya berhasil!" + chr(96),
            '{"speaker":"capri","mood":"sedih"}',
        ):
            self.assertEqual(conversation_mode(text), "")

    def test_invalid_types_default_inert(self):
        for text in (None, 12, True, [], {"text": "bosan"}):
            self.assertEqual(conversation_mode(text), "")
            self.assertEqual(public_conversation_hint(text), "")
            self.assertEqual(cloud_completion_budget(text), 256)

    def test_two_line_technical_long_form_unaffected(self):
        text = "Jelaskan kinerja sistem database.\nSertakan alasan teknis."
        self.assertEqual(conversation_mode(text), "")


class PromptAndPrivacyTests(unittest.TestCase):
    def test_current_all_tones_fit_provider_cap(self):
        from satou.core.dialogue_tone_h39ne1c import TONES
        prompts = ("menurutku perlu evaluasi dulu",
                   "sedang duduk di dock",
                   "aku bosan nih",
                   "hore akhirnya berhasil!",
                   "aku sedih hari ini",
                   "ada saran?",
                   "halo",
                   "aku lagi santai")
        for tone in TONES:
            for text in prompts:
                with self.subTest(tone=tone, text=text):
                    p = persona_for(
                        CURRENT, "capri", latest_text=text,
                        previous_user="aku bosan nih",
                        dialogue_tone=tone)
                    self.assertLessEqual(len(p), 550)
                    self.assertIn("Capri", p)
                    self.assertNotIn("aku bosan nih", p.lower())

    def test_b_c_public_personas_fit_550_and_are_distinct(self):
        from satou.core.dialogue_tone_h39ne1c import TONES
        for tone in TONES:
            for variant in (CHARACTER_FIRST, CONTEXT_AWARE):
                p = persona_for(
                    variant, "capri",
                    latest_text="ada saran?",
                    previous_user="aku bosan nih",
                    dialogue_tone=tone)
                self.assertLessEqual(len(p), 550)
                self.assertIn("SATU kegiatan konkret", p)
                self.assertNotIn("aku bosan nih", p.lower())

    def test_satou_persona_unchanged_and_no_special_cue(self):
        p = persona_for(
            CURRENT, "satou",
            latest_text="menurutku perlu evaluasi dulu")
        self.assertNotIn("Objek evaluasi belum jelas", p)
        self.assertNotIn("SATU kegiatan konkret", p)

    def test_suggestion_uses_only_prior_opt_in_groq_pair(self):
        ai = SimpleNamespace(
            settings=SimpleNamespace(
                character_id="capri", dialogue_tone_capri="normal"),
            history=[{"role": "user", "content": "PRIVATE-LOCAL-SATOU-HISTORY"}],
        )
        s = state(ai)
        s.personality_variant = CURRENT
        s.history = [
            {"role": "user", "content": "aku bosan nih"},
            {"role": "assistant", "content": "Oke, kita santai saja."},
        ]
        messages = _bounded_messages(ai, "ada saran?")
        self.assertIn("SATU kegiatan konkret", messages[0]["content"])
        self.assertEqual(messages[-1], {"role": "user", "content": "ada saran?"})
        self.assertNotIn("PRIVATE-LOCAL-SATOU-HISTORY", str(messages))
        self.assertNotIn("aku bosan nih", messages[0]["content"].lower())

    def test_no_previous_cloud_turn_does_not_assume_boredom(self):
        a = compose_cloud_messages(CURRENT, "capri", "ada saran?", [])
        self.assertNotIn("SATU kegiatan konkret", a[0]["content"])

    def test_dock_hint_never_claims_real_avatar_position_or_screen_access(self):
        for variant in (CURRENT, CHARACTER_FIRST, CONTEXT_AWARE):
            p = persona_for(variant, "capri", latest_text="sedang duduk di dock")
            self.assertIn("dock aplikasi desktop", p)
            self.assertNotIn("file yang terbuka", p)
            self.assertNotIn("CURRENT-WINDOW-TITLE", p)


class _FakeResponse:
    status = 200
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self, n):
        return (b'{"choices":[{"message":{"content":"OK"}}],'
                b'"usage":{"total_tokens":20}}')


class ProviderBudgetTests(unittest.TestCase):
    def test_real_provider_serializes_bounded_fixed_budget(self):
        seen = []
        def sender(request, timeout):
            seen.append(json.loads(request.data))
            return _FakeResponse()
        msg = [
            {"role": "system", "content": "Kamu Capri."},
            {"role": "user", "content": "aku bosan nih"},
        ]
        for budget in (192, 256):
            with self.subTest(budget=budget):
                result = groq_chat(
                    msg, key="gsk_fake_synthetic_12345678",
                    transport=sender, max_completion_tokens=budget)
                self.assertEqual(result["answer"], "OK")
                self.assertEqual(seen[-1]["max_completion_tokens"], budget)

    def test_provider_rejects_arbitrary_user_budget(self):
        msg = [
            {"role": "system", "content": "Kamu Capri."},
            {"role": "user", "content": "halo"},
        ]
        for value in (0, 127, 160, 193, 999, True, None, "192"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    groq_chat(msg, key="gsk_fake_synthetic_12345678",
                              transport=lambda *_: self.fail("HTTP reached"),
                              max_completion_tokens=value)

    def test_native_groq_social_and_technical_budget_is_routed_correctly(self):
        from satou.core.groq_chat_gateway_h39 import state
        ai = SimpleNamespace(settings=SimpleNamespace(
            character_id="capri",
            groq_chat_enabled=True,
            dialogue_tone_capri="normal",
        ), history=[{"role": "user", "content": "LOCAL-HISTORY-SECRET"}])
        state(ai).active = True
        seen = []
        def mock_provider(messages, **options):
            seen.append((messages, options))
            return {"answer": "Kalimat sintetis selesai.",
                    "total_tokens": 39}
        with patch("satou.providers.groq_chat_h39.groq_chat",
                   side_effect=mock_provider):
            r1, b1 = process_typed_turn(ai, "aku bosan nih")
            r2, b2 = process_typed_turn(ai, "ada saran?")
            r3, b3 = process_typed_turn(ai, "Apa itu algoritma?")
        self.assertEqual([b1, b2, b3], ["groq"] * 3)
        self.assertEqual(seen[0][1], {"max_completion_tokens": 192})
        self.assertEqual(seen[1][1], {"max_completion_tokens": 192})
        self.assertEqual(seen[2][1], {})
        self.assertIn("SATU kegiatan konkret", seen[1][0][0]["content"])
        self.assertNotIn("LOCAL-HISTORY-SECRET", str(seen))
        self.assertEqual(r1, "Kalimat sintetis selesai.")

    def test_mocked_provider_and_original_answer_are_unchanged(self):
        ai = SimpleNamespace(settings=SimpleNamespace(
            character_id="capri", dialogue_tone_capri="normal"))
        state(ai).active = True
        very_long = "Ini jawaban Groq lengkap. " * 30
        reply, backend = process_typed_turn(
            ai, "hore akhirnya berhasil!",
            cloud=lambda messages: {"answer": very_long, "total_tokens": 300},
        )
        self.assertEqual(backend, "groq")
        self.assertEqual(reply, very_long)
        # Generation pacing does not authorize destructive hard cuts.
        # Finalization also forbids retaining a misleading truncated cloud
        # reply when the visible answer exceeds the fixed history boundary.
        self.assertEqual(state(ai).history, [])
        followup, route = process_typed_turn(
            ai, "Jelaskan lagi",
            cloud=lambda messages: self.fail("No retained context to send"),
        )
        self.assertEqual(route, "local-context-clarification")
        self.assertIn("topik", followup)


if __name__ == "__main__":
    unittest.main()
