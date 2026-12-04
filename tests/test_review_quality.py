"""v5.10.2: local immutable review-quality warning tests.

Synthetic public claims, temporary SQLite, no model or internet.
"""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.memory.claims import ClaimStore
from satou.memory.evidence_review import EvidenceReviewStore
from satou.memory.knowledge import KnowledgeStore
from satou.memory.review_quality import ReviewQualityStore, POLICY_VERSION
from satou.tools.research_manager import quality_audit, quality_scan
from satou.tools.web_search import SearchResult

MODEL = "qwen3.5:2b"
CLAIMS = [
    ("Hollow Knight is a proof that games do not need expensive graphics "
     "to become masterpieces.", "entails", "direct_statement",
     "subjective_as_objective"),
    ("Hollow Knight was officially released for Microsoft Windows.",
     "insufficient", "subjective_opinion", "objective_labelled_opinion"),
    ("The kingdom lies beneath the town of Dirtmouth.",
     "insufficient", "subjective_opinion", "objective_labelled_opinion"),
    ("Hollow Knight is a classically styled 2D action adventure.",
     "entails", "direct_statement", "no_obvious_issue"),
    ("Hollow Knight has sold 15 million copies worldwide.",
     "entails", "direct_statement", "numeric_needs_corroboration"),
]


class QualityFixture(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.knowledge = KnowledgeStore(self.directory)
        self.claims = ClaimStore(self.knowledge)
        self.legacy = EvidenceReviewStore(self.knowledge)
        for i, (claim, verdict, reason, _expected) in enumerate(CLAIMS):
            self.knowledge.add_sources([
                SearchResult("Hollow Knight source " + str(i),
                             "https://example.org/" + str(i), claim)
            ])
            with self.knowledge._connect() as db:
                source_id = db.execute(
                    "SELECT id FROM knowledge_items ORDER BY id DESC LIMIT 1"
                ).fetchone()[0]
            accepted = self.claims.commit(source_id, MODEL, json.dumps({
                "claims": [{"claim": claim, "evidence_quote": claim}]}))
            self.assertEqual(accepted, (1, 1, True))
            pair = self.legacy.pending(MODEL, limit=5)[-1]
            self.assertTrue(self.legacy.save(
                pair, MODEL, verdict, reason, method="model"))
        self.store = ReviewQualityStore(self.knowledge)
        self.settings = SimpleNamespace(
            data_dir=self.directory, knowledge_enabled=True,
            knowledge_claims_enabled=True, knowledge_review_enabled=True,
            knowledge_review_model=MODEL, research_mode="hybrid",
            research_local_queue=True,
        )

    def snapshot(self):
        with self.knowledge._connect() as db:
            return {
                "claims": db.execute(
                    "SELECT * FROM knowledge_claims ORDER BY id").fetchall(),
                "evidence": db.execute(
                    "SELECT * FROM knowledge_claim_evidence ORDER BY id"
                ).fetchall(),
                "review": db.execute(
                    "SELECT * FROM knowledge_evidence_reviews ORDER BY id"
                ).fetchall(),
            }


class QualityAuditTests(QualityFixture):
    def test_known_subjective_false_positive_is_flagged(self):
        self.store.scan()
        row = {r.claim_id: r.code for r in self.store.list_quality()}
        self.assertEqual(row[1], "subjective_as_objective")

    def test_objective_windows_release_not_opinion(self):
        self.store.scan()
        row = {r.claim_id: r.code for r in self.store.list_quality()}
        self.assertEqual(row[2], "objective_labelled_opinion")

    def test_objective_dirtmouth_location_not_opinion(self):
        self.store.scan()
        row = {r.claim_id: r.code for r in self.store.list_quality()}
        self.assertEqual(row[3], "objective_labelled_opinion")

    def test_steam_direct_statement_not_flagged(self):
        self.store.scan()
        row = {r.claim_id: r.code for r in self.store.list_quality()}
        self.assertEqual(row[4], "no_obvious_issue")

    def test_sales_number_needs_second_source(self):
        self.store.scan()
        row = {r.claim_id: r.code for r in self.store.list_quality()}
        self.assertEqual(row[5], "numeric_needs_corroboration")

    def test_historical_claims_reviews_evidence_untouched(self):
        before = self.snapshot()
        self.assertEqual(self.store.scan()["new"], 5)
        self.assertEqual(self.snapshot(), before)

    def test_repeat_scan_is_idempotent(self):
        first = self.store.scan()
        second = self.store.scan()
        self.assertEqual(first["new"], 5)
        self.assertEqual(second["new"], 0)
        self.assertEqual(second["unchanged"], 5)

    def test_quality_audit_does_not_use_model_or_web(self):
        self.store.scan()
        ai = Mock(settings=self.settings)
        with patch("satou.cli.search_web") as web, \
             patch("builtins.input") as permission, \
             redirect_stdout(io.StringIO()) as stdout:
            handle_command("/knowledge-quality-audit 20", ai)
        self.assertIn("subjective_as_objective", stdout.getvalue())
        ai.local.chat.assert_not_called()
        ai.cloud.chat.assert_not_called()
        web.assert_not_called()
        permission.assert_not_called()

    def test_quality_scan_does_not_run_cloud_or_web(self):
        ai = Mock(settings=self.settings)
        with patch("satou.cli.search_web") as web, \
             redirect_stdout(io.StringIO()) as stdout:
            handle_command("/knowledge-quality-scan 20", ai)
        self.assertIn("Dipindai: 5", stdout.getvalue())
        ai.local.chat.assert_not_called()
        ai.cloud.chat.assert_not_called()
        web.assert_not_called()

    def test_quality_scan_exposes_no_raw_snippets(self):
        lines = quality_scan(self.settings)
        self.assertNotIn("Hollow Knight was officially", "\n".join(lines))
        self.assertNotIn("https://example.org", "\n".join(lines))
        self.assertIn("no_obvious_issue", self.store.counts())

    def test_bogus_policy_cannot_write_over_prior(self):
        self.store.scan()
        before = self.snapshot()
        with self.assertRaises(ValueError):
            self.store.scan(policy_version="review-quality-v0")
        self.assertEqual(self.snapshot(), before)

    def test_changed_source_is_flagged_in_new_db_only(self):
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_items SET excerpt=excerpt||' updated' "
                "WHERE id=1"
            )
        self.store.scan()
        by_claim = {r.claim_id: r.code for r in self.store.list_quality()}
        self.assertEqual(by_claim[1], "stale_original_review")

    def test_invalid_limit_rejected(self):
        with self.assertRaises(ValueError):
            self.store.scan(limit=0)
        with self.assertRaises(ValueError):
            self.store.list_quality(limit=21)

    def test_reopening_sqlite_preserves_immutable_policy_records(self):
        self.store.scan()
        reopened = ReviewQualityStore(KnowledgeStore(self.directory))
        self.assertEqual(len(reopened.list_quality()), 5)
        self.assertEqual(self.legacy.stats(MODEL)["reviewed"], 5)

    def test_original_candidate_statuses_preserved(self):
        self.store.scan()
        self.assertEqual(
            {r.status for r in self.claims.list_claims()}, {"candidate"})

    def test_disabled_flag_has_no_scan(self):
        self.settings.knowledge_review_enabled = False
        self.assertIn("Aktifkan", "\n".join(quality_scan(self.settings)))
        with self.knowledge._connect() as db:
            count = db.execute(
                "SELECT COUNT(*) FROM knowledge_review_quality"
            ).fetchone()[0]
        self.assertEqual(count, 0)


if __name__ == "__main__":
    unittest.main()
