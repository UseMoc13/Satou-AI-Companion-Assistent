"""H39-NE1F14B.1 — public weather routing and concise web offers.

Pure offline policy checks; no external HTTP, SQLite, personal files or API keys.
B retrieval/UI still owns the one-shot consent, budget and provider dispatch.
"""
from __future__ import annotations

from types import SimpleNamespace
import unittest
from unittest import mock

from satou.tools.capri_web_policy_h39ne1f14a import (
    create_web_offer, is_private_or_ambiguous, plan_capri_web_search,
    public_search_candidate, resolve_web_offer,
)


def prefs(mode="ask_first", **changes):
    base = dict(
        character_id="capri",
        capri_web_search_mode=mode,
        search_provider="tavily",
        web_search_mode="off",
        knowledge_enabled=False,
        knowledge_auto_save=False,
    )
    base.update(changes)
    return SimpleNamespace(**base)


class PublicWeatherTests(unittest.TestCase):
    def test_today_tangerang_asks_with_fixed_public_bmkg_query(self):
        decision = plan_capri_web_search(
            prefs(), "Cuaca hari ini di Tangerang?", capability_ready=True)
        self.assertEqual(decision.action, "ask")
        self.assertEqual(decision.reason, "consent_required")
        self.assertEqual(decision.provider, "tavily")
        self.assertEqual(decision.public_query,
                         "BMKG prakiraan cuaca Kota Tangerang hari ini")
        offer = create_web_offer(decision, "chat-weather01", now=10)
        self.assertIsNotNone(offer)
        self.assertLessEqual(len(offer.prompt), 120)
        self.assertTrue(offer.prompt.endswith("?"))
        self.assertNotIn("Cuaca bisa berubah", offer.prompt)
        self.assertEqual(resolve_web_offer(
            offer, "ya cari", now=11).status, "approved")
        self.assertEqual(resolve_web_offer(
            offer, "tidak dulu", now=11).status, "declined")

    def test_explicit_weather_request_no_longer_falls_into_generic_chat(self):
        d = plan_capri_web_search(
            prefs(), "cek di internet, cuaca hari ini di Tangerang?",
            capability_ready=True)
        self.assertEqual(d.action, "execute_when_ready")
        self.assertEqual(d.public_query,
                         "BMKG prakiraan cuaca Kota Tangerang hari ini")

    def test_modes_remain_independent_and_fail_closed(self):
        q = "Cuaca hari ini di Tangerang?"
        self.assertEqual(plan_capri_web_search(
            prefs("off"), q, capability_ready=True).action, "blocked")
        self.assertEqual(plan_capri_web_search(
            prefs("manual"), q, capability_ready=True).action, "local")
        self.assertEqual(plan_capri_web_search(
            prefs("manual"), "cek internet cuaca hari ini di Tangerang",
            capability_ready=True).action, "execute_when_ready")
        automatic = plan_capri_web_search(
            prefs("automatic"), q, capability_ready=True)
        self.assertEqual(automatic.action, "execute_when_ready")
        self.assertFalse(automatic.needs_approval)
        # Stage A compatibility: preference alone must never authorize HTTP.
        self.assertEqual(plan_capri_web_search(
            prefs("automatic"), q).action, "staged")
        self.assertEqual(plan_capri_web_search(
            prefs(character_id="satou"), q,
            capability_ready=True).action, "blocked")
        self.assertEqual(plan_capri_web_search(
            prefs(search_provider="invalid"), q,
            capability_ready=True).action, "blocked")

    def test_city_specificity_is_ordered_and_query_cannot_copy_user_text(self):
        expected = [
            ("hari ini cuaca Tangerang Selatan?",
             "BMKG prakiraan cuaca Tangerang Selatan hari ini"),
            ("cuaca di Kabupaten Tangerang hari ini",
             "BMKG prakiraan cuaca Kabupaten Tangerang hari ini"),
            ("Cuaca hari ini di Jakarta?",
             "BMKG prakiraan cuaca Jakarta hari ini"),
            ("cek internet cuaca hari ini di Yogyakarta",
             "BMKG prakiraan cuaca Yogyakarta hari ini"),
        ]
        for text, query in expected:
            with self.subTest(text=text):
                self.assertEqual(public_search_candidate(text)[0], query)
        self.assertEqual(public_search_candidate(
            "cuaca hari ini di planet Jupiter"), ("", "unsupported_weather_location"))
        self.assertEqual(public_search_candidate(
            "cuaca besok di Tangerang"), ("", "unsupported_weather_day"))

    def test_private_location_scope_veto_applies_even_when_city_is_public(self):
        prompts = (
            "cek internet cuaca hari ini di rumahku Tangerang",
            "cuaca hari ini di kantorku di Jakarta",
            "cek internet cuaca di lokasiku Tangerang",
            "cuaca hari ini menurut koordinat GPS aku di Tangerang",
            "cuaca hari ini Tangerang sesuai fileku",
            "cuaca hari ini di rumah Tangerang",
        )
        for q in prompts:
            with self.subTest(q=q):
                self.assertTrue(is_private_or_ambiguous(q))
                self.assertEqual(public_search_candidate(q)[0], "")
                self.assertEqual(plan_capri_web_search(
                    prefs("automatic"), q,
                    capability_ready=True).action, "blocked")

    def test_python_postgres_offers_are_short_and_not_fact_claims(self):
        for question in ("versi Python terbaru?", "PostgreSQL versi terbaru?"):
            with self.subTest(question=question):
                decision = plan_capri_web_search(
                    prefs(), question, capability_ready=True)
                offer = create_web_offer(decision, "chat-topic001", now=10)
                self.assertLessEqual(len(offer.prompt), 120)
                self.assertTrue(offer.prompt.endswith("?"))
                self.assertNotIn("rilis stabil dan pengembangan", offer.prompt)
                self.assertNotIn("versi mayor dan pembaruan minor", offer.prompt)

    def test_offer_variants_do_not_contain_metadata(self):
        prompts = set()
        decision = plan_capri_web_search(
            prefs(), "versi Python terbaru?", capability_ready=True)
        for n in range(60):
            offer = create_web_offer(
                decision, f"chat-variation{n:03d}", now=10)
            prompts.add(offer.prompt)
            self.assertTrue(offer.prompt.endswith("?"))
            self.assertLessEqual(len(offer.prompt), 120)
            self.assertNotIn("Provider:", offer.prompt)
            self.assertNotIn("Kueri publik:", offer.prompt)
            self.assertNotIn("Ketik", offer.prompt)
        self.assertGreaterEqual(len(prompts), 3)

    def test_policy_never_calls_provider_or_persists_memory(self):
        with (
            mock.patch("satou.tools.web_search.search_web",
                       side_effect=AssertionError("no HTTP from policy")),
            mock.patch("urllib.request.urlopen",
                       side_effect=AssertionError("no HTTP from policy")),
        ):
            d = plan_capri_web_search(
                prefs(), "Cuaca hari ini di Tangerang?",
                capability_ready=True)
            offer = create_web_offer(d, "chat-safety001", now=10)
            self.assertEqual(resolve_web_offer(
                offer, "ya cari", now=11).status, "approved")


if __name__ == "__main__":
    unittest.main()
