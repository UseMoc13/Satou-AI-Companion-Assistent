"""H39-NE1F14-A — fail-closed Capri Web policy and existing memory boundary.

No external HTTP, provider keys, live memory database, model inference,
personal context retrieval or owner file modification. Consent approval here
is DATA for future B dispatch, not a token which can itself execute tools.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest import mock

from satou.tools.capri_web_policy_h39ne1f14a import (
    MODES, OFFER_TTL_SECONDS,
    WebOffer, WebOfferResolution, create_web_offer,
    evidence_destination_policy, is_private_or_ambiguous,
    plan_capri_web_search, public_search_candidate, resolve_web_offer,
)

ROOT = Path(__file__).resolve().parents[1]


def prefs(mode="ask_first", **changes):
    original = {
        "character_id": "capri",
        "capri_web_search_mode": mode,
        "capri_web_choice_buttons": True,
        "web_search_mode": "off",   # legacy Satou tool must remain separate
        "search_provider": "tavily",
        "knowledge_enabled": False,
        "knowledge_auto_save": False,
    }
    original.update(changes)
    return SimpleNamespace(**original)


class PolicyTests(unittest.TestCase):
    def test_four_modes_default_ask_first_and_no_network_in_a(self):
        self.assertEqual(MODES, {"off", "manual", "ask_first", "automatic"})
        prompt = "Versi Python terbaru sekarang apa?"
        for mode in MODES:
            d = plan_capri_web_search(prefs(mode), prompt)
            self.assertNotIn(d.action, {"ask", "execute_when_ready"})
            self.assertFalse(d.needs_approval)
            self.assertEqual(d.public_query, "")
            self.assertEqual(d.provider, "")
            self.assertEqual(d.action, "blocked" if mode == "off" else
                             "local" if mode == "manual" else "staged")
        self.assertEqual(
            plan_capri_web_search(prefs(), prompt).reason,
            "retrieval_not_connected")
        self.assertIsNone(create_web_offer(
            plan_capri_web_search(prefs(), prompt), "chat-safe01", now=10))

    def test_b_future_policy_simulated_with_strict_consent(self):
        question = "Versi Python terbaru sekarang apa?"
        ask = plan_capri_web_search(prefs(), question, capability_ready=True)
        self.assertEqual(ask.action, "ask")
        self.assertTrue(ask.needs_approval)
        self.assertEqual(ask.provider, "tavily")
        self.assertEqual(ask.public_query,
                         "Python latest stable release official python.org")
        offer = create_web_offer(ask, "chat-safe01", now=100)
        self.assertIsNotNone(offer)
        self.assertTrue(offer.prompt.endswith("?"))
        self.assertNotIn("api_key", repr(offer))
        self.assertEqual(offer.expires_at, 100 + OFFER_TTL_SECONDS)

        for response in ("iya", "Ya!", "boleh cek", "cari di internet"):
            result = resolve_web_offer(offer, response, now=101)
            self.assertEqual(result.status, "approved")
            self.assertEqual(result.public_query, offer.public_query)
            self.assertEqual(result.provider, offer.provider)
        self.assertEqual(resolve_web_offer(offer, "tidak dulu", now=101).status,
                         "declined")
        self.assertEqual(resolve_web_offer(offer, "opsi 2", now=101).status,
                         "ignored")
        self.assertEqual(resolve_web_offer(offer, "buka fileku", now=101).status,
                         "ignored")
        self.assertEqual(resolve_web_offer(offer, "iya", now=281).status,
                         "expired")
        self.assertEqual(resolve_web_offer(None, "iya", now=101).status,
                         "ignored")

    def test_f9_confirmation_must_precede_web_permission(self):
        d = plan_capri_web_search(
            prefs(), "Cek internet versi PostgreSQL terbaru",
            capability_ready=True)
        self.assertEqual(d.action, "ask")
        offer = create_web_offer(d, "chat-voice23", now=50)
        self.assertIsNotNone(offer)
        self.assertEqual(resolve_web_offer(
            offer, "iya", now=51, source="f9").status, "invalid_voice")
        self.assertEqual(resolve_web_offer(
            offer, "iya", now=51, source="f9",
            transcript_confirmed=False).status, "invalid_voice")
        self.assertEqual(resolve_web_offer(
            offer, "iya", now=51, source="f9",
            transcript_confirmed=True).status, "approved")
        self.assertEqual(resolve_web_offer(
            offer, "iya", now=51, source="unknown").status, "ignored")

    def test_public_only_allowlist_private_and_ambiguous_fail_closed(self):
        for unsafe in (
            "versi Python di laptopku sekarang berapa?",
            "search web fileku di folder kerja",
            "tolong cek repository Python saya",
            "Python terbaru menurut screenshot layar saya",
            "cek internet memori kita tentang PostgreSQL",
            "cari internet token API_KEY saya untuk PostgreSQL",
            r"C:\Users\Ada\Documents\python settings",
            "lihat email foo@example.com versi Python",
            "cari postgres database saya",
            "cek web versi Python di /home/myself/",
        ):
            self.assertTrue(is_private_or_ambiguous(unsafe), unsafe)
            self.assertEqual(public_search_candidate(unsafe)[0], "", unsafe)
            for mode in ("ask_first", "automatic", "manual"):
                d = plan_capri_web_search(
                    prefs(mode), unsafe, capability_ready=True)
                self.assertEqual(d.action, "blocked", (mode, unsafe))
                self.assertEqual(d.public_query, "", unsafe)
        for safe in ("Python versi terbaru", "PostgreSQL rilis terbaru"):
            self.assertFalse(is_private_or_ambiguous(safe), safe)
            self.assertNotEqual(public_search_candidate(safe)[0], "")

    def test_auto_is_public_only_and_manual_requires_explicit_request(self):
        question = "versi PostgreSQL terbaru"
        auto = plan_capri_web_search(
            prefs("automatic"), question, capability_ready=True)
        self.assertEqual(auto.action, "execute_when_ready")
        self.assertFalse(auto.needs_approval)
        self.assertEqual(auto.public_query,
                         "PostgreSQL official release and documentation")
        manual = plan_capri_web_search(
            prefs("manual"), question, capability_ready=True)
        self.assertEqual(manual.action, "local")
        direct = plan_capri_web_search(
            prefs("manual"), "cek internet versi PostgreSQL terbaru",
            capability_ready=True)
        self.assertEqual(direct.action, "ask")
        self.assertTrue(direct.needs_approval)
        self.assertEqual(plan_capri_web_search(
            prefs("off"), "cari di internet Python versi terbaru",
            capability_ready=True).action, "blocked")
        self.assertEqual(plan_capri_web_search(
            prefs("automatic"), "jelaskan konsep dasar Python",
            capability_ready=True).action, "local")

    def test_misconfigured_inputs_character_and_provider_are_blocked(self):
        for bad in ("unknown", "", None, "AUTO"):
            self.assertEqual(plan_capri_web_search(
                prefs(capri_web_search_mode=bad),
                "Python terbaru", capability_ready=True).action, "blocked")
        self.assertEqual(plan_capri_web_search(
            prefs(character_id="satou"), "Python terbaru",
            capability_ready=True).reason, "not_capri")
        self.assertEqual(plan_capri_web_search(
            prefs(search_provider="evil"), "Python terbaru",
            capability_ready=True).reason, "unknown_provider")
        self.assertEqual(plan_capri_web_search(
            prefs(), "12345" * 50, capability_ready=True).action,
            "blocked")
        decision = plan_capri_web_search(
            prefs(), "Python terbaru", capability_ready=True)
        self.assertIsNone(create_web_offer(decision, "not-chat", now=10))
        self.assertIsNone(create_web_offer(
            replace(decision, provider="hostile"), "chat-safe01", now=10))

    def test_no_search_calls_or_personal_memory_access_anywhere_in_policy(self):
        with (
            mock.patch("urllib.request.urlopen", side_effect=AssertionError(
                "Policy must never open HTTP")),
            mock.patch("satou.tools.web_search.search_web",
                       side_effect=AssertionError("Not a retrieval milestone")),
        ):
            decision = plan_capri_web_search(
                prefs("automatic", knowledge_auto_save=True),
                "Python versi terbaru", capability_ready=True)
            self.assertEqual(decision.action, "execute_when_ready")
            ask = plan_capri_web_search(
                prefs(), "PostgreSQL versi terbaru",
                capability_ready=True)
            offer = create_web_offer(ask, "chat-check01", now=1)
            self.assertEqual(
                resolve_web_offer(offer, "iya", now=2).status, "approved")
        self.assertEqual(
            evidence_destination_policy(prefs()), (
                "satou.memory.knowledge.KnowledgeStore:manual_review_only",
                "satou.memory.evidence_review.EvidenceReviewStore:local_assessment",
                "personal_memory:excluded"))

    def test_settings_and_legacy_search_separate(self):
        settings = (ROOT / "satou/settings.py").read_text(encoding="utf-8")
        env = (ROOT / ".env.example").read_text(encoding="utf-8")
        cs = (ROOT / "apps/satou-desktop/SafeEnvSettings.cs").read_text(
            encoding="utf-8")
        form = (ROOT / "apps/satou-desktop/SettingsForm.cs").read_text(
            encoding="utf-8")
        cli = (ROOT / "satou/cli.py").read_text(encoding="utf-8")
        for value in ("SATOU_CAPRI_WEB_SEARCH_MODE",
                      "SATOU_CAPRI_WEB_CHOICE_BUTTONS"):
            self.assertIn(value, settings)
            self.assertIn(value, env)
            self.assertIn(value, cs)
            self.assertIn(value, form)
        self.assertIn('["SATOU_CAPRI_WEB_SEARCH_MODE"] = "ask_first"', cs)
        self.assertIn('["SATOU_CAPRI_WEB_CHOICE_BUTTONS"] = "true"', cs)
        self.assertIn('"off" or "manual" or "ask_first" or "automatic"', cs)
        self.assertIn("SATOU_WEB_SEARCH_MODE=off", env)
        self.assertIn('getattr(s, "web_search_mode", "off") == "manual"', cli)
        self.assertIn("H39-NE1F14-B", form)
        # No request interception / network execution is wired in A.
        voice = (ROOT / "satou/voice/engine.py").read_text(encoding="utf-8")
        self.assertNotIn("capri_web_policy_h39ne1f14a", voice)
        self.assertNotIn("capri_web_policy_h39ne1f14a", cli)


if __name__ == "__main__":
    unittest.main()
