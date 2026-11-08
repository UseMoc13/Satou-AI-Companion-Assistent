"""E2: completely offline regression for manual, versioned source review.

No live model, web search, cloud, GPU sensor, or personal memory.
Synthetic knowledge is created only in TemporaryDirectory fixtures.
"""
from __future__ import annotations

import io
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.memory.claims import ClaimStore
from satou.memory.knowledge import KnowledgeStore
from satou.research.human_evidence_ledger import (
    HumanEvidenceLedger, DECISIONS, LedgerPreview,
)
from satou.tools.evidence_ledger_manager import (
    _safe_excerpt, evidence_ledger_inspect, evidence_ledger_history,
    evidence_ledger_review, evidence_ledger_status,
)
from satou.tools.web_search import SearchResult


QUOTE = "Hollow Knight was released for Windows in 2017."
SOURCE = (
    "Hollow Knight was released for Windows in 2017. "
    "The Switch port followed in 2018, not at initial launch."
)
CLAIM = "Hollow Knight was released for Windows in 2017."


class LedgerFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.knowledge = KnowledgeStore(self.root)
        self.knowledge.add_sources([
            SearchResult("Team release note",
                         "https://example.org/windows",
                         SOURCE)
        ])
        self.claims = ClaimStore(self.knowledge)
        with self.knowledge._connect() as db:
            kid = db.execute(
                "SELECT id FROM knowledge_items"
            ).fetchone()[0]
            db.execute(
                "INSERT INTO knowledge_claims "
                "(claim_key,claim_text,status,extractor_model,created_at) "
                "VALUES(?,?,'candidate','qwen3.5:2b',1)",
                ("test-key", CLAIM),
            )
            self.cid = db.execute(
                "SELECT id FROM knowledge_claims"
            ).fetchone()[0]
            db.execute(
                "INSERT INTO knowledge_claim_evidence "
                "(claim_id,knowledge_id,quote) VALUES(?,?,?)",
                (self.cid, kid, QUOTE),
            )
            self.eid = db.execute(
                "SELECT id FROM knowledge_claim_evidence"
            ).fetchone()[0]
            self.kid = kid
        self.settings = SimpleNamespace(
            data_dir=self.root, knowledge_enabled=True,
            evidence_ledger_write_enabled=False,
        )
        self.store = HumanEvidenceLedger(self.settings)

    def _ledger_exists(self):
        with self.knowledge._connect() as db:
            return bool(db.execute(
                "SELECT name FROM sqlite_master WHERE name=?",
                ("knowledge_human_evidence_ledger",)
            ).fetchone())

    def _existing_claim(self):
        with self.knowledge._connect() as db:
            return db.execute(
                "SELECT claim_text,status FROM knowledge_claims WHERE id=?",
                (self.cid,)
            ).fetchone()

    def _change_excerpt(self):
        with self.knowledge._connect() as db:
            db.execute("UPDATE knowledge_items SET excerpt=? WHERE id=?",
                       ("Revised source, old quote no longer supported.", self.kid))

    def _allow(self):
        self.settings.evidence_ledger_write_enabled = True


