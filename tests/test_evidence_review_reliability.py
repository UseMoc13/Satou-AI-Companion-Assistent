"""SATOU v5.10.1 reliability: offline Ollama structured output and review diagnostics.

Tests use synthetic source snippets, temporary SQLite and mocked localhost
Ollama. No network calls, cloud, production database or API keys.
"""
import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.memory.claims import ClaimStore
from satou.memory.evidence_review import (
    EvidenceReviewStore, REVIEW_JSON_SCHEMA, _parse_decision_diagnostic,
    assess_pending,
)
from satou.memory.knowledge import KnowledgeStore
from satou.providers.ollama import Ollama
from satou.tools.knowledge_manager import (
    knowledge_review, knowledge_review_diagnostics, knowledge_review_stats,
)
from satou.tools.web_search import SearchResult

MODEL = "qwen3.5:2b"
QUOTE = ("Hollow Knight is a classically styled 2D action adventure "
         "across a vast interconnected world.")
SECOND = "Beneath the fading town of Dirtmouth sleeps an ancient, ruined kingdom."
OPINION = "Hollow Knight is a masterpiece of video game design."


def response(verdict="entails", reason="direct_statement"):
    return json.dumps({"verdict": verdict, "reason_code": reason})


class ProviderFormatTests(unittest.TestCase):
    def setUp(self):
        self.local = Ollama("http://127.0.0.1:11434")
        self.local._post = Mock(return_value={
            "message": {"content": response()}, "total_duration": 0,
        })

    def test_ordinary_local_chat_payload_unchanged(self):
        self.local.chat(MODEL, [{"role": "user", "content": "hi"}])
        endpoint, payload = self.local._post.call_args.args
        self.assertEqual(endpoint, "/api/chat")
        self.assertNotIn("format", payload)
        self.assertFalse(payload["think"])

    def test_schema_forwarded_via_ollama_format_not_prompt(self):
        self.local.chat(MODEL, [{"role": "user", "content": "check"}],
                        format_schema=REVIEW_JSON_SCHEMA)
        payload = self.local._post.call_args.args[1]
        self.assertEqual(payload["format"], REVIEW_JSON_SCHEMA)
        self.assertFalse(payload["stream"])
        self.assertFalse(payload["think"])
        self.assertEqual(payload["options"]["num_predict"], 128)

    def test_schema_invalid_type_fails_before_http(self):
        with self.assertRaises(ValueError):
            self.local.chat(MODEL, [], format_schema={"type": "array"})
        self.local._post.assert_not_called()

    def test_schema_oversized_fails_before_http(self):
        with self.assertRaises(ValueError):
            self.local.chat(MODEL, [], format_schema={
                "type": "object", "note": "x" * 4100})
        self.local._post.assert_not_called()


class ReviewParserDiagnosticsTests(unittest.TestCase):
    def test_valid_entails(self):
        self.assertEqual(
            _parse_decision_diagnostic(response()),
            (("entails", "direct_statement"), None),
        )

    def test_valid_insufficient(self):
        self.assertEqual(
            _parse_decision_diagnostic(
                response("insufficient", "missing_information")),
            (("insufficient", "missing_information"), None),
        )

    def test_non_json_reported_without_raw_payload(self):
        self.assertEqual(
            _parse_decision_diagnostic("SECRET malformed response"),
            (None, "invalid_json"),
        )

    def test_empty_or_oversized_reported_invalid_json(self):
        self.assertEqual(_parse_decision_diagnostic(""), (None, "invalid_json"))
        self.assertEqual(
            _parse_decision_diagnostic("x" * 801), (None, "invalid_json"))

    def test_extra_field_is_invalid_schema(self):
        self.assertEqual(
            _parse_decision_diagnostic(
                '{"verdict":"entails","reason_code":"direct_statement",'
                '"verified":true}'),
            (None, "invalid_schema"),
        )

    def test_bad_verdict_reason_pair_is_invalid_schema(self):
        self.assertEqual(
            _parse_decision_diagnostic(
                response("entails", "direct_negation")),
            (None, "invalid_schema"),
        )


