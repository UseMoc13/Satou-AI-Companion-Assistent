"""E3 offline, privacy-safe contract tests. No real Ollama, web or personal DB.

Uses synthetic temporary SQLite and E2 consented reviews with mock data.
The production answer/stream/voice paths are intentionally untouched.
"""
from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.memory.claims import ClaimStore
from satou.memory.knowledge import KnowledgeStore
from satou.research.grounded_answer_contract import (
    grounded_answer, grounded_status, _matches, _single_claim_text,
)
from satou.research.human_evidence_ledger import HumanEvidenceLedger
from satou.tools.web_search import SearchResult


CLAIM = "Arknights adalah permainan video seluler pertahanan menara"
QUOTE = "permainan video seluler pertahanan menara"
QUESTION = "Apakah Arknights permainan video seluler pertahanan menara?"
EXCERPT = (
    "Arknights adalah permainan video seluler pertahanan menara "
    "yang diterbitkan untuk perangkat bergerak."
)


class GroundedFixture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = KnowledgeStore(self.root)
        self.store.add_sources([SearchResult(
            "Arknights overview", "https://example.org/arknights", EXCERPT,
        )], now=1000, fresh_days=30)
        self.claim_store = ClaimStore(self.store)
        with self.store._connect() as db:
            kid = db.execute("SELECT id FROM knowledge_items").fetchone()[0]
            db.execute(
                "INSERT INTO knowledge_claims "
                "(claim_key,claim_text,status,extractor_model,created_at) "
                "VALUES(?,?,'candidate','qwen3.5:2b',1)",
                ("e3-public-test", CLAIM),
            )
            self.claim_id = db.execute("SELECT id FROM knowledge_claims").fetchone()[0]
            db.execute(
                "INSERT INTO knowledge_claim_evidence "
                "(claim_id,knowledge_id,quote) VALUES(?,?,?)",
                (self.claim_id, kid, QUOTE),
            )
            self.evidence_id = db.execute(
                "SELECT id FROM knowledge_claim_evidence"
            ).fetchone()[0]
            self.knowledge_id = kid
        self.settings = SimpleNamespace(
            data_dir=self.root,
            knowledge_enabled=True,
            evidence_ledger_write_enabled=True,  # synthetic DB only
            grounded_answer_enabled=False,  # production default OFF
        )
        self.ledger = HumanEvidenceLedger(self.settings)

    def _enable(self):
        self.settings.grounded_answer_enabled = True

    def _review(self, decision="supports_quote", evidence_id=None):
        eid = self.evidence_id if evidence_id is None else evidence_id
        preview = self.ledger.preview(self.claim_id, eid, decision)
        self.assertTrue(self.ledger.commit(preview, approved=True))
        return preview

    def _respond(self, question=QUESTION, *, now=2000):
        return grounded_answer(
            self.settings, self.claim_id, self.evidence_id, question, now=now,
        )

    def _db_bytes(self):
        return (self.root / "satou_knowledge.db").read_bytes()

    def _add_second_evidence(self):
        with self.store._connect() as db:
            db.execute(
                "INSERT INTO knowledge_claim_evidence "
                "(claim_id,knowledge_id,quote) VALUES(?,?,?)",
                (self.claim_id, self.knowledge_id, "pertahanan menara"),
            )
            return db.execute(
                "SELECT MAX(id) FROM knowledge_claim_evidence"
            ).fetchone()[0]