class LedgerReadTests(LedgerFixture):
    def test_no_ledger_table_before_consent(self):
        self.assertEqual(self.store.status(), (0, 0, 0))
        self.assertFalse(self._ledger_exists())

    def test_preview_does_not_create_review_table(self):
        p = self.store.preview(self.cid, self.eid, "supports_quote")
        self.assertTrue(p.changed)
        self.assertEqual(p.expected_version, 0)
        self.assertFalse(self._ledger_exists())

    def test_snapshot_fingerprint_repeatable(self):
        a = self.store.inspect(self.cid, self.eid)
        b = self.store.inspect(self.cid, self.eid)
        self.assertEqual(a.fingerprint, b.fingerprint)
        self.assertEqual(a.source_count, 1)
        self.assertTrue(a.quote_in_excerpt)

    def test_wrong_claim_pair_refused(self):
        with self.assertRaises(ValueError):
            self.store.inspect(self.cid+1, self.eid)
        with self.assertRaises(ValueError):
            self.store.inspect(self.cid, self.eid+1)
        self.assertFalse(self._ledger_exists())

    def test_bad_ids_and_bool_ids_refused(self):
        for cid, eid in ((True, self.eid), (0, self.eid),
                         (self.cid, -1), ("1", self.eid),
                         (self.cid, 2**40)):
            with self.assertRaises(ValueError):
                self.store.inspect(cid, eid)

    def test_invalid_decisions_refused_without_mutation(self):
        for d in ("verified", "supported", "auto_accept", "true", "", None):
            with self.assertRaises(ValueError):
                self.store.preview(self.cid, self.eid, d)
        self.assertFalse(self._ledger_exists())

    def test_ledger_inspect_explicit_local_content_not_saved(self):
        response = []
        evidence_ledger_inspect(self.settings, self.cid, self.eid,
                                emit=response.append)
        output = "\n".join(response)
        self.assertIn("Klaim kandidat:", output)
        self.assertIn("Kutipan terkait:", output)
        self.assertIn("bukan VERIFIKASI FAKTA", output)
        self.assertFalse(self._ledger_exists())

    def test_source_url_full_path_and_query_not_printed(self):
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_sources SET url=? WHERE knowledge_id=?",
                ("https://example.org/windows?secret=1", self.kid),
            )
        report = []
        evidence_ledger_inspect(self.settings, self.cid, self.eid,
                                emit=report.append)
        text = "\n".join(report)
        self.assertIn("example.org", text)
        self.assertNotIn("?secret", text)
        self.assertNotIn("/windows", text)

    def test_sensitive_display_sanitized_and_bounded(self):
        raw = "hello alice@example.com password=MY_SECRET api_key=abc123"
        shown = _safe_excerpt(raw)
        self.assertNotIn("alice@example.com", shown)
        self.assertNotIn("MY_SECRET", shown)
        self.assertNotIn("abc123", shown)
        self.assertLessEqual(len(_safe_excerpt("A"*10000)), 361)

    def test_injected_terminal_escape_scrubbed(self):
        shown = _safe_excerpt("Hi\x1b[31mSECRET\x1b[0m")
        self.assertNotIn("\x1b", shown)

    def test_bad_or_missing_database_never_created(self):
        other = self.root / "missing"
        self.settings.data_dir = other
        with self.assertRaises(ValueError):
            self.store.status()
        self.assertFalse(other.exists())
        self.settings.data_dir = self.root

    def test_flag_knowledge_off_refuses_all_reads(self):
        self.settings.knowledge_enabled = False
        self.assertIn("Knowledge OFF", " ".join(evidence_ledger_status(self.settings)))
        out = []
        evidence_ledger_inspect(self.settings, self.cid, self.eid,
                                emit=out.append)
        self.assertIn("OFF", " ".join(out))
        self.assertFalse(self._ledger_exists())

    def test_history_missing_schema_returns_empty(self):
        self.assertEqual(self.store.history(self.cid, self.eid), [])
        self.assertFalse(self._ledger_exists())

    def test_invalid_history_limits_rejected(self):
        for lim in (False, 0, -1, 21, "20"):
            with self.assertRaises(ValueError):
                self.store.history(self.cid, self.eid, lim)

    def test_wrong_quote_cannot_get_support_label(self):
        with self.knowledge._connect() as db:
            db.execute("UPDATE knowledge_claim_evidence SET quote=? WHERE id=?",
                       ("Never found in original excerpt", self.eid))
        with self.assertRaises(ValueError):
            self.store.preview(self.cid, self.eid, "supports_quote")
        self.assertTrue(
            self.store.preview(self.cid, self.eid, "insufficient_quote").changed
        )


