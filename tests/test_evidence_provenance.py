"""v5.13 phase 1 — synthetic offline, read-only provenance regressions."""
import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from contextlib import redirect_stdout
from unittest.mock import Mock, patch

from test_research_queue import MODEL, QueueFixture
from satou.cli import handle_command
from satou.memory.evidence_review import _evidence_key
from satou.memory.claims import ClaimStore
from satou.memory.knowledge import KnowledgeStore
from satou.research.provenance import (
    _scope_warnings,
    audit_claim_evidence,
    format_claim_evidence_audit,
    MAX_EVIDENCE_AUDIT,
)
from satou.tools.web_search import SearchResult

COMMON = (
    "Hollow Knight is a classically styled 2D action adventure across "
    "a vast interconnected world. Explore twisting caverns, ancient cities "
    "and deadly wastes."
)


class ScopeAnchorTests(unittest.TestCase):
    def test_missing_year_is_warning_not_contradiction(self):
        self.assertEqual(_scope_warnings(
            "Hollow Knight was released in 2017",
            "Hollow Knight is a videogame about an ancient kingdom"
        ), ("year_not_anchored",))

    def test_year_and_platform_anchored(self):
        self.assertEqual(_scope_warnings(
            "Hollow Knight was released on Windows in 2017",
            "The 2017 Windows version of Hollow Knight launched."
        ), ())

    def test_missing_platform_and_year(self):
        self.assertEqual(_scope_warnings(
            "Hollow Knight arrived on Nintendo Switch in 2018",
            "Hollow Knight is an adventure game."
        ), ("year_not_anchored", "platform_not_anchored"))

    def test_different_year_is_not_automatically_called_false(self):
        result = _scope_warnings(
            "The original launch took place in 2017",
            "A later update came in 2018"
        )
        self.assertIn("year_not_anchored", result)