class DefaultAndReadTests(GroundedFixture):
    def test_default_off_never_reads_db_or_calls_model(self):
        with patch(
            "satou.research.grounded_answer_contract.HumanEvidenceLedger"
        ) as ctor:
            result = self._respond()
        self.assertFalse(result.eligible)
        self.assertEqual(result.code, "disabled")
        self.assertIsNone(result.citation)
        ctor.assert_not_called()

    def test_status_off_never_queries_db_or_ollama(self):
        with patch(
            "satou.research.grounded_answer_contract.HumanEvidenceLedger"
        ) as ctor:
            output = grounded_status(self.settings)
        self.assertIn("OFF", " ".join(output))
        ctor.assert_not_called()

    def test_enabled_status_is_explicitly_scoped(self):
        self._enable()
        out = " ".join(grounded_status(self.settings))
        self.assertIn("ON", out)
        self.assertIn("tanpa LLM", out)
        self.assertIn("TIDAK sama", out)

    def test_knowledge_off_refuses_before_db(self):
        self._enable()
        self.settings.knowledge_enabled = False
        result = self._respond()
        self.assertEqual(result.code, "knowledge_off")
        self.assertFalse(result.eligible)

    def test_unreviewed_pair_cannot_be_cited(self):
        self._enable()
        result = self._respond()
        self.assertEqual(result.code, "no_review")
        self.assertNotIn("[E3:", result.response)
        with self.store._connect() as db:
            self.assertIsNone(db.execute(
                "SELECT name FROM sqlite_master WHERE "
                "name='knowledge_human_evidence_ledger'"
            ).fetchone())

    def test_bad_pair_has_no_reference(self):
        self._enable()
        result = grounded_answer(self.settings, self.claim_id, 99999, QUESTION)
        self.assertEqual(result.code, "no_evidence")
        self.assertIsNone(result.citation)

    def test_negative_bool_or_overflow_ids_are_refused(self):
        self._enable()
        for claim_id, evidence_id in [
            (True, self.evidence_id), (0, self.evidence_id),
            (-1, self.evidence_id), (self.claim_id, False),
            (self.claim_id, 2 ** 50),
        ]:
            result = grounded_answer(
                self.settings, claim_id, evidence_id, QUESTION
            )
            self.assertEqual(result.code, "bad_input")

    def test_empty_and_oversized_questions_are_refused(self):
        self._enable()
        for question in ("", " ", "x"*241):
            self.assertEqual(self._respond(question).code, "bad_input")

    def test_no_external_fetch_or_provider_on_positive_path(self):
        self._enable()
        self._review()
        # A valid citation must be fully deterministic, not a hidden LLM call.
        with patch("satou.providers.ollama.Ollama") as ollama, \
             patch("satou.tools.web_search.search_web") as web:
            good = self._respond()
        self.assertTrue(good.eligible)
        ollama.assert_not_called()
        web.assert_not_called()

    def test_success_requires_human_review_and_renders_existing_claim_only(self):
        self._enable()
        p = self._review()
        result = self._respond()
        self.assertTrue(result.eligible)
        self.assertEqual(result.code, "scoped_human_support")
        citation = f"[E3:{self.claim_id}:{self.evidence_id}:{p.snapshot.fingerprint[:16]}]"
        self.assertEqual(result.citation, citation)
        self.assertIn(CLAIM, result.response)
        self.assertIn(citation, result.response)
        self.assertIn("belum diverifikasi secara independen", result.response)
        self.assertNotIn("https://", result.response)
        self.assertNotIn("2019", result.response)

    def test_grounded_answer_does_not_mutate_db_bytes(self):
        self._enable()
        self._review()
        before = self._db_bytes()
        self.assertTrue(self._respond().eligible)
        self.assertEqual(self._db_bytes(), before)

    def test_same_source_version_yields_same_citation(self):
        self._enable()
        self._review()
        a = self._respond()
        b = self._respond()
        self.assertEqual(a, b)

    def test_no_confident_answer_without_quote_relation(self):
        self._enable()
        with self.store._connect() as db:
            db.execute(
                "UPDATE knowledge_claim_evidence SET quote='not in excerpt' "
                "WHERE id=?", (self.evidence_id,),
            )
        self._review("insufficient_quote")
        self.assertFalse(self._respond().eligible)
        self.assertEqual(self._respond().code, "not_support")


