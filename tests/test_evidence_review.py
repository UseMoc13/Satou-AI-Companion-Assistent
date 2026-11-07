"""SATOU v5.10 stage 1: offline review tests, no live model/network."""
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
from satou.memory.evidence_review import EvidenceReviewStore, _parse_decision, assess_pending
from satou.memory.knowledge import KnowledgeStore
from satou.tools.knowledge_manager import knowledge_review, knowledge_review_stats, knowledge_review_list
from satou.tools.web_search import SearchResult

MODEL = "qwen3.5:2b"
Q1 = "Hollow Knight is a classically styled 2D action adventure across a vast interconnected world."
Q2 = "Use Your Skills and Reflexes to Survive Hollow Knight"
Q3 = "the Global server releases events in late October."
Q4 = "Hollow Knight is a masterpiece of video game design."
SOURCES = [
    SearchResult("Hollow Knight on Steam", "https://example.org/steam", Q1),
    SearchResult("Hollow Knight Official", "https://example.org/official", Q2),
    SearchResult("Global Event Wiki", "https://example.org/events", Q3),
    SearchResult("Hollow Knight Review", "https://example.org/opinion", Q4),
]
CLAIMS = [
    (Q1, Q1),
    ("Hollow Knight is a challenging action-adventure game.", Q2),
    ("The first Global event is held in late October.", Q3),
    (Q4, Q4),
]


def answer(verdict="entails", reason="direct_statement"):
    return json.dumps({"verdict": verdict, "reason_code": reason})


class ParserTests(unittest.TestCase):
    def test_valid_entails(self):
        self.assertEqual(_parse_decision(answer()), ("entails", "direct_statement"))

    def test_valid_contradicts(self):
        self.assertEqual(_parse_decision(answer("contradicts", "direct_negation")),
                         ("contradicts", "direct_negation"))

    def test_valid_insufficient(self):
        self.assertEqual(_parse_decision(answer("insufficient", "missing_information")),
                         ("insufficient", "missing_information"))

    def test_reject_non_json(self):
        self.assertIsNone(_parse_decision("not a json response"))

    def test_reject_attempt_to_promote_or_add_confidence(self):
        for raw in (
            '{"verdict":"supported","reason_code":"direct_statement"}',
            '{"verdict":"entails","reason_code":"direct_statement","confidence":100}',
            '{"verdict":"entails","reason_code":"direct_negation"}',
            '{"verdict":"contradicts","reason_code":"missing_information"}',
            '{"verdict":"insufficient","reason_code":"direct_statement"}',
        ):
            self.assertIsNone(_parse_decision(raw))


class Fixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.knowledge = KnowledgeStore(self.directory)
        self.claims = ClaimStore(self.knowledge)
        for source in SOURCES:
            self.knowledge.add_sources([source])
        with self.knowledge._connect() as db:
            self.ids = [r[0] for r in db.execute("SELECT id FROM knowledge_items ORDER BY id")]
        for source_id, (claim, quote) in zip(self.ids, CLAIMS):
            if "first Global" in claim:
                import hashlib
                key = hashlib.sha256(claim.casefold().encode()).hexdigest()
                with self.knowledge._connect() as db:
                    db.execute(
                        "INSERT INTO knowledge_claims "
                        "(claim_key,claim_text,status,extractor_model,created_at) "
                        "VALUES(?,?,'candidate',?,1)", (key, claim, MODEL))
                    cid = db.execute(
                        "SELECT id FROM knowledge_claims WHERE claim_key=?", (key,)
                    ).fetchone()[0]
                    db.execute("INSERT INTO knowledge_claim_evidence "
                               "(claim_id,knowledge_id,quote) VALUES(?,?,?)",
                               (cid,source_id,quote))
            else:
                self.assertEqual(self.claims.commit(source_id, MODEL, json.dumps({
                    "claims":[{"claim":claim,"evidence_quote":quote}]})),
                    (1, 1, True))
        self.reviews = EvidenceReviewStore(self.knowledge)
        self.local = Mock()
        self.local.chat.return_value = answer()
        self.settings = SimpleNamespace(
            data_dir=self.directory, knowledge_enabled=True,
            knowledge_claims_enabled=True,
            knowledge_review_enabled=True, knowledge_review_model=MODEL,
            num_ctx=4096,
        )


