"""v5.13 phase 2: no-network manual provenance registry tests."""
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
from satou.memory.knowledge import KnowledgeStore
from satou.memory.claims import ClaimStore
from satou.research.provenance_registry import (
    ProvenanceRegistry, parse_patch, _public_url,
)
from satou.tools.web_search import SearchResult


class ParseTests(unittest.TestCase):
    def test_valid_patch(self):
        result = parse_patch(json.dumps({
            "publisher": "Studio Publisher",
            "published_on": "2026-11-07",
            "relationship": "possible_reprint",
            "original_url": "https://example.org/article",
            "note": "Manual public metadata",
        }))
        self.assertEqual(result["publisher"], "Studio Publisher")
        self.assertEqual(result["relationship"], "possible_reprint")
        self.assertEqual(result["published_on"], "2026-11-07")

    def test_partial_patch_and_null_clears(self):
        self.assertEqual(
            parse_patch('{"publisher":null,"relationship":null}'),
            {"publisher": None, "relationship": "unknown"},
        )

    def test_reject_extra_fields_bad_shape_and_type(self):
        for raw in (
            "{}", "[]", "invalid", '{"verified":true}',
            '{"publisher":false}', '{"publisher":4}',
            '{"publisher":[]}', '{"publisher":"x","confidence":0.99}',
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_patch(raw)

    def test_reject_secret_email_windows_path_and_long_number(self):
        for value in (
            "someone@example.com", "password=MySecret",
            r"C:\Users\Person", "1234567890123456",
            "a" * 101, "Valid\nFake",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_patch(json.dumps({"publisher": value}))

    def test_date_validation(self):
        for bad in ("2026-02-29", "2026-2-7", "1888-01-01",
                    "2032-13-01", "2200-01-01", "yesterday"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_patch(json.dumps({"published_on": bad}))
        self.assertEqual(
            parse_patch('{"published_on":"2024-02-29"}')["published_on"],
            "2024-02-29",
        )

    def test_original_url_must_be_public_https_without_query(self):
        for bad in (
            "http://example.org/post", "https://localhost/post",
            "https://10.0.0.1/post", "https://127.0.0.1/a",
            "https://example.org/?token=abc",
            "https://example.org/a#private",
            "https://user:pw@example.org/a",
            "https://example.local/a", "file:///tmp/test",
            "https://example.org:8443/a",
        ):
            with self.subTest(url=bad), self.assertRaises(ValueError):
                _public_url(bad)
        self.assertEqual(
            _public_url("https://Example.org/post"),
            "https://example.org/post",
        )

    def test_invalid_relationship_fails_closed(self):
        for relation in ("original", "verified", "independent", ""):
            with self.subTest(value=relation), self.assertRaises(ValueError):
                parse_patch(json.dumps({"relationship": relation}))

    def test_oversized_json_is_rejected(self):
        with self.assertRaises(ValueError):
            parse_patch('{"note":"' + "x" * 1700 + '"}')


class RegistryFixture:
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data_dir = Path(temp.name)
        self.knowledge = KnowledgeStore(self.data_dir)
        self.knowledge.add_sources([
            SearchResult(
                "Hollow Knight on Steam",
                "https://store.steampowered.com/app/367520/Hollow_Knight",
                "Hollow Knight is a 2D action adventure in an ancient kingdom."
            )
        ])
        self.registry = ProvenanceRegistry(self.knowledge)
        self.settings = SimpleNamespace(
            knowledge_enabled=True, provenance_manual_enabled=True,
            data_dir=self.data_dir,
        )
        self.ai = Mock(settings=self.settings)

    def _legacy_snapshot(self):
        with self.knowledge._connect() as db:
            return (
                db.execute("SELECT * FROM knowledge_items").fetchall(),
                db.execute("SELECT * FROM knowledge_sources").fetchall(),
            )

class RegistryTests(RegistryFixture, unittest.TestCase):
    def test_initial_stats_and_list(self):
        self.assertEqual(self.registry.stats(), {
            "sources": 1, "annotated": 0,
            "unannotated": 1, "revisions": 0,
        })
        items = self.registry.list_sources()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0][0].source_id, 1)
        self.assertIsNone(items[0][1])

    def test_preview_never_writes(self):
        before = self._legacy_snapshot()
        preview = self.registry.preview(1, '{"publisher":"Team Cherry"}')
        self.assertTrue(preview.changed)
        self.assertEqual(preview.expected_version, 0)
        self.assertEqual(self.registry.stats()["revisions"], 0)
        self.assertEqual(self._legacy_snapshot(), before)

    def test_commit_needs_explicit_boolean_approval(self):
        preview = self.registry.preview(1, '{"publisher":"Team Cherry"}')
        for approved in (None, "YA", False, 1):
            with self.subTest(value=approved), self.assertRaises(ValueError):
                self.registry.commit(preview, approved=approved)
        self.assertEqual(self.registry.stats()["revisions"], 0)

    def test_commit_preserves_original_database_and_claims(self):
        claims = ClaimStore(self.knowledge)
        # Existing claims and their statuses are not touched or promoted.
        with self.knowledge._connect() as db:
            db.execute(
                "INSERT INTO knowledge_claims "
                "(claim_key,claim_text,status,extractor_model,created_at) "
                "VALUES('testkey','Hollow Knight is a game','candidate','local',1)"
            )
            prior_claims = db.execute(
                "SELECT * FROM knowledge_claims"
            ).fetchall()
        prior = self._legacy_snapshot()
        preview = self.registry.preview(1, '{"publisher":"Team Cherry"}')
        self.assertTrue(self.registry.commit(preview, approved=True))
        self.assertEqual(self.registry.stats()["annotated"], 1)
        self.assertEqual(self._legacy_snapshot(), prior)
        with self.knowledge._connect() as db:
            self.assertEqual(db.execute(
                "SELECT * FROM knowledge_claims"
            ).fetchall(), prior_claims)

    def test_revisions_merge_partial_json_and_clear_explicit_null(self):
        first = self.registry.preview(1, json.dumps({
            "publisher": "Team Cherry", "author": "Example Editor",
            "relationship": "possible_original",
        }))
        self.assertTrue(self.registry.commit(first, approved=True))
        second = self.registry.preview(
            1, '{"publisher":"Another Publisher","author":null}'
        )
        self.assertTrue(self.registry.commit(second, approved=True))
        history = self.registry.history(1)
        self.assertEqual([x.version for x in history], [2, 1])
        self.assertEqual(history[0].publisher, "Another Publisher")
        self.assertIsNone(history[0].author)
        self.assertEqual(history[0].relationship, "possible_original")
        self.assertEqual(history[1].author, "Example Editor")

    def test_identical_patch_does_not_add_version(self):
        first = self.registry.preview(1, '{"publisher":"Team Cherry"}')
        self.assertTrue(self.registry.commit(first, approved=True))
        repeated = self.registry.preview(1, '{"publisher":"Team Cherry"}')
        self.assertFalse(repeated.changed)
        self.assertFalse(self.registry.commit(repeated, approved=True))
        self.assertEqual(self.registry.stats()["revisions"], 1)

    def test_optimistic_version_prevents_lost_update(self):
        old = self.registry.preview(1, '{"publisher":"Studio A"}')
        other = self.registry.preview(1, '{"publisher":"Studio B"}')
        self.registry.commit(other, approved=True)
        with self.assertRaises(ValueError):
            self.registry.commit(old, approved=True)
        self.assertEqual(self.registry.get(1)[1].publisher, "Studio B")
        self.assertEqual(self.registry.stats()["revisions"], 1)

    def test_changed_source_during_prompt_is_rejected(self):
        preview = self.registry.preview(1, '{"publisher":"Studio A"}')
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_sources SET source_title=? WHERE id=1",
                ("Changed source label",)
            )
        with self.assertRaises(ValueError):
            self.registry.commit(preview, approved=True)
        self.assertEqual(self.registry.stats()["revisions"], 0)

    def test_deleted_source_during_prompt_is_rejected(self):
        preview = self.registry.preview(1, '{"publisher":"Studio A"}')
        with self.knowledge._connect() as db:
            db.execute("DELETE FROM knowledge_sources WHERE id=1")
        with self.assertRaises(ValueError):
            self.registry.commit(preview, approved=True)

    def test_url_rows_are_not_treated_as_separate_evidence(self):
        # The same excerpt creates one knowledge item and two URL records.
        self.knowledge.add_sources([
            SearchResult(
                "Different URL same words", "https://example.org/copy",
                "Hollow Knight is a 2D action adventure in an ancient kingdom."
            )
        ])
        self.assertEqual(self.registry.stats()["sources"], 2)
        self.registry.commit(
            self.registry.preview(1, '{"publisher":"Team Cherry"}'),
            approved=True
        )
        first = self.registry.get(1)[1]
        second = self.registry.get(2)[1]
        self.assertEqual(first.publisher, "Team Cherry")
        self.assertIsNone(second)

    def test_changed_source_requires_complete_manual_reannotation(self):
        self.registry.commit(
            self.registry.preview(1, '{"publisher":"Old Studio"}'),
            approved=True,
        )
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_sources SET source_title='Revised title' WHERE id=1"
            )
        with self.assertRaises(ValueError):
            self.registry.preview(1, '{"publisher":"New Studio"}')
        rebased = self.registry.preview(1, json.dumps({
            "publisher": "New Studio",
            "author": None,
            "published_on": None,
            "original_url": None,
            "relationship": "unknown",
            "note": None,
        }))
        self.assertTrue(rebased.rebased)
        self.assertTrue(self.registry.commit(rebased, approved=True))
        versions = self.registry.history(1)
        self.assertEqual([x.version for x in versions], [2, 1])
        self.assertEqual(versions[0].publisher, "New Studio")
        self.assertEqual(versions[1].publisher, "Old Studio")

    def test_previously_saved_annotation_warns_when_source_changes(self):
        self.registry.commit(
            self.registry.preview(1, '{"publisher":"Old Studio"}'),
            approved=True,
        )
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_sources SET source_title='Different title' "
                "WHERE id=1"
            )
        with redirect_stdout(io.StringIO()) as stream:
            handle_command("/provenance-show 1", self.ai)
        self.assertIn("PERINGATAN", stream.getvalue())
        self.assertIn("tidak berlaku", stream.getvalue())

    def test_show_hides_url_query_and_terminal_escape_in_title(self):
        self.knowledge.add_sources([
            SearchResult(
                "Title\x1b[31m (bad terminal controls)",
                "https://example.org/article?token=PRIVATE",
                "The document describes an imaginary product overview."
            )
        ])
        with redirect_stdout(io.StringIO()) as stream:
            handle_command("/provenance-show 2", self.ai)
        shown = stream.getvalue()
        self.assertNotIn("token=PRIVATE", shown)
        self.assertNotIn("\x1b", shown)
        self.assertIn("query disembunyikan", shown)

    def test_limits_and_missing_sources(self):
        for sid in (0, -1, 999, "1"):
            with self.subTest(source_id=sid), self.assertRaises(ValueError):
                self.registry.get(sid)
        for n in (0, -5, 21):
            with self.subTest(limit=n), self.assertRaises(ValueError):
                self.registry.list_sources(n)
        for n in (0, 21):
            with self.subTest(history_limit=n), self.assertRaises(ValueError):
                self.registry.history(1, n)