class ReviewFixture(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.knowledge = KnowledgeStore(self.directory)
        self.claims = ClaimStore(self.knowledge)
        for label, text in [
            ("Hollow Knight Steam", QUOTE),
            ("Hollow Knight Steam 2", SECOND),
            ("Review article", OPINION),
        ]:
            self.knowledge.add_sources([
                SearchResult(label, "https://example.org/" + str(len(text)), text)
            ])
        with self.knowledge._connect() as db:
            self.ids = [row[0] for row in db.execute(
                "SELECT id FROM knowledge_items ORDER BY id")]
        for source_id, claim in zip(self.ids, (QUOTE, SECOND, OPINION)):
            result = self.claims.commit(source_id, MODEL, json.dumps({
                "claims": [{"claim": claim, "evidence_quote": claim}]}))
            self.assertEqual(result, (1, 1, True))
        self.reviews = EvidenceReviewStore(self.knowledge)
        self.local = Mock()
        self.local.chat.return_value = response()
        self.settings = SimpleNamespace(
            data_dir=self.directory, knowledge_enabled=True,
            knowledge_claims_enabled=True,
            knowledge_review_enabled=True,
            knowledge_review_model=MODEL,
            knowledge_review_format_retry=True, num_ctx=4096,
        )

    def _state(self):
        with self.knowledge._connect() as db:
            return {
                "claims": db.execute(
                    "SELECT id,claim_text,status FROM knowledge_claims ORDER BY id"
                ).fetchall(),
                "evidence": db.execute(
                    "SELECT claim_id,knowledge_id,quote "
                    "FROM knowledge_claim_evidence ORDER BY id"
                ).fetchall(),
            }


class ReviewRuntimeTests(ReviewFixture):
    def test_single_success_uses_structured_schema(self):
        previous = self._state()
        out = assess_pending(self.knowledge, self.local, MODEL, limit=1)
        self.assertEqual(out["reviewed"], 1)
        self.assertEqual(out["model_calls"], 1)
        self.assertEqual(out["format_retries"], 0)
        kwargs = self.local.chat.call_args.kwargs
        self.assertEqual(kwargs["format_schema"], REVIEW_JSON_SCHEMA)
        self.assertEqual(kwargs["max_tokens"], 192)
        self.assertEqual(previous, self._state())
        self.assertEqual(self.reviews.list_reviews()[0].claim_status, "candidate")

    def test_invalid_json_gets_one_format_retry_then_recovers(self):
        self.local.chat.side_effect = ["malformed", response()]
        out = assess_pending(self.knowledge, self.local, MODEL, limit=1)
        self.assertEqual(out["reviewed"], 1)
        self.assertEqual(out["model_calls"], 2)
        self.assertEqual(out["format_retries"], 1)
        self.assertEqual(out["format_recovered"], 1)
        self.assertEqual(self.local.chat.call_count, 2)
        self.assertNotIn("malformed", str(self.local.chat.call_args.args[1]))

    def test_invalid_schema_gets_one_format_retry_then_recovers(self):
        self.local.chat.side_effect = [
            '{"verdict":"entails"}', response("insufficient", "missing_information")]
        out = assess_pending(self.knowledge, self.local, MODEL, limit=1)
        self.assertEqual(out["format_retries"], 1)
        self.assertEqual(out["format_recovered"], 1)
        self.assertEqual(self.reviews.list_reviews()[0].verdict, "insufficient")

    def test_two_invalid_json_responses_do_not_trigger_third_request(self):
        self.local.chat.side_effect = ["bad one", "bad two"]
        out = assess_pending(self.knowledge, self.local, MODEL, limit=1)
        self.assertEqual(out["failed"], 1)
        self.assertEqual(out["format_retries"], 1)
        self.assertEqual(out["format_recovered"], 0)
        self.assertEqual(self.local.chat.call_count, 2)
        self.assertEqual(out["reasons"], {"invalid_json": 1})
        self.assertEqual(self.reviews.stats(MODEL)["pending"], 3)

    def test_terminal_invalid_schema_is_classified(self):
        self.local.chat.side_effect = [
            '{"verdict":"entails","reason_code":"direct_negation"}',
            '{"verdict":"entails","reason_code":"invalid"}']
        out = assess_pending(self.knowledge, self.local, MODEL, limit=1)
        self.assertEqual(out["reasons"], {"invalid_schema": 1})
        self.assertEqual(self.reviews.diagnostics(MODEL)["reasons"],
                         {"invalid_schema": 1})

    def test_retry_opt_out_uses_one_model_request(self):
        self.local.chat.return_value = "not json"
        out = assess_pending(
            self.knowledge, self.local, MODEL, limit=1,
            format_retry=False)
        self.assertEqual(out["format_retries"], 0)
        self.local.chat.assert_called_once()

    def test_invalid_retry_configuration_no_model_request(self):
        with self.assertRaises(ValueError):
            assess_pending(
                self.knowledge, self.local, MODEL, limit=1,
                format_retry="true")
        self.local.chat.assert_not_called()

    def test_model_error_never_retries_or_leaks_private_details(self):
        self.local.chat.side_effect = RuntimeError("SECRET_API_KEY in error")
        out = assess_pending(self.knowledge, self.local, MODEL, limit=1)
        self.assertEqual(out["reasons"], {"model_error": 1})
        self.local.chat.assert_called_once()
        self.assertNotIn("SECRET_API_KEY",
                         str(self.reviews.diagnostics(MODEL)))

    def test_sqlite_error_separate_from_model_error(self):
        with patch.object(EvidenceReviewStore, "save",
                          side_effect=sqlite3.OperationalError("disk busy")):
            out = assess_pending(self.knowledge, self.local, MODEL, limit=1)
        self.assertEqual(out["reasons"], {"storage_error": 1})
        self.assertEqual(self.reviews.diagnostics(MODEL)["reasons"],
                         {"storage_error": 1})

    def test_stale_pair_separate_from_model_error(self):
        with patch.object(EvidenceReviewStore, "save",
                          side_effect=ValueError("changed evidence")):
            out = assess_pending(self.knowledge, self.local, MODEL, limit=1)
        self.assertEqual(out["reasons"], {"stale_evidence": 1})
        self.assertEqual(self.reviews.stats(MODEL)["reviewed"], 0)

    def test_subjective_opinion_rule_has_no_retry_or_model_call(self):
        # Explicitly mark the first two pairs reviewed to reach
        # the opinion source in the third pair.
        assess_pending(self.knowledge, self.local, MODEL, limit=2)
        self.local.reset_mock()
        out = assess_pending(self.knowledge, self.local, MODEL, limit=1)
        self.assertEqual(out["rule_reviews"], 1)
        self.assertEqual(out["format_retries"], 0)
        self.local.chat.assert_not_called()
        self.assertEqual(self.reviews.list_reviews()[0].reason_code,
                         "subjective_opinion")

    def test_existing_review_is_not_replaced_on_repeat(self):
        assess_pending(self.knowledge, self.local, MODEL, limit=3)
        self.local.reset_mock()
        out = assess_pending(self.knowledge, self.local, MODEL, limit=3)
        self.assertEqual(out["attempted"], 0)
        self.local.chat.assert_not_called()
        self.assertEqual(self.reviews.stats(MODEL)["reviewed"], 3)

    def test_changing_model_does_not_modify_existing_review(self):
        assess_pending(self.knowledge, self.local, MODEL, limit=1)
        out = assess_pending(self.knowledge, self.local, "qwen3:4b", limit=1)
        self.assertEqual(out["reviewed"], 1)
        self.assertEqual(self.reviews.stats(MODEL)["reviewed"], 1)
        self.assertEqual(self.reviews.stats("qwen3:4b")["reviewed"], 1)


class PersistentDiagnosticsTests(ReviewFixture):
    def test_reason_counts_and_no_raw_payload_stored(self):
        pair = self.reviews.pending(MODEL, limit=1)[0]
        self.reviews.note_failure(pair, MODEL, "invalid_json")
        self.reviews.note_failure(pair, MODEL, "model_error")
        info = self.reviews.diagnostics(MODEL)
        self.assertEqual(info["failed_attempts"], 2)
        self.assertEqual(info["failed_pending_pairs"], 1)
        self.assertEqual(info["reasons"],
                         {"invalid_json": 1, "model_error": 1})
        with self.knowledge._connect() as db:
            schema = [row[1] for row in db.execute(
                "PRAGMA table_info(knowledge_evidence_review_failure_reasons)")]
        self.assertEqual(schema, [
            "claim_evidence_id", "reviewer_model",
            "evidence_fingerprint", "reason", "failures"])

    def test_old_failures_are_reported_as_legacy_unknown(self):
        pair = self.reviews.pending(MODEL, limit=1)[0]
        with self.knowledge._connect() as db:
            db.execute(
                "INSERT INTO knowledge_evidence_review_failures "
                "(claim_evidence_id,reviewer_model,"
                "evidence_fingerprint,attempts) VALUES(?,?,?,3)",
                (pair.evidence_id, MODEL, pair.fingerprint))
        self.reviews.note_failure(pair, MODEL, "invalid_schema")
        out = self.reviews.diagnostics(MODEL)
        self.assertEqual(out["failed_attempts"], 4)
        self.assertEqual(out["reasons"],
                         {"invalid_schema": 1, "legacy_unknown": 3})

    def test_invalid_reason_never_enters_database(self):
        pair = self.reviews.pending(MODEL, limit=1)[0]
        with self.assertRaises(ValueError):
            self.reviews.note_failure(pair, MODEL, "SECRET_RAW_REPLY")
        self.assertEqual(self.reviews.diagnostics(MODEL)["failed_attempts"], 0)

    def test_diagnostics_survive_reopening_knowledge_store(self):
        pair = self.reviews.pending(MODEL, limit=1)[0]
        self.reviews.note_failure(pair, MODEL, "invalid_schema")
        other = EvidenceReviewStore(KnowledgeStore(self.directory))
        self.assertEqual(other.diagnostics(MODEL)["reasons"],
                         {"invalid_schema": 1})
        self.assertEqual(other.stats(MODEL)["pending"], 3)

    def test_failure_queue_works_with_new_diagnostics(self):
        pair = self.reviews.pending(MODEL, limit=1)[0]
        self.reviews.note_failure(pair, MODEL, "invalid_json")
        next_pair = self.reviews.pending(MODEL, limit=1)[0]
        self.assertNotEqual(pair.evidence_id, next_pair.evidence_id)
        self.assertEqual(self.reviews.diagnostics(MODEL)["failed_pending_pairs"], 1)

    def test_diagnostics_cli_is_read_only_and_never_calls_cloud(self):
        pair = self.reviews.pending(MODEL, limit=1)[0]
        self.reviews.note_failure(pair, MODEL, "invalid_json")
        ai = Mock(settings=self.settings, local=self.local)
        old = self.reviews.diagnostics(MODEL)
        with patch("satou.cli.search_web") as web, \
             patch("builtins.input") as permission, \
             redirect_stdout(io.StringIO()) as output:
            handle_command("/knowledge-review-diagnostics", ai)
        self.assertIn("invalid_json", output.getvalue())
        self.assertNotIn(QUOTE, output.getvalue())
        self.local.chat.assert_not_called()
        ai.cloud.chat.assert_not_called()
        web.assert_not_called()
        permission.assert_not_called()
        self.assertEqual(self.reviews.diagnostics(MODEL), old)

    def test_manual_review_cli_reports_fixed_batch_failure_code(self):
        self.local.chat.side_effect = RuntimeError("API_SECRET")
        result = "\n".join(knowledge_review(
            self.settings, self.local, limit=1))
        self.assertIn("model_error=1", result)
        self.assertNotIn("API_SECRET", result)
        diagnostics = "\n".join(knowledge_review_diagnostics(self.settings))
        self.assertIn("model_error: 1", diagnostics)
        self.assertNotIn("API_SECRET", diagnostics)

    def test_existing_candidate_data_unchanged_by_failure(self):
        before = self._state()
        self.local.chat.side_effect = RuntimeError("fail")
        assess_pending(self.knowledge, self.local, MODEL, limit=1)
        self.assertEqual(before, self._state())
        self.assertEqual(self.reviews.stats(MODEL)["reviewed"], 0)

    def test_original_four_rule_reviews_can_remain_stored(self):
        # This test demonstrates that a stored review and diagnostic can
        # coexist; it never promotes the candidate.
        assess_pending(self.knowledge, self.local, MODEL, limit=1)
        pair = self.reviews.pending(MODEL, limit=1)[0]
        self.reviews.note_failure(pair, MODEL, "invalid_json")
        self.assertEqual(self.reviews.stats(MODEL)["reviewed"], 1)
        self.assertEqual({row.status for row in self.claims.list_claims()},
                         {"candidate"})


if __name__ == "__main__":
    unittest.main()