class ReviewTests(Fixture):
    def test_legacy_candidates_untouched(self):
        self.assertEqual(self.knowledge.stats()["items"], 4)
        self.assertEqual(self.claims.stats(MODEL)["claims"], 4)
        self.assertEqual(self.reviews.stats(MODEL)["pending"], 4)
        self.assertEqual(self.reviews.stats(MODEL)["reviewed"], 0)

    def test_model_entails_is_not_promotion(self):
        r = assess_pending(self.knowledge, self.local, MODEL, limit=1)
        self.assertEqual((r["reviewed"], r["model_calls"]), (1, 1))
        item = self.reviews.list_reviews()[0]
        self.assertEqual((item.verdict, item.claim_status), ("entails", "candidate"))

    def test_missing_information(self):
        self.local.chat.side_effect = [
            answer(), answer("insufficient", "missing_information")]
        r = assess_pending(self.knowledge, self.local, MODEL, limit=2)
        self.assertEqual(r["reviewed"], 2)
        self.assertEqual(self.reviews.list_reviews()[0].verdict, "insufficient")

    def test_legacy_unsupported_anchor_flagged_without_model(self):
        r = assess_pending(self.knowledge, self.local, MODEL, limit=3)
        self.assertEqual(r["rule_reviews"], 1)
        self.assertEqual(r["model_calls"], 2)
        self.assertEqual(self.reviews.list_reviews()[0].reason_code, "unsupported_anchor")

    def test_opinion_flagged_without_model(self):
        r = assess_pending(self.knowledge, self.local, MODEL, limit=4)
        self.assertEqual(r["rule_reviews"], 2)
        self.assertEqual(self.reviews.list_reviews()[0].reason_code, "subjective_opinion")

    def test_missing_verbatim_quote_flagged(self):
        with self.knowledge._connect() as db:
            eid = db.execute("SELECT id FROM knowledge_claim_evidence ORDER BY id LIMIT 1").fetchone()[0]
            db.execute("UPDATE knowledge_claim_evidence SET quote=? WHERE id=?",
                       ("This nonexistent source quote has been substituted.",eid))
        assess_pending(self.knowledge, self.local, MODEL, limit=1)
        self.assertEqual(self.reviews.list_reviews()[0].reason_code, "quote_not_in_source")
        self.local.chat.assert_not_called()

    def test_idempotent_review_and_model_calls(self):
        assess_pending(self.knowledge, self.local, MODEL, limit=4)
        calls = self.local.chat.call_count
        r = assess_pending(self.knowledge, self.local, MODEL, limit=4)
        self.assertEqual(r["attempted"], 0)
        self.assertEqual(self.local.chat.call_count, calls)
        self.assertEqual(self.reviews.stats(MODEL)["reviewed"], 4)

    def test_new_evidence_version_preserves_history(self):
        assess_pending(self.knowledge, self.local, MODEL, limit=1)
        with self.knowledge._connect() as db:
            db.execute("UPDATE knowledge_items SET excerpt=excerpt || ? WHERE id=?",
                       (" Updated evidence version.", self.ids[0]))
        r = assess_pending(self.knowledge, self.local, MODEL, limit=1)
        self.assertEqual(r["reviewed"], 1)
        self.assertEqual(self.reviews.stats(MODEL)["reviewed"], 2)
        self.assertEqual(self.claims.stats(MODEL)["claims"], 4)

    def test_model_isolation(self):
        assess_pending(self.knowledge, self.local, MODEL, limit=2)
        self.assertEqual(self.reviews.stats("qwen3:4b")["reviewed"], 0)
        self.assertEqual(self.reviews.stats("qwen3:4b")["pending"], 4)

    def test_invalid_response_stays_pending(self):
        self.local.chat.return_value = "raw invalid result with personal data"
        r = assess_pending(self.knowledge, self.local, MODEL, limit=1)
        self.assertEqual(r["failed"], 1)
        self.assertEqual(self.reviews.stats(MODEL)["pending"], 4)
        self.assertEqual(self.local.chat.call_count, 2)
        self.assertEqual(r["format_retries"], 1)
        self.assertEqual(r["reasons"], {"invalid_json": 1})

    def test_failed_pair_deferred_for_untried_sources(self):
        first = self.reviews.pending(MODEL, limit=1)[0]
        self.local.chat.return_value = "not valid JSON"
        result = assess_pending(self.knowledge, self.local, MODEL, limit=1)
        self.assertEqual(result["failed"], 1)
        next_pair = self.reviews.pending(MODEL, limit=1)[0]
        self.assertNotEqual(first.evidence_id, next_pair.evidence_id)
        self.assertEqual(self.reviews.stats(MODEL)["pending"], 4)

    def test_failure_counters_survive_restart_and_are_model_specific(self):
        first = self.reviews.pending(MODEL, limit=1)[0]
        self.reviews.note_failure(first, MODEL)
        reopened = EvidenceReviewStore(KnowledgeStore(self.directory))
        self.assertNotEqual(reopened.pending(MODEL, limit=1)[0].evidence_id,
                            first.evidence_id)
        self.assertEqual(reopened.pending("qwen3:4b", limit=1)[0].evidence_id,
                         first.evidence_id)
        self.assertEqual(self.claims.stats(MODEL)["claims"], 4)

    def test_local_model_unavailable_stays_pending(self):
        self.local.chat.side_effect = RuntimeError("ollama not active")
        self.assertEqual(
            assess_pending(self.knowledge, self.local, MODEL, limit=1)["failed"], 1)
        self.assertEqual(self.reviews.stats(MODEL)["reviewed"], 0)

    def test_stale_pair_rejected_on_commit(self):
        pair = self.reviews.pending(MODEL, limit=1)[0]
        with self.knowledge._connect() as db:
            db.execute("UPDATE knowledge_items SET excerpt=excerpt || ' changed' WHERE id=?",
                       (self.ids[0],))
        with self.assertRaises(ValueError):
            self.reviews.save(pair, MODEL, "entails", "direct_statement", method="model")

    def test_legacy_database_reopens_cleanly(self):
        assess_pending(self.knowledge, self.local, MODEL, limit=2)
        reopened = EvidenceReviewStore(KnowledgeStore(self.directory))
        self.assertEqual(reopened.stats(MODEL)["reviewed"], 2)
        self.assertEqual(self.knowledge.stats()["sources"], 4)

    def test_no_auto_accept_supported_status(self):
        assess_pending(self.knowledge, self.local, MODEL, limit=4)
        with self.knowledge._connect() as db:
            statuses = {x[0] for x in db.execute("SELECT status FROM knowledge_claims")}
        self.assertEqual(statuses, {"candidate"})

    def test_invalid_limits_and_rule_promotions(self):
        with self.assertRaises(ValueError):
            self.reviews.pending(MODEL, limit=6)
        with self.assertRaises(ValueError):
            self.reviews.list_reviews(limit=50)
        pair = self.reviews.pending(MODEL, limit=1)[0]
        with self.assertRaises(ValueError):
            self.reviews.save(pair, MODEL, "entails", "unsupported_anchor", method="rule")