class LedgerWritesTests(LedgerFixture):
    def test_no_write_without_manual_flag_even_when_approved(self):
        p = self.store.preview(self.cid, self.eid, "supports_quote")
        with self.assertRaises(ValueError):
            self.store.commit(p, approved=True)
        self.assertFalse(self._ledger_exists())

    def test_deny_every_non_boolean_true_approval(self):
        self._allow()
        p = self.store.preview(self.cid, self.eid, "supports_quote")
        for bad in ("YA", "ya", 1, False, 0, None):
            with self.assertRaises(ValueError):
                self.store.commit(p, approved=bad)
        self.assertFalse(self._ledger_exists())

    def test_single_explicit_approval_creates_one_append_only_record(self):
        self._allow()
        before = self._existing_claim()
        p = self.store.preview(self.cid, self.eid, "supports_quote")
        self.assertTrue(self.store.commit(p, approved=True))
        self.assertTrue(self._ledger_exists())
        self.assertEqual(self.store.status(), (1, 1, 0))
        self.assertEqual(self._existing_claim(), before)
        with self.knowledge._connect() as db:
            data = db.execute(
                "SELECT method,decision,version FROM "
                "knowledge_human_evidence_ledger"
            ).fetchone()
            self.assertEqual(data, ("human_unverified", "supports_quote", 1))

    def test_review_same_version_idempotent(self):
        self._allow()
        p = self.store.preview(self.cid, self.eid, "supports_quote")
        self.assertTrue(self.store.commit(p, approved=True))
        another = self.store.preview(self.cid, self.eid, "supports_quote")
        self.assertFalse(another.changed)
        self.assertFalse(self.store.commit(another, approved=True))
        self.assertEqual(self.store.status()[0], 1)

    def test_manual_revision_adds_version_preserves_history(self):
        self._allow()
        self.store.commit(self.store.preview(
            self.cid, self.eid, "supports_quote"), approved=True)
        self.store.commit(self.store.preview(
            self.cid, self.eid, "insufficient_quote"), approved=True)
        self.assertEqual(self.store.status(), (2, 1, 0))
        hist = self.store.history(self.cid, self.eid)
        self.assertEqual(
            [(h.version, h.decision) for h in hist],
            [(2, "insufficient_quote"), (1, "supports_quote")]
        )
        self.assertTrue(all(h.current for h in hist))
        self.assertEqual(self._existing_claim()[1], "candidate")

    def test_stale_source_blocks_review_after_preview(self):
        self._allow()
        p = self.store.preview(self.cid, self.eid, "supports_quote")
        self._change_excerpt()
        with self.assertRaises(ValueError):
            self.store.commit(p, approved=True)
        self.assertFalse(self._ledger_exists())

    def test_stale_claim_text_blocks_commit(self):
        self._allow()
        p = self.store.preview(self.cid, self.eid, "supports_quote")
        with self.knowledge._connect() as db:
            db.execute("UPDATE knowledge_claims SET claim_text=? WHERE id=?",
                       ("Changed claim", self.cid))
        with self.assertRaises(ValueError):
            self.store.commit(p, approved=True)
        self.assertFalse(self._ledger_exists())

    def test_source_url_change_during_approval_blocks_commit(self):
        self._allow()
        p = self.store.preview(self.cid, self.eid, "supports_quote")
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_sources SET url=? WHERE knowledge_id=?",
                ("https://another.example.org/new", self.kid),
            )
        with self.assertRaises(ValueError):
            self.store.commit(p, approved=True)

    def test_concurrent_previews_do_not_overwrite_other_decision(self):
        self._allow()
        p1 = self.store.preview(self.cid, self.eid, "supports_quote")
        p2 = self.store.preview(self.cid, self.eid, "contradicts_quote")
        self.assertTrue(self.store.commit(p1, approved=True))
        with self.assertRaises(ValueError):
            self.store.commit(p2, approved=True)
        self.assertEqual(self.store.status()[0], 1)

    def test_changed_evidence_marks_previous_history_stale(self):
        self._allow()
        self.store.commit(self.store.preview(
            self.cid, self.eid, "supports_quote"), approved=True)
        self._change_excerpt()
        self.assertEqual(self.store.status(), (1, 1, 1))
        hist = self.store.history(self.cid, self.eid)
        self.assertFalse(hist[0].current)
        self.store.commit(self.store.preview(
            self.cid, self.eid, "insufficient_quote"), approved=True)
        self.assertEqual(self.store.status(), (2, 1, 0))
        self.assertTrue(self.store.history(self.cid, self.eid)[0].current)
        self.assertFalse(self.store.history(self.cid, self.eid)[1].current)

    def test_review_history_deleted_when_claim_explicitly_deleted(self):
        self._allow()
        self.store.commit(self.store.preview(
            self.cid, self.eid, "supports_quote"), approved=True)
        with self.knowledge._connect() as db:
            db.execute("DELETE FROM knowledge_claims WHERE id=?", (self.cid,))
        self.assertEqual(self.store.status(), (0, 0, 0))

    def test_manual_review_does_not_create_model_legacy_review(self):
        self._allow()
        self.store.commit(self.store.preview(
            self.cid, self.eid, "supports_quote"), approved=True)
        with self.knowledge._connect() as db:
            table = db.execute(
                "SELECT name FROM sqlite_master "
                "WHERE name='knowledge_evidence_reviews'"
            ).fetchone()
        self.assertIsNone(table)

    def test_review_disabled_during_consent_blocks_write(self):
        self._allow()
        output = []
        def revoke(_prompt):
            self.settings.evidence_ledger_write_enabled = False
            return "YA"
        evidence_ledger_review(
            self.settings, self.cid, self.eid, "supports_quote",
            approve=revoke, emit=output.append,
        )
        self.assertFalse(self._ledger_exists())
        self.assertIn("commit ditolak", " ".join(output))

    def test_approval_denial_no_schema_or_data(self):
        self._allow()
        out = []
        evidence_ledger_review(
            self.settings, self.cid, self.eid, "supports_quote",
            approve=lambda _: "tidak", emit=out.append,
        )
        self.assertFalse(self._ledger_exists())
        self.assertIn("dibatalkan", " ".join(out))

    def test_approval_eof_no_schema(self):
        self._allow()
        def cancel(_prompt):
            raise EOFError()
        output = []
        evidence_ledger_review(
            self.settings, self.cid, self.eid, "supports_quote",
            approve=cancel, emit=output.append,
        )
        self.assertFalse(self._ledger_exists())

    def test_manual_cli_exact_YA_only(self):
        self._allow()
        ai = Mock()
        ai.settings = self.settings
        with patch("builtins.input", return_value="YA") as ask, \
                redirect_stdout(io.StringIO()) as report:
            result = handle_command(
                f"/evidence-ledger-review {self.cid} {self.eid} supports_quote", ai
            )
        self.assertTrue(result)
        ask.assert_called_once()
        self.assertIn("disimpan lokal", report.getvalue())
        self.assertEqual(self.store.status()[0], 1)
        ai.local.chat.assert_not_called()
        ai.local.embed.assert_not_called()
        ai.cloud.chat.assert_not_called()

    def test_cli_readonly_commands_without_provider_prompt_or_mutation(self):
        ai = Mock()
        ai.settings = self.settings
        with patch("builtins.input") as ask, \
                redirect_stdout(io.StringIO()) as output:
            for c in [
                "/evidence-ledger-status",
                f"/evidence-ledger-inspect {self.cid} {self.eid}",
                f"/evidence-ledger-history {self.cid} {self.eid}",
            ]:
                self.assertTrue(handle_command(c, ai))
        self.assertIn("E2", output.getvalue())
        self.assertFalse(self._ledger_exists())
        ask.assert_not_called()
        ai.local.chat.assert_not_called()
        ai.local.embed.assert_not_called()
        ai.cloud.chat.assert_not_called()

    def test_cli_disabled_write_no_prompt(self):
        ai = Mock()
        ai.settings = self.settings
        with patch("builtins.input") as ask, \
                redirect_stdout(io.StringIO()) as output:
            self.assertTrue(handle_command(
                f"/evidence-ledger-review {self.cid} {self.eid} supports_quote", ai
            ))
        ask.assert_not_called()
        self.assertIn("OFF", output.getvalue())
        self.assertFalse(self._ledger_exists())

    def test_unsupported_decision_no_prompt_or_schema(self):
        self._allow()
        out=[]
        approve=Mock()
        evidence_ledger_review(self.settings,self.cid,self.eid,"verified",
                               approve=approve,emit=out.append)
        approve.assert_not_called()
        self.assertFalse(self._ledger_exists())

    def test_status_has_no_content_or_truth_promotion(self):
        lines = evidence_ledger_status(self.settings)
        text = "\n".join(lines)
        self.assertIn("baca-saja", text)
        self.assertNotIn(CLAIM, text)
        self.assertNotIn("https://", text)
        self.assertFalse(self._ledger_exists())

    def test_command_extra_arguments_do_not_write(self):
        self._allow()
        ai=Mock(settings=self.settings)
        with patch("builtins.input") as approve, \
                redirect_stdout(io.StringIO()):
            self.assertTrue(handle_command(
                f"/evidence-ledger-review {self.cid} {self.eid} supports_quote force",
                ai,
            ))
        approve.assert_not_called()
        self.assertFalse(self._ledger_exists())


if __name__ == "__main__":
    unittest.main()
