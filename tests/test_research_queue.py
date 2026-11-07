"""SATOU v5.11 local Research Queue regressions (fully offline).

Use only temporary SQLite and fake local model. Never call network/cloud,
even for /research-run, which is deliberately not implemented yet.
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
from satou.research.queue import ResearchQueueStore
from satou.tools.research_manager import (
    research_cancel, research_enqueue, research_list,
    research_local, research_plan, research_status,
)
from satou.tools.web_search import SearchResult

MODEL = "qwen3.5:2b"
CLAIMS = [
    ("Hollow Knight was officially released for Windows.",
     "insufficient", "subjective_opinion"),
    ("Hollow Knight becomes a masterpiece.",
     "entails", "direct_statement"),
    ("Hollow Knight is a 2D action adventure.",
     "entails", "direct_statement"),
]


class QueueFixture(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.knowledge = KnowledgeStore(self.directory)
        self.claims = ClaimStore(self.knowledge)
        self.reviews = EvidenceReviewStore(self.knowledge)
        for i, (claim, verdict, reason) in enumerate(CLAIMS):
            self.knowledge.add_sources([
                SearchResult("Hollow Knight Source " + str(i),
                             "https://example.org/" + str(i), claim)
            ])
            with self.knowledge._connect() as db:
                item_id = db.execute(
                    "SELECT id FROM knowledge_items ORDER BY id DESC LIMIT 1"
                ).fetchone()[0]
            self.assertEqual(self.claims.commit(item_id, MODEL, json.dumps({
                "claims": [{"claim": claim, "evidence_quote": claim}]})),
                (1, 1, True))
            pair = self.reviews.pending(MODEL, limit=5)[-1]
            self.assertTrue(self.reviews.save(
                pair, MODEL, verdict, reason, method="model"))
        self.queue = ResearchQueueStore(self.knowledge)
        self.settings = SimpleNamespace(
            data_dir=self.directory, knowledge_enabled=True,
            knowledge_claims_enabled=True, knowledge_review_enabled=True,
            research_mode="hybrid", research_local_queue=True,
        )

    def _legacy_snapshot(self):
        with self.knowledge._connect() as db:
            return (
                db.execute("SELECT * FROM knowledge_claims ORDER BY id").fetchall(),
                db.execute("SELECT * FROM knowledge_claim_evidence "
                           "ORDER BY id").fetchall(),
                db.execute("SELECT * FROM knowledge_evidence_reviews "
                           "ORDER BY id").fetchall(),
            )


class LocalResearchQueueTests(QueueFixture):
    def test_offline_plan_identifies_inconsistent_reason(self):
        plan = self.queue.plan(1)
        self.assertEqual(plan["gap_code"], "inconsistent_reason")
        self.assertGreaterEqual(plan["local_sources"], 1)

    def test_opinion_false_positive_is_gap_not_verified(self):
        self.assertEqual(self.queue.gap(2), "subjective_claim")

    def test_direct_support_still_requires_independent_evidence(self):
        self.assertEqual(self.queue.gap(3), "insufficient_evidence")

    def test_enqueue_is_idempotent_and_does_not_modify_old_data(self):
        before = self._legacy_snapshot()
        first, was_new = self.queue.enqueue(1)
        second, was_new_again = self.queue.enqueue(1)
        self.assertTrue(was_new)
        self.assertFalse(was_new_again)
        self.assertEqual(first, second)
        self.assertEqual(before, self._legacy_snapshot())
        with self.knowledge._connect() as db:
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM knowledge_research_events"
                           ).fetchone()[0], 1)

    def test_status_queue_empty_then_enqueued(self):
        self.assertEqual(self.queue.stats()["queued_local"], 0)
        self.queue.enqueue(1)
        self.assertEqual(self.queue.stats()["queued_local"], 1)
        self.assertEqual(len(self.queue.list_jobs()), 1)

    def test_local_check_never_means_web_permission_granted(self):
        id_, _ = self.queue.enqueue(1)
        before = self._legacy_snapshot()
        plan = self.queue.local_check(id_)
        self.assertEqual(plan["claim_id"], 1)
        self.assertEqual(self.queue.get(id_).state, "needs_human_review")
        self.assertEqual(before, self._legacy_snapshot())
        self.assertEqual(self.queue.stats()["needs_human_review"], 1)

    def test_direct_fact_goes_to_web_permission_not_human_review(self):
        id_, _ = self.queue.enqueue(3)
        plan = self.queue.local_check(id_)
        self.assertTrue(plan["web_required"])
        self.assertFalse(plan["human_review_required"])
        self.assertEqual(self.queue.get(id_).state, "needs_web_permission")

    def test_opinion_problem_does_not_need_web_approval(self):
        id_, _ = self.queue.enqueue(2)
        plan = self.queue.local_check(id_)
        self.assertFalse(plan["web_required"])
        self.assertTrue(plan["human_review_required"])
        self.assertEqual(self.queue.get(id_).state, "needs_human_review")

    def test_local_check_idempotent_without_extra_event(self):
        id_, _ = self.queue.enqueue(3)
        self.queue.local_check(id_)
        self.queue.local_check(id_)
        with self.knowledge._connect() as db:
            events = db.execute(
                "SELECT code,COUNT(*) FROM knowledge_research_events "
                "GROUP BY code"
            ).fetchall()
        self.assertEqual(dict(events), {"queued": 1, "local_checked": 1})

    def test_cancelled_job_never_resumes(self):
        id_, _ = self.queue.enqueue(2)
        self.assertTrue(self.queue.cancel(id_))
        self.assertEqual(self.queue.get(id_).state, "cancelled")
        self.assertFalse(self.queue.cancel(id_))
        with self.assertRaises(ValueError):
            self.queue.local_check(id_)

    def test_cancel_after_local_check(self):
        id_, _ = self.queue.enqueue(1)
        self.queue.local_check(id_)
        self.assertTrue(self.queue.cancel(id_))
        self.assertEqual(self.queue.get(id_).state, "cancelled")

    def test_stale_claim_version_cannot_inherit_queue_permission_state(self):
        item, _ = self.queue.enqueue(1)
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_claims SET claim_text=? WHERE id=1",
                ("Hollow Knight now has another release description.",)
            )
        with self.assertRaises(ValueError):
            self.queue.local_check(item)
        self.assertEqual(self.queue.get(item).state, "queued_local")

    def test_reopened_database_keeps_jobs_without_auto_execution(self):
        id_, _ = self.queue.enqueue(1)
        self.queue.local_check(id_)
        reopened = ResearchQueueStore(KnowledgeStore(self.directory))
        self.assertEqual(reopened.get(id_).state, "needs_human_review")
        self.assertEqual(reopened.stats()["queued_local"], 0)
        self.assertEqual(len(reopened.list_jobs()), 1)

    def test_personal_email_rejected_and_not_persisted(self):
        import hashlib
        claim = "The user's email is someone@example.com"
        with self.knowledge._connect() as db:
            db.execute(
                "INSERT INTO knowledge_claims "
                "(claim_key,claim_text,status,extractor_model,created_at) "
                "VALUES(?,?,'candidate',?,1)",
                (hashlib.sha256(claim.encode()).hexdigest(), claim, MODEL)
            )
            cid = db.execute("SELECT max(id) FROM knowledge_claims").fetchone()[0]
        with self.assertRaises(ValueError):
            self.queue.enqueue(cid)
        self.assertEqual(self.queue.list_jobs(), [])

    def test_private_api_key_rejected(self):
        import hashlib
        claim = "my API_KEY=sk_fake_123456 should never go online"
        with self.knowledge._connect() as db:
            db.execute(
                "INSERT INTO knowledge_claims "
                "(claim_key,claim_text,status,extractor_model,created_at) "
                "VALUES(?,?,'candidate',?,1)",
                (hashlib.sha256(claim.encode()).hexdigest(), claim, MODEL)
            )
            cid = db.execute("SELECT max(id) FROM knowledge_claims").fetchone()[0]
        with self.assertRaises(ValueError):
            self.queue.plan(cid)
        self.assertEqual(self.queue.list_jobs(), [])

    def test_invalid_claim_or_priority_rejected(self):
        with self.assertRaises(ValueError):
            self.queue.enqueue(0)
        with self.assertRaises(ValueError):
            self.queue.enqueue(1, priority=0)
        with self.assertRaises(ValueError):
            self.queue.list_jobs(21)
        with self.assertRaises(ValueError):
            self.queue.get(999)

    def test_cli_plan_local_check_and_status_without_external_calls(self):
        ai = Mock(settings=self.settings)
        with patch("satou.cli.search_web") as web, \
             patch("builtins.input") as permission, \
             redirect_stdout(io.StringIO()) as output:
            handle_command("/research-plan 1", ai)
            handle_command("/research-enqueue 1", ai)
            handle_command("/research-local 1", ai)
            handle_command("/research-status", ai)
        self.assertIn("needs_human_review", output.getvalue())
        ai.local.chat.assert_not_called()
        ai.cloud.chat.assert_not_called()
        web.assert_not_called()
        permission.assert_not_called()

    def test_research_run_cannot_contact_internet(self):
        id_, _ = self.queue.enqueue(1)
        self.settings.research_web_mode = "manual"
        self.settings.web_search_mode = "manual"
        self.settings.research_max_web_requests_per_run = 1
        ai = Mock(settings=self.settings)
        with patch("satou.cli.search_web") as web, \
             patch("builtins.input") as permission, \
             redirect_stdout(io.StringIO()) as output:
            handle_command(f"/research-run {id_}", ai)
        self.assertIn("/research-local", output.getvalue())
        ai.local.chat.assert_not_called()
        ai.cloud.chat.assert_not_called()
        web.assert_not_called()
        permission.assert_not_called()

    def test_disabled_hybrid_mode_blocks_all_queue_entry_points(self):
        self.settings.research_mode = "off"
        self.assertIn("belum", "\n".join(research_status(self.settings)))
        self.assertIn("belum", "\n".join(research_enqueue(self.settings, 1)))
        self.assertEqual(self.queue.list_jobs(), [])

    def test_cli_cancel_keeps_original_claims(self):
        original = self._legacy_snapshot()
        item, _ = self.queue.enqueue(3)
        self.assertIn("dibatalkan", "\n".join(
            research_cancel(self.settings, item)))
        self.assertEqual(self._legacy_snapshot(), original)
        self.assertEqual(self.queue.get(item).state, "cancelled")

    def test_research_queue_does_not_store_query_or_source_text(self):
        item, _ = self.queue.enqueue(1)
        self.queue.local_check(item)
        with self.knowledge._connect() as db:
            columns = [
                row[1] for row in db.execute(
                    "PRAGMA table_info(knowledge_research_jobs)")]
            events = [
                row[1] for row in db.execute(
                    "PRAGMA table_info(knowledge_research_events)")]
        self.assertNotIn("query", columns)
        self.assertNotIn("claim_text", columns)
        self.assertNotIn("url", columns)
        self.assertNotIn("response", events)
        self.assertNotIn("api_key", events)


if __name__ == "__main__":
    unittest.main()