class CliProvenanceTests(RegistryFixture, unittest.TestCase):
    def test_read_cli_commands_never_call_network_or_model(self):
        before = self._legacy_snapshot()
        with redirect_stdout(io.StringIO()) as stream, \
                patch("satou.cli.search_web") as web, \
                patch("builtins.input") as approval:
            for command in (
                "/provenance-stats", "/provenance-list 20",
                "/provenance-show 1", "/provenance-history 1 5"
            ):
                handle_command(command, self.ai)
        text = stream.getvalue()
        self.assertIn("Source #1", text)
        self.assertIn("manual_unverified", text)
        self.assertEqual(self._legacy_snapshot(), before)
        approval.assert_not_called()
        web.assert_not_called()
        self.ai.local.chat.assert_not_called()

    def test_uppercase_ya_creates_only_one_revision(self):
        with redirect_stdout(io.StringIO()) as stream, \
                patch("builtins.input", return_value="YA") as approval:
            handle_command('/provenance-annotate 1 {"publisher":"Team Cherry"}', self.ai)
        self.assertIn("versi 1 disimpan", stream.getvalue())
        self.assertEqual(approval.call_count, 1)
        self.assertEqual(self.registry.stats()["revisions"], 1)

    def test_no_lowercase_tidak_or_eof_can_approve(self):
        for answer in ("TIDAK", "ya", "", None):
            with self.subTest(answer=answer):
                with redirect_stdout(io.StringIO()), \
                        patch("builtins.input", return_value=answer):
                    handle_command(
                        '/provenance-annotate 1 {"publisher":"Team Cherry"}',
                        self.ai
                    )
                self.assertEqual(self.registry.stats()["revisions"], 0)

    def test_bad_json_or_rejected_url_never_requests_approval(self):
        with redirect_stdout(io.StringIO()) as stream, \
                patch("builtins.input") as approve:
            handle_command('/provenance-annotate 1 {"publisher":7}', self.ai)
            handle_command(
                '/provenance-annotate 1 {"original_url":"http://localhost/a"}',
                self.ai,
            )
            handle_command('/provenance-annotate 999 {"publisher":"X"}', self.ai)
        self.assertIn("ditolak", stream.getvalue())
        approve.assert_not_called()

    def test_manual_write_default_off_without_prompt(self):
        self.settings.provenance_manual_enabled = False
        with redirect_stdout(io.StringIO()) as stream, \
                patch("builtins.input") as approve:
            handle_command(
                '/provenance-annotate 1 {"publisher":"Team Cherry"}',
                self.ai
            )
        self.assertIn("nonaktif", stream.getvalue())
        self.assertEqual(self.registry.stats()["revisions"], 0)
        approve.assert_not_called()

    def test_repeated_cli_command_skips_duplicate_approval(self):
        with redirect_stdout(io.StringIO()), \
                patch("builtins.input", return_value="YA"):
            handle_command('/provenance-annotate 1 {"publisher":"Team Cherry"}', self.ai)
        with redirect_stdout(io.StringIO()) as stream, \
                patch("builtins.input") as approve:
            handle_command('/provenance-annotate 1 {"publisher":"Team Cherry"}', self.ai)
        self.assertIn("Tidak ada perubahan", stream.getvalue())
        self.assertEqual(self.registry.stats()["revisions"], 1)
        approve.assert_not_called()

    def test_source_changed_during_approval_fails_closed(self):
        def mutate_source(_):
            with self.knowledge._connect() as db:
                db.execute(
                    "UPDATE knowledge_sources SET source_title='Changed' WHERE id=1"
                )
            return "YA"
        with redirect_stdout(io.StringIO()) as stream, \
                patch("builtins.input", side_effect=mutate_source):
            handle_command('/provenance-annotate 1 {"publisher":"Team Cherry"}', self.ai)
        self.assertIn("Gagal menyimpan", stream.getvalue())
        self.assertEqual(self.registry.stats()["revisions"], 0)

    def test_oversized_cli_source_id_never_crashes_or_prompts(self):
        huge = "9" * 5000
        with redirect_stdout(io.StringIO()) as stream, \
                patch("builtins.input") as approve:
            handle_command("/provenance-show " + huge, self.ai)
            handle_command("/provenance-annotate " + huge +
                           ' {"publisher":"Example"}', self.ai)
        self.assertIn("tidak ditemukan", stream.getvalue())
        self.assertIn("ditolak", stream.getvalue())
        approve.assert_not_called()

    def test_eof_during_prompt_does_not_write(self):
        with redirect_stdout(io.StringIO()) as stream, \
                patch("builtins.input", side_effect=EOFError):
            handle_command(
                '/provenance-annotate 1 {"publisher":"Team Cherry"}',
                self.ai
            )
        self.assertIn("dibatalkan", stream.getvalue())
        self.assertEqual(self.registry.stats()["revisions"], 0)

    def test_disabled_knowledge_prevents_all_actions(self):
        self.settings.knowledge_enabled = False
        with redirect_stdout(io.StringIO()) as stream, \
                patch("builtins.input") as approve:
            handle_command("/provenance-stats", self.ai)
            handle_command('/provenance-annotate 1 {"publisher":"Team Cherry"}', self.ai)
        self.assertIn("belum", stream.getvalue())
        approve.assert_not_called()
        self.assertEqual(self.registry.stats()["revisions"], 0)


if __name__ == "__main__":
    unittest.main()