class ReviewCliTests(Fixture):
    def test_opt_out_never_invokes_model(self):
        self.settings.knowledge_review_enabled = False
        ai = Mock(settings=self.settings, local=self.local)
        with redirect_stdout(io.StringIO()) as output:
            handle_command("/knowledge-review", ai)
        self.assertIn("nonaktif", output.getvalue())
        self.local.chat.assert_not_called()

    def test_manual_command_not_cloud_or_web(self):
        ai = Mock(settings=self.settings, local=self.local)
        with patch("satou.cli.search_web") as web, patch("builtins.input") as approve, \
             redirect_stdout(io.StringIO()) as output:
            handle_command("/knowledge-review 2", ai)
        self.assertIn("Pasangan dicoba: 2", output.getvalue())
        ai.cloud.chat.assert_not_called()
        web.assert_not_called()
        approve.assert_not_called()

    def test_stats_and_list_read_only(self):
        knowledge_review(self.settings, self.local, limit=1)
        calls = self.local.chat.call_count
        summary = "\n".join(knowledge_review_stats(self.settings))
        details = "\n".join(knowledge_review_list(self.settings))
        self.assertIn("entails: 1", summary)
        self.assertIn("candidate", details)
        self.assertEqual(self.local.chat.call_count, calls)

    def test_invalid_cli_count_no_model_call(self):
        ai = Mock(settings=self.settings, local=self.local)
        with redirect_stdout(io.StringIO()) as output:
            handle_command("/knowledge-review 100", ai)
        self.assertIn("gagal", output.getvalue().lower())
        self.local.chat.assert_not_called()


if __name__ == "__main__":
    unittest.main()
