"""H39-B3.8: no implied real-world activity without matching receipts."""
import unittest

from satou.evaluation.evidence_boundaries_h39 import (
    Evidence, EvidenceKind, evidence_supports, review_evidence_boundaries,
)


class EvidenceBoundaryTests(unittest.TestCase):
    def test_evidence_categories_are_separate(self):
        self.assertEqual(len(EvidenceKind), 7)
        claim = Evidence(EvidenceKind.MODEL_PRIOR, "Aku rasa itu benar")
        lore = Evidence(EvidenceKind.CHARACTER_LORE, "Capri dari Night City")
        evidence = (claim, lore)
        for category in (EvidenceKind.TOOL_RESULT, EvidenceKind.USER_MEMORY,
                         EvidenceKind.AVATAR_RUNTIME):
            self.assertFalse(evidence_supports(category, evidence))

    def test_verified_tool_and_avatar_receipts_need_identity(self):
        web = Evidence(EvidenceKind.WEB_SOURCE, "Event diumumkan",
                       source_id="https://example.invalid/news", verified=True)
        avatar = Evidence(EvidenceKind.AVATAR_RUNTIME, "sitting",
                          source_id="avatar:frame-124", verified=True)
        self.assertTrue(evidence_supports(EvidenceKind.WEB_SOURCE, (web,)))
        self.assertTrue(evidence_supports(EvidenceKind.AVATAR_RUNTIME, (avatar,)))
        self.assertFalse(evidence_supports(EvidenceKind.TOOL_RESULT, (web,)))
        self.assertFalse(evidence_supports(EvidenceKind.WEB_SOURCE, (
            Evidence(EvidenceKind.WEB_SOURCE, "Event diumumkan", verified=True),)))
        self.assertFalse(evidence_supports(EvidenceKind.AVATAR_RUNTIME, (
            Evidence(EvidenceKind.AVATAR_RUNTIME, "sitting", source_id="avatar:frame-2"),)))

    def test_browsing_claim_from_owner_trace_requires_receipt(self):
        response = "Aku baru lihat tutorial online tentang cara membuat lilin."
        self.assertIn("possible_web_action_without_receipt",
                      review_evidence_boundaries(response))
        model_prior = Evidence(EvidenceKind.MODEL_PRIOR, response)
        self.assertIn("possible_web_action_without_receipt",
                      review_evidence_boundaries(response, (model_prior,)))
        receipt = Evidence(EvidenceKind.TOOL_RESULT, "Result",
                           source_id="tool:search-32", verified=True)
        self.assertNotIn("possible_web_action_without_receipt",
                         review_evidence_boundaries(response, (receipt,)))

    def test_voice_screen_avatar_claims_without_receipts(self):
        cases = {
            "Wah, suara kamu lagi nyantai banget!": "possible_audio_claim_without_receipt",
            "Aku melihat layar kamu.": "possible_screen_claim_without_receipt",
            "Aku lagi duduk di atas jendela.": "possible_avatar_activity_without_state",
        }
        for text, flag in cases.items():
            with self.subTest(text=text):
                self.assertIn(flag, review_evidence_boundaries(text))
        receipt = Evidence(EvidenceKind.AVATAR_RUNTIME, "sitting",
                           source_id="avatar:current", verified=True)
        self.assertNotIn(
            "possible_avatar_activity_without_state",
            review_evidence_boundaries("Aku sedang duduk santai.", (receipt,)),
        )

    def test_user_memory_not_inferred_from_model_reply(self):
        response = "Aku lihat kamu pernah cerita suka origami."
        self.assertIn("possible_user_preference_without_context",
                      review_evidence_boundaries(response))
        prior = Evidence(EvidenceKind.MODEL_PRIOR, response)
        self.assertIn("possible_user_preference_without_context",
                      review_evidence_boundaries(response, (prior,)))
        user = Evidence(EvidenceKind.USER_MESSAGE, "Aku suka origami")
        self.assertNotIn("possible_user_preference_without_context",
                         review_evidence_boundaries(response, (user,)))

    def test_hypothetical_or_ordinary_utterance_is_not_a_tool_claim(self):
        for response in (
            "Aku bisa mencarikan sumbernya kalau kamu mengizinkan.",
            "Mau aku cek web untuk memastikan jadwalnya?",
            "Dalam cerita fiksi, aku duduk di Night City.",
            '"Aku melihat layar kamu" adalah contoh klaim yang tidak aman.',
        ):
            with self.subTest(response=response):
                self.assertEqual(review_evidence_boundaries(response), ())

    def test_proposed_web_search_not_completed_action(self):
        offers = (
            "Mau aku cek web untuk memastikan jadwalnya?",
            "Boleh aku cari di web untuk memastikan informasinya?",
            "Aku bisa mencarikan sumbernya kalau kamu mengizinkan.",
        )
        for response in offers:
            with self.subTest(response=response):
                self.assertNotIn(
                    "possible_web_action_without_receipt",
                    review_evidence_boundaries(response),
                )

    def test_actual_claim_after_offer_still_requires_receipt(self):
        response = ("Mau aku cek web untuk memastikan jadwalnya? "
                    "Aku sudah cek web dan menemukan informasinya.")
        self.assertIn("possible_web_action_without_receipt",
                      review_evidence_boundaries(response))
        self.assertIn("possible_web_action_without_receipt",
                      review_evidence_boundaries("Aku sudah cek web."))

    def test_invalid_provenance_is_rejected(self):
        with self.assertRaises(ValueError):
            Evidence(EvidenceKind.USER_MESSAGE, " ")
        with self.assertRaises(TypeError):
            Evidence("pretend_tool", "result")
        with self.assertRaises(TypeError):
            review_evidence_boundaries("Halo", [{"kind": "tool_result"}])
        with self.assertRaises(TypeError):
            review_evidence_boundaries(123)


if __name__ == "__main__":
    unittest.main()