class EvidenceProvenanceTests(QueueFixture):
    def _extra_link(self, *, url="https://other.example.org/item",
                    title="Other Hollow Knight", excerpt=None):
        excerpt = excerpt or COMMON + " Additional details about the game."
        self.knowledge.add_sources([SearchResult(title, url, excerpt)])
        with self.knowledge._connect() as db:
            knowledge_id = db.execute(
                "SELECT id FROM knowledge_items "
                "WHERE title=? ORDER BY id DESC LIMIT 1",
                (title,)
            ).fetchone()[0]
            row = db.execute(
                "INSERT INTO knowledge_claim_evidence "
                "(claim_id,knowledge_id,quote) VALUES(3,?,?)",
                (knowledge_id, "Hollow Knight is a classically styled 2D action "
                 "adventure across a vast interconnected world.")
            )
            return knowledge_id, int(row.lastrowid)

    def _add_review(self, evidence_id, verdict, model="test-reviewer"):
        with self.knowledge._connect() as db:
            row = db.execute(
                "SELECT c.claim_text,k.title,k.excerpt,e.quote "
                "FROM knowledge_claim_evidence e "
                "JOIN knowledge_claims c ON c.id=e.claim_id "
                "JOIN knowledge_items k ON k.id=e.knowledge_id "
                "WHERE e.id=?", (evidence_id,)
            ).fetchone()
            fp = _evidence_key(*row)
            reason = ("direct_negation" if verdict == "contradicts"
                      else "direct_statement")
            db.execute(
                "INSERT INTO knowledge_evidence_reviews "
                "(claim_evidence_id,claim_id,reviewer_model,evidence_fingerprint,"
                "verdict,reason_code,method,reviewed_at) "
                "VALUES(?,3,?,?,?,?, 'model',1)",
                (evidence_id, model, fp, verdict, reason)
            )

    def test_existing_single_link_remains_single_link(self):
        result = audit_claim_evidence(self.knowledge, 3)
        self.assertEqual(result.linked_total, 1)
        self.assertEqual(len(result.inspected), 1)
        self.assertEqual(result.inspected[0].valid_verdicts, ("entails",))
        self.assertFalse(result.potential_label_conflict)
        self.assertFalse(result.reviewer_disagreement)
        self.assertIn("TIDAK DIKETAHUI", "\n".join(
            format_claim_evidence_audit(result)))
        self.assertIn("source_id=", "\n".join(
            format_claim_evidence_audit(result)))

    def test_repeated_text_warning_is_only_for_linked_sources(self):
        self._extra_link()
        result = audit_claim_evidence(self.knowledge, 3)
        self.assertEqual(result.linked_total, 2)
        # Original linked quote is short; common marketing text appears
        # in the NEW source only, so no copied-wording false alert.
        self.assertEqual(result.shared_wording_groups, ())
        self.assertEqual(result.inspected[1].source_links, 1)

    def test_two_linked_items_using_same_long_blurb_flag_overlap(self):
        self._extra_link(title="First promo", excerpt=COMMON + " A first description.")
        self._extra_link(url="https://shop.other.net/p",
                         title="Second promo",
                         excerpt=COMMON + " Another product description.")
        result = audit_claim_evidence(self.knowledge, 3)
        self.assertIn((2, 3), result.shared_wording_groups)
        self.assertFalse(result.potential_label_conflict)

    def test_conflicting_review_labels_are_only_warnings(self):
        _, eid = self._extra_link()
        self._add_review(eid, "contradicts")
        original = self._legacy_snapshot()
        result = audit_claim_evidence(self.knowledge, 3)
        self.assertTrue(result.potential_label_conflict)
        text = "\n".join(format_claim_evidence_audit(result))
        self.assertIn("PERINGATAN", text)
        self.assertIn("bukan kebenaran", text)
        self.assertEqual(self._legacy_snapshot(), original)
        with self.knowledge._connect() as db:
            status = db.execute(
                "SELECT status FROM knowledge_claims WHERE id=3"
            ).fetchone()[0]
        self.assertEqual(status, "candidate")

    def test_reviews_with_old_fingerprint_are_ignored(self):
        _, eid = self._extra_link()
        self._add_review(eid, "contradicts")
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_items SET excerpt=? "
                "WHERE id=(SELECT knowledge_id "
                "FROM knowledge_claim_evidence WHERE id=?)",
                ("The excerpt changed completely after review.", eid)
            )
        result = audit_claim_evidence(self.knowledge, 3)
        self.assertFalse(result.potential_label_conflict)
        self.assertEqual(result.total_stale_reviews, 1)
        self.assertEqual(result.inspected[-1].valid_verdicts, ())

    def test_same_evidence_reviews_disagree(self):
        with self.knowledge._connect() as db:
            eid = db.execute(
                "SELECT id FROM knowledge_claim_evidence "
                "WHERE claim_id=3 LIMIT 1"
            ).fetchone()[0]
        self._add_review(eid, "contradicts", model="another-reviewer")
        result = audit_claim_evidence(self.knowledge, 3)
        self.assertTrue(result.reviewer_disagreement)
        self.assertFalse(result.potential_label_conflict)

    def test_invalid_and_private_claims_rejected(self):
        with self.assertRaises(ValueError):
            audit_claim_evidence(self.knowledge, 0)
        with self.assertRaises(ValueError):
            audit_claim_evidence(self.knowledge, 999)
        private = "My password=SECRET is secret"
        with self.knowledge._connect() as db:
            db.execute(
                "INSERT INTO knowledge_claims "
                "(claim_key,claim_text,status,extractor_model,created_at) "
                "VALUES(?,?,'candidate',?,1)",
                (hashlib.sha256(private.encode()).hexdigest(), private, MODEL)
            )
            cid = db.execute("SELECT MAX(id) FROM knowledge_claims").fetchone()[0]
        with self.assertRaises(ValueError):
            audit_claim_evidence(self.knowledge, cid)

    def test_cli_offline_and_immutable(self):
        original = self._legacy_snapshot()
        baseline = self.knowledge.stats()
        ai = Mock(settings=self.settings)
        with redirect_stdout(io.StringIO()) as output, \
                patch("satou.cli.search_web") as web, \
                patch("builtins.input") as approve:
            handle_command("/research-evidence-audit 3", ai)
        self.assertIn("Audit bukti-tertaut", output.getvalue())
        self.assertIn("Bukti tertaut: 1", output.getvalue())
        self.assertEqual(self._legacy_snapshot(), original)
        self.assertEqual(self.knowledge.stats(), baseline)
        web.assert_not_called()
        approve.assert_not_called()
        ai.local.chat.assert_not_called()
        ai.cloud.chat.assert_not_called()

    def test_multiple_urls_are_still_one_linked_evidence(self):
        self.knowledge.add_sources([
            SearchResult("A second URL", "https://mirror.example.com/game",
                         "Hollow Knight is a 2D action adventure.")
        ])
        result = audit_claim_evidence(self.knowledge, 3)
        self.assertEqual(result.linked_total, 1)
        self.assertEqual(result.inspected[0].source_links, 2)
        self.assertFalse(result.potential_label_conflict)

    def test_no_review_table_is_treated_as_unreviewed(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        knowledge = KnowledgeStore(Path(temporary.name))
        ClaimStore(knowledge)
        text = "Hollow Knight is a classically styled 2D action adventure."
        knowledge.add_sources([
            SearchResult("Game", "https://source.example.org/article", text)
        ])
        with knowledge._connect() as db:
            db.execute(
                "INSERT INTO knowledge_claims "
                "(claim_key,claim_text,status,extractor_model,created_at) "
                "VALUES(?,?,'candidate',?,1)",
                (hashlib.sha256(text.encode()).hexdigest(), text, MODEL)
            )
            db.execute(
                "INSERT INTO knowledge_claim_evidence "
                "(claim_id,knowledge_id,quote) VALUES(1,1,?)", (text,)
            )
        result = audit_claim_evidence(knowledge, 1)
        self.assertEqual(result.inspected[0].valid_verdicts, ())
        self.assertEqual(result.total_stale_reviews, 0)

    def test_capped_at_five_and_does_not_count_urls_as_evidence(self):
        for i in range(6):
            self._extra_link(
                url=f"https://host{i}.example.org/p",
                title=f"Promo #{i}", excerpt=COMMON + f" Detail {i}"
            )
        result = audit_claim_evidence(self.knowledge, 3)
        self.assertEqual(result.linked_total, 7)
        self.assertEqual(len(result.inspected), MAX_EVIDENCE_AUDIT)
        self.assertIn("maks. 5", "\n".join(format_claim_evidence_audit(result)))


if __name__ == "__main__":
    unittest.main()
