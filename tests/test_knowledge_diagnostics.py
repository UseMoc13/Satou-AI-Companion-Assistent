"""Satou v5.9.4 — offline extraction diagnostics and JSON retry tests.

All data are synthetic. No real Ollama, Tavily, SerpApi, cloud, personal
memory, network traffic, API keys, or production SQLite DB.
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
from satou.memory.claims import (
    ClaimStore, _parse, _parse_diagnostic, extract_pending,
)
from satou.memory.knowledge import KnowledgeStore
from satou.tools.knowledge_manager import (
    knowledge_extract, knowledge_extract_diagnostics,
)
from satou.tools.web_search import SearchResult

QUOTE = "Atlas Garden was released in 2021 for Windows."
CLAIM = "Atlas Garden was released for Windows in 2021."
MODEL = "qwen3.5:2b"
SOURCE = SearchResult("Atlas Garden", "https://example.org/atlas", QUOTE)


def valid_reply(claim=CLAIM, quote=QUOTE):
    return json.dumps({"claims": [{"claim": claim, "evidence_quote": quote}]})


class DiagnosticParserTests(unittest.TestCase):
    def test_invalid_json_reason(self):
        self.assertEqual(
            _parse_diagnostic("not json", QUOTE, "Atlas Garden"),
            ([], False, "invalid_json"),
        )

    def test_invalid_schema_reason(self):
        self.assertEqual(
            _parse_diagnostic('{"claims": "oops"}', QUOTE, "Atlas Garden"),
            ([], False, "invalid_schema"),
        )

    def test_quote_mismatch_reason(self):
        self.assertEqual(
            _parse_diagnostic(
                valid_reply(quote="Invented sentence absent from source text."),
                QUOTE, "Atlas Garden",
            )[2], "quote_mismatch",
        )

    def test_unsupported_number_reason(self):
        claim = "Atlas Garden was released for Windows in 2027."
        self.assertEqual(
            _parse_diagnostic(valid_reply(claim), QUOTE, "Atlas Garden")[2],
            "unsupported_number",
        )

    def test_ambiguous_reference_reason(self):
        quote = "dirilis pada 2021 untuk Windows."
        claim = "Permainan ini dirilis pada 2021 untuk Windows."
        self.assertEqual(
            _parse_diagnostic(valid_reply(claim, quote), quote, "Atlas Garden")[2],
            "ambiguous_reference",
        )

    def test_unsupported_entity_reason(self):
        claim = "Atlas Garden was released by Cedar Works in 2021."
        self.assertEqual(
            _parse_diagnostic(valid_reply(claim), QUOTE, "Atlas Garden")[2],
            "unsupported_entity",
        )

    def test_unsupported_qualifier_reason(self):
        claim = "Atlas Garden was the first game released in 2021."
        self.assertEqual(
            _parse_diagnostic(valid_reply(claim), QUOTE, "Atlas Garden")[2],
            "unsupported_qualifier",
        )

    def test_valid_empty_is_not_failure(self):
        self.assertEqual(
            _parse_diagnostic('{"claims":[]}', QUOTE, "Atlas Garden"),
            ([], True, None),
        )

    def test_partial_acceptance_does_not_store_invalid_claim(self):
        raw = json.dumps({"claims": [
            {"claim": CLAIM, "evidence_quote": QUOTE},
            {"claim": "Atlas Garden was released in 2028.",
             "evidence_quote": QUOTE},
        ]})
        accepted, done, reason = _parse_diagnostic(raw, QUOTE, "Atlas Garden")
        self.assertEqual(accepted, [(CLAIM, QUOTE)])
        self.assertTrue(done)
        self.assertIsNone(reason)
        self.assertEqual(_parse(raw, QUOTE, "Atlas Garden"), (accepted, True))


class DiagnosticsStoreTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.knowledge = KnowledgeStore(self.directory)
        self.knowledge.add_sources([SOURCE])
        self.claims = ClaimStore(self.knowledge)
        with self.knowledge._connect() as db:
            self.id = db.execute(
                "SELECT id FROM knowledge_items LIMIT 1"
            ).fetchone()[0]

    def test_aggregate_diagnostics_without_sensitive_payload(self):
        self.claims.note_failure(self.id, MODEL, "quote_mismatch")
        self.claims.note_failure(self.id, MODEL, "invalid_json")
        report = self.claims.diagnostics(MODEL)
        self.assertEqual(report["failed_attempts"], 2)
        self.assertEqual(report["failed_pending_sources"], 1)
        self.assertEqual(report["reasons"], {
            "invalid_json": 1, "quote_mismatch": 1,
        })
        with self.knowledge._connect() as db:
            columns = [row[1] for row in db.execute(
                "PRAGMA table_info(knowledge_claim_failure_reasons)"
            )]
            values = str(db.execute(
                "SELECT reason,failures FROM knowledge_claim_failure_reasons"
            ).fetchall())
        self.assertEqual(columns, [
            "knowledge_id", "model", "reason", "failures",
        ])
        self.assertNotIn("Atlas Garden", values)
        self.assertNotIn("example.org", values)

    def test_legacy_failure_counts_are_not_misattributed(self):
        with self.knowledge._connect() as db:
            db.execute(
                "INSERT INTO knowledge_claim_failures "
                "(knowledge_id,model,attempts,last_attempt) VALUES(?,?,3,1)",
                (self.id, MODEL),
            )
        self.claims.note_failure(self.id, MODEL, "invalid_schema")
        report = self.claims.diagnostics(MODEL)
        self.assertEqual(report["failed_attempts"], 4)
        self.assertEqual(report["reasons"], {
            "invalid_schema": 1, "legacy_unknown": 3,
        })

    def test_reopening_database_retains_classified_counts(self):
        self.claims.note_failure(self.id, MODEL, "invalid_json")
        reopened = ClaimStore(KnowledgeStore(self.directory))
        self.assertEqual(
            reopened.diagnostics(MODEL)["reasons"]["invalid_json"], 1
        )
        self.assertEqual(reopened.stats(MODEL)["pending"], 1)

    def test_unknown_reason_rejected_and_previous_data_intact(self):
        with self.assertRaises(ValueError):
            self.claims.note_failure(self.id, MODEL, "password=secret")
        self.assertEqual(self.claims.diagnostics(MODEL)["failed_attempts"], 0)
        self.assertEqual(self.knowledge.stats()["items"], 1)


class ManualRetryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.knowledge = KnowledgeStore(self.directory)
        self.knowledge.add_sources([SOURCE])
        self.model = Mock()
        self.settings = SimpleNamespace(
            data_dir=self.directory,
            knowledge_enabled=True,
            knowledge_claims_enabled=True,
            knowledge_extract_model=MODEL,
            knowledge_extract_format_retry=True,
            num_ctx=4096,
        )

    def test_one_format_retry_can_recover_invalid_json(self):
        self.model.chat.side_effect = ["malformed json", valid_reply()]
        result = extract_pending(self.knowledge, self.model, MODEL, limit=1)
        self.assertEqual(self.model.chat.call_count, 2)
        self.assertEqual(result["format_retries"], 1)
        self.assertEqual(result["format_recovered"], 1)
        self.assertEqual(result["processed"], 1)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(ClaimStore(self.knowledge).stats(MODEL)["claims"], 1)
        # Repair prompt must not echo the bad model response.
        self.assertNotIn(
            "malformed json", str(self.model.chat.call_args.args[1])
        )

    def test_invalid_schema_gets_one_format_retry(self):
        self.model.chat.side_effect = [
            '{"claims": "not array"}', '{"claims":[]}',
        ]
        result = extract_pending(self.knowledge, self.model, MODEL)
        self.assertEqual(self.model.chat.call_count, 2)
        self.assertEqual(result["format_recovered"], 1)
        self.assertEqual(result["claims"], 0)
        self.assertEqual(ClaimStore(self.knowledge).stats(MODEL)["pending"], 0)

    def test_second_bad_json_stops_without_third_attempt(self):
        self.model.chat.side_effect = ["bad1", "bad2"]
        result = extract_pending(self.knowledge, self.model, MODEL)
        self.assertEqual(self.model.chat.call_count, 2)
        self.assertEqual(result["format_retries"], 1)
        self.assertEqual(result["format_recovered"], 0)
        self.assertEqual(result["reasons"], {"invalid_json": 1})
        self.assertEqual(ClaimStore(self.knowledge).stats(MODEL)["pending"], 1)

    def test_quote_mismatch_does_not_retry_or_force_approval(self):
        self.model.chat.return_value = valid_reply(
            quote="Invented quote not in the actual source snippet."
        )
        result = extract_pending(self.knowledge, self.model, MODEL)
        self.assertEqual(self.model.chat.call_count, 1)
        self.assertEqual(result["format_retries"], 0)
        self.assertEqual(result["reasons"], {"quote_mismatch": 1})
        self.assertEqual(ClaimStore(self.knowledge).stats(MODEL)["claims"], 0)

    def test_local_model_error_never_retries_or_leaks_exception(self):
        self.model.chat.side_effect = RuntimeError(
            "SECRET_TOKEN from failed provider"
        )
        result = extract_pending(self.knowledge, self.model, MODEL)
        self.assertEqual(self.model.chat.call_count, 1)
        self.assertEqual(result["reasons"], {"model_error": 1})
        report = str(ClaimStore(self.knowledge).diagnostics(MODEL))
        self.assertNotIn("SECRET_TOKEN", report)

    def test_sqlite_error_is_not_mislabelled_as_model_error(self):
        self.model.chat.return_value = valid_reply()
        with patch(
            "satou.memory.claims.ClaimStore.commit",
            side_effect=sqlite3.OperationalError("disk busy"),
        ):
            result = extract_pending(self.knowledge, self.model, MODEL)
        self.assertEqual(self.model.chat.call_count, 1)
        self.assertEqual(result["reasons"], {"storage_error": 1})
        self.assertEqual(ClaimStore(self.knowledge).stats(MODEL)["pending"], 1)
        self.assertEqual(ClaimStore(self.knowledge).stats(MODEL)["claims"], 0)

    def test_json_retry_can_be_disabled(self):
        self.model.chat.return_value = "not json"
        result = extract_pending(
            self.knowledge, self.model, MODEL, format_retry=False
        )
        self.assertEqual(self.model.chat.call_count, 1)
        self.assertEqual(result["format_retries"], 0)
        self.assertEqual(result["reasons"], {"invalid_json": 1})

    def test_read_only_cli_diagnostics_never_calls_models_or_network(self):
        self.model.chat.return_value = valid_reply(
            quote="Invented quote absent from this source excerpt."
        )
        knowledge_extract(self.settings, self.model, limit=1)
        ai = Mock()
        ai.settings = self.settings
        ai.local = self.model
        before = self.model.chat.call_count
        with patch("builtins.input") as approval, \
             patch("satou.cli.search_web") as web_api, \
             redirect_stdout(io.StringIO()) as output:
            handle_command("/knowledge-extract-diagnostics", ai)
        self.assertIn("quote_mismatch", output.getvalue())
        self.assertNotIn("Atlas Garden", output.getvalue())
        self.assertNotIn("example.org", output.getvalue())
        self.assertEqual(self.model.chat.call_count, before)
        ai.cloud.chat.assert_not_called()
        approval.assert_not_called()
        web_api.assert_not_called()

    def test_cli_shows_only_reason_counts_not_model_output(self):
        self.model.chat.side_effect = RuntimeError("API_KEY=private")
        lines = "\n".join(knowledge_extract(
            self.settings, self.model, limit=1
        ))
        self.assertIn("model_error=1", lines)
        self.assertNotIn("API_KEY", lines)
        report = "\n".join(knowledge_extract_diagnostics(self.settings))
        self.assertIn("model_error: 1", report)
        self.assertNotIn("API_KEY", report)

    def test_no_pending_source_never_calls_model_again(self):
        self.model.chat.return_value = '{"claims":[]}'
        first = extract_pending(self.knowledge, self.model, MODEL)
        second = extract_pending(self.knowledge, self.model, MODEL)
        self.assertEqual(first["processed"], 1)
        self.assertEqual(second["attempted"], 0)
        self.model.chat.assert_called_once()

    def test_invalid_retry_flag_is_rejected_without_model_use(self):
        with self.assertRaises(ValueError):
            extract_pending(
                self.knowledge, self.model, MODEL, format_retry="yes"
            )
        self.model.chat.assert_not_called()


if __name__ == "__main__":
    unittest.main()