class EvidenceBoundaryTests(GroundedFixture):
    def test_human_insufficient_decision_abstains(self):
        self._enable()
        self._review("insufficient_quote")
        self.assertEqual(self._respond().code, "not_support")

    def test_human_contradiction_decision_abstains(self):
        self._enable()
        self._review("contradicts_quote")
        self.assertEqual(self._respond().code, "not_support")

    def test_latest_insufficient_overrides_old_support(self):
        self._enable()
        self._review()
        self._review("insufficient_quote")
        self.assertEqual(self._respond().code, "not_support")

    def test_new_excerpt_invalidates_old_human_support(self):
        self._enable()
        self._review()
        with self.store._connect() as db:
            db.execute(
                "UPDATE knowledge_items SET excerpt=? WHERE id=?",
                ("Original quote was revised.", self.knowledge_id),
            )
        self.assertEqual(self._respond().code, "stale_review")

    def test_changed_url_invalidates_manual_review(self):
        self._enable()
        self._review()
        with self.store._connect() as db:
            db.execute(
                "UPDATE knowledge_sources SET url=? WHERE knowledge_id=?",
                ("https://other.example.org/new", self.knowledge_id),
            )
        self.assertEqual(self._respond().code, "stale_review")

    def test_changed_claim_text_invalidates_manual_review(self):
        self._enable()
        self._review()
        with self.store._connect() as db:
            db.execute(
                "UPDATE knowledge_claims SET claim_text=? WHERE id=?",
                ("This is a revised claim", self.claim_id),
            )
        self.assertEqual(self._respond().code, "stale_review")

    def test_expired_evidence_cannot_be_cited(self):
        self._enable()
        self._review()
        self.assertEqual(self._respond(now=1000 + 31*86400).code, "source_expired")

    def test_rejected_claim_status_abstains(self):
        self._enable()
        with self.store._connect() as db:
            db.execute(
                "UPDATE knowledge_claims SET status='rejected' WHERE id=?",
                (self.claim_id,),
            )
        self._review()
        self.assertEqual(self._respond().code, "claim_status")

    def test_linked_source_removed_abstains_without_citation(self):
        self._enable()
        self._review()
        with self.store._connect() as db:
            db.execute(
                "DELETE FROM knowledge_sources WHERE knowledge_id=?",
                (self.knowledge_id,),
            )
        result = self._respond()
        self.assertFalse(result.eligible)
        self.assertIsNone(result.citation)

    def test_non_https_source_transport_abstains_without_citation(self):
        self._enable()
        with self.store._connect() as db:
            db.execute(
                "UPDATE knowledge_sources SET url=? WHERE knowledge_id=?",
                ("http://example.org/unsafe", self.knowledge_id),
            )
        self._review()
        result = self._respond()
        self.assertEqual(result.code, "inconsistent")
        self.assertIsNone(result.citation)

    def test_bidi_control_in_claim_is_refused(self):
        self._enable()
        with self.store._connect() as db:
            db.execute(
                "UPDATE knowledge_claims SET claim_text=? WHERE id=?",
                (CLAIM + chr(0x202e) + "ABC", self.claim_id),
            )
        self._review()
        self.assertEqual(self._respond().code, "ambiguous_claim")

    def test_current_conflicting_other_evidence_abstains(self):
        self._enable()
        self._review()
        second = self._add_second_evidence()
        self._review("contradicts_quote", evidence_id=second)
        self.assertEqual(self._respond().code, "conflicting")

    def test_stale_conflicting_other_evidence_does_not_count_as_current(self):
        self._enable()
        self._review()
        second = self._add_second_evidence()
        self._review("contradicts_quote", evidence_id=second)
        with self.store._connect() as db:
            db.execute(
                "UPDATE knowledge_claim_evidence SET quote=? WHERE id=?",
                ("quote changed", second),
            )
        # One old contradictory review is stale; the selected support remains current.
        self.assertTrue(self._respond().eligible)

    def test_unsupported_question_about_date_is_rejected(self):
        self._enable()
        self._review()
        self.assertEqual(
            self._respond("Kapan Arknights dirilis pada tahun 2019?").code,
            "topic_mismatch",
        )

    def test_partial_name_match_cannot_answer_unknown_genre(self):
        self._enable()
        self._review()
        self.assertEqual(self._respond("Apa genre Arknights?").code, "topic_mismatch")

    def test_question_includes_extra_uncovered_claim_abstains(self):
        self._enable()
        self._review()
        self.assertEqual(
            self._respond("Apakah Arknights permainan video seluler pertahanan menara gratis?").code,
            "topic_mismatch",
        )

    def test_negated_question_is_not_positive_claim(self):
        self._enable()
        self._review()
        self.assertEqual(
            self._respond("Apakah Arknights bukan permainan video seluler pertahanan menara?").code,
            "topic_mismatch",
        )

    def test_control_characters_in_question_rejected(self):
        self._enable()
        self._review()
        self.assertEqual(
            self._respond("Apakah Arknights permainan\nvideo seluler pertahanan menara?").code,
            "topic_mismatch",
        )

    def test_multiple_claim_sentences_are_refused(self):
        self._enable()
        with self.store._connect() as db:
            db.execute(
                "UPDATE knowledge_claims SET claim_text=? WHERE id=?",
                (CLAIM + ". Diterbitkan pada tahun tertentu", self.claim_id),
            )
        self._review()
        self.assertEqual(self._respond().code, "ambiguous_claim")

    def test_email_secret_in_candidate_is_not_output(self):
        self._enable()
        with self.store._connect() as db:
            db.execute(
                "UPDATE knowledge_claims SET claim_text=? WHERE id=?",
                (CLAIM + " password=PRIVATEKEY", self.claim_id),
            )
        self._review()
        result = self._respond()
        self.assertFalse(result.eligible)
        self.assertNotIn("PRIVATEKEY", result.response)

    def test_model_fabricated_reference_inside_claim_not_reused(self):
        self._enable()
        with self.store._connect() as db:
            db.execute(
                "UPDATE knowledge_claims SET claim_text=? WHERE id=?",
                (CLAIM + " [E3:9:9:FAKE]", self.claim_id),
            )
        self._review()
        self.assertFalse(self._respond().eligible)

    def test_grounding_match_only_on_bounded_explicit_anchors(self):
        self.assertTrue(_matches(QUESTION, CLAIM))
        self.assertFalse(_matches("Arknights?", CLAIM))
        self.assertFalse(_matches("Arknights dirilis pada 2020?", CLAIM))

    def test_multisentence_standalone_claim_rejected(self):
        self.assertIsNone(_single_claim_text("A is B. B is C."))
        self.assertIsNone(_single_claim_text(CLAIM + " password=abc123"))


