"""v5.14 phase 1 — synthetic offline regression tests for unified assessment."""
import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from test_research_queue import QueueFixture, MODEL
from satou.cli import handle_command
from satou.memory.claims import ClaimStore
from satou.memory.evidence_review import _evidence_key
from satou.memory.knowledge import KnowledgeStore
from satou.research.dependency_review import DependencyReviewStore
from satou.research.provenance_registry import ProvenanceRegistry
from satou.research.unified_assessment import (
    assess_claim, format_assessment, MAX_CLAIM_URLS,
)
from satou.tools.web_search import SearchResult

A12 = "amber cobalt dahlia ember forest glacier harbor island juniper kettle lantern meadow"
B12 = "north olive pine quartz river stone tulip umber velvet willow xenon yellow"
C12 = "zebra acorn berry coral desert elm fig granite hazel indigo jade kiwi"


class UnifiedAssessmentTests(QueueFixture):
    def _add(self, title, url, excerpt, *, link=True):
        self.knowledge.add_sources([SearchResult(title, url, excerpt)])
        with self.knowledge._connect() as db:
            row = db.execute(
                "SELECT knowledge_id,id FROM knowledge_sources WHERE url=?",
                (url,)
            ).fetchone()
            self.assertIsNotNone(row)
            knowledge_id, source_id = map(int, row)
            if link:
                db.execute(
                    "INSERT INTO knowledge_claim_evidence "
                    "(claim_id,knowledge_id,quote) VALUES(3,?,?)",
                    (knowledge_id, excerpt[:260])
                )
            return source_id

    def _snapshot(self):
        with self.knowledge._connect() as db:
            tables = [r[0] for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "ORDER BY name"
            ).fetchall()]
            names = (
                "knowledge_items", "knowledge_sources",
                "knowledge_claims", "knowledge_claim_evidence",
                "knowledge_evidence_reviews",
                "knowledge_source_provenance",
                "knowledge_source_dependency_reviews",
            )
            return {
                "tables": tables,
                **{name: db.execute(
                    "SELECT * FROM " + name + " ORDER BY id"
                ).fetchall() for name in names if name in tables}
            }

    def _add_linked_pair(self):
        a = self._add(
            "A", "https://one.example.org/article",
            A12 + " an article with an unrelated unique first ending."
        )
        b = self._add(
            "B", "https://two.example.org/article",
            A12 + " an article with a different second ending."
        )
        return a, b

    def test_single_evidence_needs_more_not_independent(self):
        result = assess_claim(self.knowledge, 3)
        self.assertEqual(result.claim_evidence.linked_total, 1)
        self.assertEqual(result.linked_urls_total, 1)
        self.assertEqual(result.observed_urls, 1)
        self.assertEqual(result.relevant_pairs, ())
        self.assertIn("needs_more_evidence", result.flags)
        self.assertIn("independence_unconfirmed", result.flags)
        self.assertNotIn("possible_source_dependency", result.flags)

    def test_read_only_no_new_database_tables_or_mutations(self):
        before = self._snapshot()
        lines = format_assessment(assess_claim(self.knowledge, 3))
        self.assertEqual(before, self._snapshot())
        self.assertIn("BUKAN fact check", "\n".join(lines))
        self.assertNotIn("knowledge_source_dependency_reviews",
                         self._snapshot()["tables"])
        self.assertNotIn("knowledge_source_provenance",
                         self._snapshot()["tables"])

    def test_two_urls_same_knowledge_are_candidate_not_two_evidence(self):
        self.knowledge.add_sources([
            SearchResult(
                "Second URL", "https://mirror.example.org/post",
                "Hollow Knight is a 2D action adventure."
            )
        ])
        result = assess_claim(self.knowledge, 3)
        self.assertEqual(result.claim_evidence.linked_total, 1)
        self.assertEqual(result.linked_urls_total, 2)
        self.assertEqual(len(result.relevant_pairs), 1)
        self.assertEqual(result.relevant_pairs[0].signals,
                         ("same_knowledge_item",))
        self.assertIn("possible_source_dependency", result.flags)
        self.assertIn("needs_more_evidence", result.flags)

    def test_separate_linked_items_with_repeated_twelve_words(self):
        self._add_linked_pair()
        result = assess_claim(self.knowledge, 3)
        self.assertEqual(result.claim_evidence.linked_total, 3)
        self.assertEqual([(p.source_a, p.source_b)
                          for p in result.relevant_pairs], [(4, 5)])
        self.assertEqual(result.relevant_pairs[0].signals,
                         ("shared_12_word_run",))

    def test_very_similar_unlinked_results_do_not_count(self):
        self._add(
            "Linked", "https://linked.example.org/article",
            A12 + " text restricted to a genuinely linked evidence.",
        )
        self._add(
            "Unlinked", "https://other.example.org/article",
            A12 + " text copied onto a search result, but not linked.",
            link=False,
        )
        result = assess_claim(self.knowledge, 3)
        self.assertEqual(result.linked_urls_total, 2)
        self.assertEqual(result.relevant_pairs, ())
        self.assertIn("independence_unconfirmed", result.flags)

    def test_same_hostname_does_not_create_dependency(self):
        self._add(
            "Different", "https://example.org/another-topic",
            B12 + " a different subject and distinctly different text.",
        )
        result = assess_claim(self.knowledge, 3)
        self.assertEqual(result.claim_evidence.linked_total, 2)
        self.assertEqual(result.relevant_pairs, ())
        self.assertNotIn("possible_source_dependency", result.flags)

    def test_manual_provenance_counts_only_linked_and_current(self):
        self._add(
            "Unlinked", "https://unlinked.example.org/article",
            C12 + " a lengthy unrelated entry.", link=False
        )
        registry = ProvenanceRegistry(self.knowledge)
        registry.commit(
            registry.preview(3, '{"publisher":"Human Annotated Studio"}'),
            approved=True
        )
        registry.commit(
            registry.preview(4, '{"publisher":"Other Unlinked Studio"}'),
            approved=True
        )
        result = assess_claim(self.knowledge, 3)
        self.assertEqual(result.provenance_current, 1)
        self.assertEqual(result.provenance_stale, 0)
        report = "\n".join(format_assessment(result))
        self.assertNotIn("Human Annotated Studio", report)
        self.assertNotIn("Other Unlinked Studio", report)

    def test_stale_manual_provenance_warns_without_promotion(self):
        registry = ProvenanceRegistry(self.knowledge)
        registry.commit(
            registry.preview(3, '{"publisher":"A Publisher"}'),
            approved=True
        )
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_sources SET source_title='Updated title' "
                "WHERE id=3"
            )
        result = assess_claim(self.knowledge, 3)
        self.assertEqual(result.provenance_current, 0)
        self.assertEqual(result.provenance_stale, 1)
        self.assertIn("human_review_required", result.flags)

    def test_manual_possible_reprint_candidate_without_copied_words(self):
        a = self._add(
            "Original", "https://origin.example.org/article",
            A12 + " unique source text."
        )
        b = self._add(
            "Derived", "https://derived.example.org/article",
            B12 + " distinct source text."
        )
        registry = ProvenanceRegistry(self.knowledge)
        registry.commit(registry.preview(
            b, '{"relationship":"possible_reprint",'
               '"original_url":"https://origin.example.org/article"}'
        ), approved=True)
        result = assess_claim(self.knowledge, 3)
        self.assertEqual([(p.source_a, p.source_b)
                          for p in result.relevant_pairs], [(a, b)])
        self.assertEqual(result.relevant_pairs[0].signals,
                         ("manual_possible_reprint",))

    def test_current_human_review_reported_as_unverified(self):
        a, b = self._add_linked_pair()
        registry = DependencyReviewStore(self.knowledge)
        registry.commit(
            registry.preview(a, b, "possible_dependency"),
            approved=True
        )
        result = assess_claim(self.knowledge, 3)
        self.assertEqual(result.relevant_pairs[0].manual_review,
                         "possible_dependency")
        self.assertEqual(result.relevant_pairs[0].review_version, 1)
        self.assertFalse(result.relevant_pairs[0].stale_review)
        self.assertIn("human_review_required", result.flags)

    def test_stale_human_review_warns_and_retains_history(self):
        a, b = self._add_linked_pair()
        registry = DependencyReviewStore(self.knowledge)
        registry.commit(
            registry.preview(a, b, "insufficient_evidence"),
            approved=True
        )
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_sources SET source_title='Updated' WHERE id=?",
                (a,)
            )
        result = assess_claim(self.knowledge, 3)
        self.assertTrue(result.relevant_pairs[0].stale_review)
        self.assertIn("human_review_required", result.flags)

    def test_historical_review_without_current_edge_is_flagged(self):
        a, b = self._add_linked_pair()
        store = DependencyReviewStore(self.knowledge)
        store.commit(
            store.preview(a, b, "possible_dependency"),
            approved=True
        )
        with self.knowledge._connect() as db:
            kid = db.execute(
                "SELECT knowledge_id FROM knowledge_sources WHERE id=?",
                (b,)
            ).fetchone()[0]
            db.execute(
                "UPDATE knowledge_items SET excerpt=? WHERE id=?",
                (B12 + " completely different text without overlap.", kid)
            )
        result = assess_claim(self.knowledge, 3)
        self.assertEqual(result.relevant_pairs, ())
        self.assertEqual(result.historical_pairs_without_signal, 1)
        self.assertIn("human_review_required", result.flags)
        self.assertIn("independence_unconfirmed", result.flags)
        self.assertIn("Riwayat review pasangan tanpa edge saat ini: 1",
                      "\n".join(format_assessment(result)))

    def test_rejected_hypothesis_never_means_independence_verified(self):
        a, b = self._add_linked_pair()
        registry = DependencyReviewStore(self.knowledge)
        registry.commit(
            registry.preview(a, b, "rejected_hypothesis"),
            approved=True
        )
        result = assess_claim(self.knowledge, 3)
        self.assertEqual(result.relevant_pairs[0].manual_review,
                         "rejected_hypothesis")
        self.assertIn("possible_source_dependency", result.flags)
        self.assertNotIn("verified", " ".join(result.flags))
        self.assertIn("TIDAK membuktikan independensi",
                      "\n".join(format_assessment(result)))

    def test_evidence_reviewer_disagreement_becomes_human_warning(self):
        with self.knowledge._connect() as db:
            row = db.execute(
                "SELECT c.claim_text,k.title,k.excerpt,e.quote,e.id "
                "FROM knowledge_claim_evidence e "
                "JOIN knowledge_claims c ON c.id=e.claim_id "
                "JOIN knowledge_items k ON k.id=e.knowledge_id "
                "WHERE e.claim_id=3 ORDER BY e.id LIMIT 1"
            ).fetchone()
            fp = _evidence_key(*row[:4])
            db.execute(
                "INSERT INTO knowledge_evidence_reviews "
                "(claim_evidence_id,claim_id,reviewer_model,"
                "evidence_fingerprint,verdict,reason_code,method,reviewed_at) "
                "VALUES (?,3,'second-reviewer',?,'contradicts',"
                "'direct_negation','model',1)",
                (row[4], fp)
            )
        result = assess_claim(self.knowledge, 3)
        self.assertTrue(result.claim_evidence.reviewer_disagreement)
        self.assertIn("human_review_required", result.flags)

    def test_stale_local_evidence_review_does_not_count_as_current(self):
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_items SET excerpt=excerpt || ' changed' "
                "WHERE id=3"
            )
        result = assess_claim(self.knowledge, 3)
        self.assertGreater(result.claim_evidence.total_stale_reviews, 0)
        self.assertIn("human_review_required", result.flags)
        self.assertIn("needs_more_evidence", result.flags)

    def test_missing_scope_anchor_is_warning_not_factual_contradiction(self):
        text = "Hollow Knight was released for Windows in 2017."
        with self.knowledge._connect() as db:
            db.execute(
                "INSERT INTO knowledge_claims "
                "(claim_key,claim_text,status,extractor_model,created_at) "
                "VALUES(?,?,'candidate',?,1)",
                (hashlib.sha256(text.encode()).hexdigest(), text, MODEL)
            )
            cid = int(db.execute("SELECT MAX(id) FROM knowledge_claims")
                      .fetchone()[0])
            db.execute(
                "INSERT INTO knowledge_claim_evidence "
                "(claim_id,knowledge_id,quote) VALUES(?,?,?)",
                (cid, 3, "Hollow Knight is a 2D action adventure.")
            )
        result = assess_claim(self.knowledge, cid)
        self.assertIn("year_not_anchored",
                      result.claim_evidence.inspected[0].scope_warnings)
        self.assertIn("human_review_required", result.flags)

    def test_sources_outside_latest_twenty_flag_partial(self):
        self.knowledge.add_sources([
            SearchResult(
                "Same snippet different URL", "https://mirror.example.org/p",
                "Hollow Knight is a 2D action adventure."
            )
        ])
        for i in range(22):
            self.knowledge.add_sources([
                SearchResult(
                    f"Different {i}", f"https://fresh{i}.example.org/post",
                    f"A distinct short new topic with identifier {i} "
                    "and a separate description of content."
                )
            ])
        result = assess_claim(self.knowledge, 3)
        self.assertIn("audit_partial", result.flags)
        self.assertEqual(result.urls_in_cluster_window, 0)
        self.assertEqual(result.relevant_pairs, ())
        self.assertIn("independence_unconfirmed", result.flags)

    def test_more_than_five_evidence_items_partial(self):
        for i in range(6):
            self._add(
                f"Extra {i}", f"https://host{i}.example.org/entry",
                A12 + f" item {i} has its own individual conclusion."
            )
        result = assess_claim(self.knowledge, 3)
        self.assertEqual(result.claim_evidence.linked_total, 7)
        self.assertEqual(len(result.claim_evidence.inspected), 5)
        self.assertIn("audit_partial", result.flags)

    def test_more_than_forty_urls_partial_without_leaking(self):
        for i in range(MAX_CLAIM_URLS + 2):
            self.knowledge.add_sources([
                SearchResult(
                    "Same source", f"https://host{i}.example.org/p",
                    "Hollow Knight is a 2D action adventure."
                )
            ])
        result = assess_claim(self.knowledge, 3)
        self.assertEqual(result.linked_urls_total, MAX_CLAIM_URLS + 3)
        self.assertEqual(result.observed_urls, MAX_CLAIM_URLS)
        self.assertIn("audit_partial", result.flags)
        self.assertLessEqual(len(result.relevant_pairs), 190)

    def test_private_and_non_candidate_claims_rejected(self):
        with self.assertRaises(ValueError):
            assess_claim(self.knowledge, 999)
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_claims SET status='supported' WHERE id=3"
            )
        with self.assertRaises(ValueError):
            assess_claim(self.knowledge, 3)

    def test_sensitive_candidate_claim_is_rejected_without_output_leak(self):
        raw = "My private password=TOP_SECRET must never be researched"
        with self.knowledge._connect() as db:
            db.execute(
                "INSERT INTO knowledge_claims "
                "(claim_key,claim_text,status,extractor_model,created_at) "
                "VALUES(?,?,'candidate',?,1)",
                (hashlib.sha256(raw.encode()).hexdigest(), raw, MODEL)
            )
            cid = int(db.execute(
                "SELECT MAX(id) FROM knowledge_claims"
            ).fetchone()[0])
        with self.assertRaises(ValueError):
            assess_claim(self.knowledge, cid)
        ai = Mock(settings=self.settings)
        with redirect_stdout(io.StringIO()) as output:
            handle_command(f"/research-assessment {cid}", ai)
        self.assertIn("Assessment ditolak", output.getvalue())
        self.assertNotIn("TOP_SECRET", output.getvalue())

    def test_enabled_but_missing_db_never_creates_sqlite(self):
        with tempfile.TemporaryDirectory() as directory:
            self.settings.data_dir = Path(directory)
            ai = Mock(settings=self.settings)
            with redirect_stdout(io.StringIO()) as output:
                handle_command("/research-assessment 3", ai)
            self.assertIn("belum tersedia", output.getvalue())
            self.assertFalse((Path(directory) / "satou_knowledge.db").exists())

    def test_cli_read_only_no_network_models_consent_or_db_write(self):
        before = self._snapshot()
        ai = Mock(settings=self.settings)
        with redirect_stdout(io.StringIO()) as out, \
                patch("satou.cli.search_web") as search, \
                patch("builtins.input") as consent:
            handle_command("/research-assessment 3", ai)
        text = out.getvalue()
        self.assertIn("Unified Evidence Assessment claim #3", text)
        self.assertIn("needs_more_evidence", text)
        self.assertEqual(before, self._snapshot())
        consent.assert_not_called()
        search.assert_not_called()
        ai.local.chat.assert_not_called()
        ai.cloud.chat.assert_not_called()

    def test_disabled_cli_never_creates_knowledge_store(self):
        with tempfile.TemporaryDirectory() as folder:
            settings = self.settings
            settings.knowledge_enabled = False
            settings.data_dir = Path(folder)
            ai = Mock(settings=settings)
            with redirect_stdout(io.StringIO()) as output:
                handle_command("/research-assessment 3", ai)
            self.assertIn("memerlukan Knowledge Store", output.getvalue())
            self.assertFalse((Path(folder) / "satou_knowledge.db").exists())

    def test_oversized_cli_claim_id_is_rejected_safely(self):
        ai = Mock(settings=self.settings)
        with redirect_stdout(io.StringIO()) as output, \
                patch("builtins.input") as consent:
            handle_command("/research-assessment " + "9" * 5000, ai)
        self.assertIn("Assessment ditolak", output.getvalue())
        consent.assert_not_called()


if __name__ == "__main__":
    unittest.main()
