"""v5.12.1: deterministic text reuse signals, not source verification."""
import hashlib
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch

from test_research_queue import QueueFixture
from satou.cli import handle_command
from satou.research.source_quality import audit_source_texts, format_source_audit
from satou.tools.research_manager import research_status, research_local
from satou.tools.web_search import SearchResult

COMMON = (
    "Hollow Knight is a classically styled 2D action adventure across "
    "a vast interconnected world. Explore twisting caverns, ancient cities "
    "and deadly wastes, battle tainted creatures."
)


class SnippetOverlapTests(unittest.TestCase):
    def test_different_sites_copying_one_blurb_are_not_independent_proof(self):
        rows = [
            SearchResult("Game store", "https://store.example.com/game",
                         COMMON + " Features: gamepad."),
            SearchResult("Blog", "https://review.example.net/post",
                         "Summary: " + COMMON + " User comments."),
            SearchResult("Retail", "https://shop.example.org/p",
                         "Buy now! " + COMMON),
        ]
        data = audit_source_texts(rows)
        self.assertEqual(data.total, 3)
        self.assertEqual(data.hostname_count, 3)
        self.assertEqual(data.shared_wording_groups, ((1, 2, 3),))
        lines = "\n".join(format_source_audit(rows))
        self.assertIn("Kemungkinan redaksi disalin", lines)
        self.assertIn("bukan verifikasi independensi", lines.lower())
        self.assertIn("BUKAN bukti independen", lines)

    def test_same_hostname_is_separate_signal(self):
        rows = [
            SearchResult("A", "https://www.example.org/a",
                         "Completely different text about gardening."),
            SearchResult("B", "https://www.example.org/b",
                         "A documentary about the ancient world."),
        ]
        audit = audit_source_texts(rows)
        self.assertEqual(audit.shared_wording_groups, ())
        self.assertEqual(audit.shared_host_groups, ((1, 2),))
        self.assertEqual(audit.hostname_count, 1)

    def test_topic_overlap_alone_is_not_duplicate(self):
        rows = [
            SearchResult("A", "https://one.example.org/p",
                         "Hollow Knight is a 2D platformer on a vast map."),
            SearchResult("B", "https://two.example.net/p",
                         "Hollow Knight features challenging bosses and upgrades."),
        ]
        self.assertEqual(audit_source_texts(rows).shared_wording_groups, ())

    def test_empty_and_bad_batch_safe(self):
        self.assertEqual(audit_source_texts([]).total, 0)
        with self.assertRaises(ValueError):
            audit_source_texts([SearchResult("x", "https://e.org", "x")] * 6)
        with self.assertRaises(ValueError):
            audit_source_texts([object()])

    def test_long_strings_bounded(self):
        rows = [
            SearchResult("A", "https://a.example", "unique " * 250 + "shared " * 20),
            SearchResult("B", "https://b.example", "other " * 250 + "shared " * 20),
        ]
        # Only the first 180 tokens are inspected; long shared suffixes
        # outside that bound do not become false positive evidence.
        self.assertFalse(audit_source_texts(rows).shared_wording_groups)


class StoredSourceAuditTests(QueueFixture):
    def test_cli_is_offline_and_preserves_historical_claims(self):
        job_id, _ = self.queue.enqueue(3)
        self.queue.local_check(job_id)
        before = self._legacy_snapshot()
        self.knowledge.add_sources([
            SearchResult("Moby blurb", "https://mobygames.example.org/a",
                         COMMON + " Moby snippet."),
            SearchResult("Steam blurb", "https://steam.example.org/a",
                         COMMON + " Steam snippet."),
        ])
        previous = self.knowledge.stats()
        ai = Mock(settings=self.settings)
        with redirect_stdout(io.StringIO()) as output, \
             patch("satou.cli.search_web") as search, \
             patch("builtins.input") as approval:
            handle_command(f"/research-source-audit {job_id}", ai)
        lines = output.getvalue()
        self.assertIn("Audit redaksi sumber LOKAL", lines)
        self.assertIn("Kandidat FTS", lines)
        self.assertEqual(self._legacy_snapshot(), before)
        self.assertEqual(self.knowledge.stats(), previous)
        self.assertEqual(self.queue.get(job_id).state, "needs_web_permission")
        search.assert_not_called()
        approval.assert_not_called()
        ai.local.chat.assert_not_called()

    def test_stale_job_version_refused(self):
        job_id, _ = self.queue.enqueue(3)
        self.queue.local_check(job_id)
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_claims SET claim_text=? WHERE id=3",
                ("Hollow Knight changed subject description.",),
            )
        ai = Mock(settings=self.settings)
        with redirect_stdout(io.StringIO()) as output:
            handle_command(f"/research-source-audit {job_id}", ai)
        self.assertIn("ditolak", output.getvalue())

    def test_fixed_cli_status_no_longer_claims_unimplemented(self):
        self.settings.research_web_mode = "manual"
        self.settings.web_search_mode = "manual"
        self.assertIn("/research-run JOB_ID", "\n".join(research_status(self.settings)))
        job_id, _ = self.queue.enqueue(3)
        output = "\n".join(research_local(self.settings, job_id))
        self.assertIn("/research-run JOB_ID", output)
        self.assertNotIn("belum tersedia", output)


if __name__ == "__main__":
    unittest.main()