class GroundedCliTests(GroundedFixture):
    def _cli(self, ai, command):
        with redirect_stdout(io.StringIO()) as output:
            result = handle_command(command, ai)
        self.assertTrue(result)
        return output.getvalue()

    def test_status_default_off_no_models_or_web(self):
        ai = Mock(settings=self.settings)
        self.assertIn("OFF", self._cli(ai, "/grounded-status"))
        ai.local.chat.assert_not_called()
        ai.local.embed.assert_not_called()
        ai.cloud.chat.assert_not_called()

    def test_disabled_grounded_answer_no_user_data_leak(self):
        ai = Mock(settings=self.settings)
        txt = self._cli(
            ai,
            f"/grounded-answer {self.claim_id} {self.evidence_id} {QUESTION}",
        )
        self.assertIn("OFF", txt)
        self.assertNotIn(CLAIM, txt)

    def test_missing_args_never_ask_for_permission(self):
        ai = Mock(settings=self.settings)
        with patch("builtins.input") as approve:
            out = self._cli(ai, "/grounded-answer 1")
        approve.assert_not_called()
        self.assertIn("Gunakan", out)

    def test_unknown_pair_does_not_trigger_llm(self):
        self._enable()
        ai = Mock(settings=self.settings)
        out = self._cli(ai, "/grounded-answer 900 901 Apakah Arknights permainan video?")
        self.assertIn("Belum cukup bukti", out)
        ai.local.chat.assert_not_called()
        ai.local.chat_stream.assert_not_called()
        ai.cloud.chat.assert_not_called()

    def test_real_command_after_synthetic_human_review(self):
        self._enable()
        self._review()
        ai = Mock(settings=self.settings)
        ai.history = [{"role": "user", "content": "unrelated task data"}]
        before = list(ai.history)
        # Fixture source was indexed at Unix t=1000 and expires after
        # 30 days. CLI intentionally has no clock override, so pin its
        # clock to the same synthetic timeline as _respond(now=2000).
        # Do NOT disable the real source freshness check to fix this test.
        with patch(
            "satou.research.grounded_answer_contract.time.time",
            return_value=2000,
        ):
            out = self._cli(
                ai,
                f"/grounded-answer {self.claim_id} {self.evidence_id} {QUESTION}",
            )
        self.assertIn("[E3:", out)
        self.assertIn("belum diverifikasi", out)
        self.assertEqual(ai.history, before)
        ai.local.chat.assert_not_called()
        ai.local.embed.assert_not_called()
        ai.cloud.chat.assert_not_called()
        ai.memory.log.assert_not_called()
        ai.memory.remember.assert_not_called()

    def test_cli_real_clock_expired_source_abstains(self):
        self._enable()
        self._review()
        ai = Mock(settings=self.settings)
        # The same source *must* be rejected with a clock past TTL,
        # even though an E2 supports_quote review was already saved.
        with patch(
            "satou.research.grounded_answer_contract.time.time",
            return_value=1000 + 31 * 86400,
        ):
            out = self._cli(
                ai,
                f"/grounded-answer {self.claim_id} {self.evidence_id} {QUESTION}",
            )
        self.assertIn("kedaluwarsa", out)
        self.assertNotIn("[E3:", out)
        ai.local.chat.assert_not_called()
        ai.local.embed.assert_not_called()
        ai.cloud.chat.assert_not_called()

    def test_invalid_extra_command_never_calls_provider(self):
        self._enable()
        self._review()
        ai = Mock(settings=self.settings)
        out = self._cli(ai, "/grounded-answer 1 1")
        self.assertIn("Gunakan", out)
        ai.local.chat.assert_not_called()

    def test_disabled_human_ledger_write_still_allows_readonly_e3_if_review_exists(self):
        self._enable()
        self._review()
        self.settings.evidence_ledger_write_enabled = False
        result = self._respond()
        self.assertTrue(result.eligible)
        self.assertIn("[E3:", result.response)


if __name__ == "__main__":
    unittest.main()
