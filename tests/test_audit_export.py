"""v5.14 phase 3 — synthetic, isolated consent-gated research exports."""
from __future__ import annotations

import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from test_research_queue import QueueFixture, MODEL
from satou.cli import handle_command
from satou.research.audit_export import (
    MAX_EXPORT_BYTES, SCHEMA, prepare_export, save_export,
)
from satou.research.provenance_registry import ProvenanceRegistry
from satou.tools.web_search import SearchResult

STAMP = datetime(2026, 11, 8, 12, 31, 15, tzinfo=timezone.utc)
WORDS = (
    "amber cobalt dahlia ember forest glacier harbor island "
    "juniper kettle lantern meadow"
)


class ResearchExportTests(QueueFixture):
    def setUp(self):
        super().setUp()
        self.settings.research_export_enabled = True
        self.ai = Mock(settings=self.settings)
        self.folder = self.directory / "research_reports"

    def _preview(self, file_format="json", limit=15, stamp=STAMP):
        return prepare_export(
            self.knowledge, 3, file_format,
            limit=limit, captured_at=stamp,
        )

    def _cli(self, command, answer="YA"):
        with redirect_stdout(io.StringIO()) as output, \
                patch("builtins.input", return_value=answer) as ask:
            handle_command(command, self.ai)
        return output.getvalue(), ask

    def _db_snapshot(self):
        with self.knowledge._connect() as db:
            return [
                (
                    table,
                    db.execute("SELECT * FROM " + table).fetchall()
                )
                for table in (
                    "knowledge_items", "knowledge_sources",
                    "knowledge_claims", "knowledge_claim_evidence",
                    "knowledge_evidence_reviews"
                )
            ]

    def test_json_schema_and_status_unverified(self):
        result = json.loads(self._preview().document)
        self.assertEqual(result["schema"], SCHEMA)
        self.assertEqual(result["claim_id"], 3)
        self.assertEqual(result["verification_status"], "unverified")
        self.assertEqual(result["captured_at_utc"], "2026-11-08T12:31:15Z")
        self.assertEqual(result["assessment"]["linked_evidence_total"], 1)
        self.assertEqual(result["assessment"]["source_urls_inspected"], 1)
        self.assertEqual(result["timeline"]["total_known_events"], 3)
        self.assertEqual(len(result["timeline"]["events"]), 3)

    def test_content_hash_matches_canonical_safe_payload(self):
        result = json.loads(self._preview().document)
        digest = result.pop("content_sha256")
        result.pop("captured_at_utc")
        canonical = json.dumps(
            result, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
        self.assertEqual(hashlib.sha256(canonical).hexdigest(), digest)

    def test_markdown_contains_no_raw_claim_or_source(self):
        result = self._preview("md")
        self.assertIn("# Satou — Research Audit Snapshot", result.document)
        self.assertIn("unverified", result.document)
        self.assertIn("## Local audit timeline", result.document)
        self.assertIn("## Recommended manual checks", result.document)
        for leak in ("Hollow Knight", "https://", MODEL):
            self.assertNotIn(leak, result.document)

    def test_markdown_uses_literal_backticks_without_escape_warnings(self):
        rendered = self._preview("md").document
        self.assertIn("`", rendered)
        self.assertIn("- Content SHA-256: `", rendered)
        self.assertNotIn(chr(92) + "`", rendered)

    def test_json_has_only_allowlisted_metadata_not_excerpt(self):
        doc = self._preview().document
        for secret in (
            "Hollow Knight", "https://", MODEL,
            "Hollow Knight Source", "query=", "password="
        ):
            self.assertNotIn(secret, doc)
        self.assertIn("needs_more_evidence", doc)
        self.assertIn("source_first_seen", doc)

    def test_digest_stable_across_formats_and_capture_times(self):
        json_one = self._preview("json", stamp=STAMP)
        md_other = self._preview(
            "md", stamp=STAMP + timedelta(days=1)
        )
        self.assertEqual(json_one.payload_sha256,
                         md_other.payload_sha256)
        self.assertNotEqual(json_one.document, md_other.document)

    def test_preview_does_not_create_export_directory(self):
        before = self._db_snapshot()
        self._preview()
        self.assertFalse(self.folder.exists())
        self.assertEqual(before, self._db_snapshot())

    def test_no_raw_manual_publisher_note_or_original_url(self):
        registry = ProvenanceRegistry(self.knowledge)
        registry.commit(registry.preview(
            3,
            '{"publisher":"SECRET_PUBLISHER",'
            '"note":"SECRET_PRIVATE_NOTE",'
            '"original_url":"https://unlisted.example.org/source"}'
        ), approved=True)
        for fmt in ("json", "md"):
            output = self._preview(fmt).document
            for secret in ("SECRET_PUBLISHER", "SECRET_PRIVATE_NOTE",
                           "unlisted.example.org"):
                self.assertNotIn(secret, output)
            self.assertIn("manual_provenance_not_verified", output)

    def test_changed_source_fingerprint_changes_digest(self):
        earlier = self._preview()
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_items SET excerpt=excerpt || ' altered' "
                "WHERE id=3"
            )
        updated = self._preview()
        self.assertNotEqual(earlier.payload_sha256,
                            updated.payload_sha256)

    def test_invalid_private_claim_not_exported(self):
        raw = "My private password=SECRET must never be written"
        with self.knowledge._connect() as db:
            db.execute(
                "INSERT INTO knowledge_claims "
                "(claim_key,claim_text,status,extractor_model,created_at) "
                "VALUES(?,?,'candidate',?,1)",
                (hashlib.sha256(raw.encode()).hexdigest(), raw, MODEL)
            )
            cid = int(db.execute("SELECT MAX(id) FROM knowledge_claims")
                      .fetchone()[0])
        with self.assertRaises(ValueError):
            prepare_export(self.knowledge, cid, "json")
        self.assertFalse(self.folder.exists())

    def test_non_candidate_claim_not_exported(self):
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_claims SET status='supported' WHERE id=3"
            )
        with self.assertRaises(ValueError):
            self._preview()
        self.assertFalse(self.folder.exists())

    def test_nonexistent_claim_not_exported(self):
        with self.assertRaises(ValueError):
            prepare_export(self.knowledge, 987654, "json")
        self.assertFalse(self.folder.exists())

    def test_invalid_format_and_limits_rejected(self):
        for fmt in ("pdf", "txt", "JSON", "", "both"):
            with self.subTest(fmt=fmt), self.assertRaises(ValueError):
                self._preview(fmt)
        for limit in (0, -1, True, 31, "10"):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                prepare_export(self.knowledge, 3, "json", limit=limit)

    def test_oversized_claim_ids_rejected_early(self):
        for value in (0, -1, 1000000000, True, "3"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                prepare_export(self.knowledge, value, "json")

    def test_save_requires_explicit_true_not_text(self):
        p = self._preview()
        for answer in (False, None, "YA", "ya", 1):
            with self.subTest(answer=answer), self.assertRaises(ValueError):
                save_export(self.knowledge, self.directory, p,
                            approved=answer)
        self.assertFalse(self.folder.exists())

    def test_save_json_under_data_dir_with_safe_name(self):
        p = self._preview()
        before = self._db_snapshot()
        path = save_export(
            self.knowledge, self.directory, p, approved=True
        )
        self.assertEqual(path.parent, self.folder)
        self.assertTrue(path.name.startswith(
            "claim-000003-20261108T123115Z-"
        ))
        self.assertEqual(path.suffix, ".json")
        self.assertEqual(json.loads(path.read_text("utf-8"))["claim_id"], 3)
        self.assertEqual(before, self._db_snapshot())

    def test_save_markdown_format(self):
        preview = self._preview("md")
        path = save_export(
            self.knowledge, self.directory, preview, approved=True
        )
        self.assertTrue(path.is_file())
        self.assertEqual(path.suffix, ".md")
        self.assertEqual(preview.document, path.read_text("utf-8"))

    def test_repeat_never_overwrites_old_file(self):
        preview = self._preview()
        first = save_export(
            self.knowledge, self.directory, preview, approved=True
        )
        first_bytes = first.read_bytes()
        second = save_export(
            self.knowledge, self.directory, preview, approved=True
        )
        self.assertNotEqual(first, second)
        self.assertEqual(first.read_bytes(), first_bytes)
        self.assertTrue(second.name.endswith("-01.json"))
        self.assertEqual(len(list(self.folder.iterdir())), 2)

    def test_cli_denial_and_lowercase_never_write(self):
        for answer in ("tidak", "TIDAK", "ya", "YA ", "", None):
            with self.subTest(answer=answer):
                out, ask = self._cli(
                    "/research-export 3 json 15", answer
                )
                self.assertIn("Ekspor dibatalkan", out)
                self.assertEqual(ask.call_count, 1)
                self.assertFalse(self.folder.exists())

    def test_cli_eof_keyboard_interrupt_denied(self):
        for raised in (EOFError, KeyboardInterrupt):
            with self.subTest(raised=raised):
                with redirect_stdout(io.StringIO()) as output, \
                        patch("builtins.input", side_effect=raised):
                    handle_command("/research-export 3 md", self.ai)
                self.assertIn("Ekspor dibatalkan", output.getvalue())
                self.assertFalse(self.folder.exists())

    def test_cli_uppercase_ya_creates_one_file_only(self):
        out, ask = self._cli("/research-export 3 json", "YA")
        self.assertIn("Snapshot JSON disimpan", out)
        self.assertEqual(ask.call_count, 1)
        self.assertEqual(len(list(self.folder.iterdir())), 1)

    def test_cli_md_with_explicit_limit(self):
        out, _ = self._cli("/research-export 3 md 2", "YA")
        self.assertIn("Snapshot MD disimpan", out)
        exported = list(self.folder.iterdir())
        self.assertEqual(len(exported), 1)
        content = exported[0].read_text("utf-8")
        self.assertIn("displayed: 2", content)
        self.assertIn("omitted: 1", content)

    def test_disabled_flag_rejects_before_prompt(self):
        self.settings.research_export_enabled = False
        before = self._db_snapshot()
        with redirect_stdout(io.StringIO()) as output, \
                patch("builtins.input") as ask:
            handle_command("/research-export 3 json", self.ai)
        self.assertIn("nonaktif", output.getvalue())
        ask.assert_not_called()
        self.assertFalse(self.folder.exists())
        self.assertEqual(before, self._db_snapshot())

    def test_no_database_does_not_create_db_or_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            self.settings.data_dir = Path(folder)
            with redirect_stdout(io.StringIO()) as output, \
                    patch("builtins.input") as ask:
                handle_command("/research-export 3 json", self.ai)
            self.assertIn("belum tersedia", output.getvalue())
            self.assertFalse(
                (Path(folder) / "satou_knowledge.db").exists()
            )
            self.assertFalse((Path(folder) / "research_reports").exists())
            ask.assert_not_called()

    def test_bad_cli_arguments_no_prompt(self):
        commands = (
            "/research-export",
            "/research-export 3",
            "/research-export 3 pdf",
            "/research-export 3 json 31",
            "/research-export 3 json ../private",
            "/research-export " + "9" * 5000 + " json",
        )
        with redirect_stdout(io.StringIO()) as output, \
                patch("builtins.input") as ask:
            for command in commands:
                handle_command(command, self.ai)
        self.assertGreaterEqual(
            output.getvalue().count("Ekspor ditolak"), 6
        )
        ask.assert_not_called()
        self.assertFalse(self.folder.exists())

    def test_changed_audit_during_prompt_does_not_save(self):
        def mutate(_):
            with self.knowledge._connect() as db:
                db.execute(
                    "UPDATE knowledge_items SET excerpt=excerpt || ' changed' "
                    "WHERE id=3"
                )
            return "YA"
        with redirect_stdout(io.StringIO()) as output, \
                patch("builtins.input", side_effect=mutate):
            handle_command("/research-export 3 json", self.ai)
        self.assertIn("Ekspor GAGAL", output.getvalue())
        self.assertFalse(self.folder.exists())

    def test_tampered_document_rejected_even_with_matching_digest(self):
        preview = self._preview()
        forged = replace(
            preview, document="PRIVATE-MANUAL-NOTE\n",
            byte_count=len("PRIVATE-MANUAL-NOTE\n".encode("utf-8"))
        )
        with self.assertRaises(ValueError):
            save_export(self.knowledge, self.directory,
                        forged, approved=True)
        self.assertFalse(self.folder.exists())

    def test_tampered_timestamp_rejected(self):
        forged = replace(self._preview(), captured_at="../evil")
        with self.assertRaises(ValueError):
            save_export(self.knowledge, self.directory,
                        forged, approved=True)
        self.assertFalse(self.folder.exists())

    def test_symlinked_report_folder_rejected_when_supported(self):
        with tempfile.TemporaryDirectory() as outside:
            try:
                self.folder.symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable on this Windows setup")
            try:
                with self.assertRaises(ValueError):
                    save_export(
                        self.knowledge, self.directory,
                        self._preview(), approved=True
                    )
                self.assertEqual(list(Path(outside).iterdir()), [])
            finally:
                self.folder.unlink(missing_ok=True)

    def test_file_system_error_not_reported_as_success(self):
        with redirect_stdout(io.StringIO()) as output, \
                patch("builtins.input", return_value="YA"), \
                patch("satou.research.audit_export.os.open",
                      side_effect=OSError("Synthetic write failure")):
            handle_command("/research-export 3 json", self.ai)
        self.assertIn("Ekspor GAGAL", output.getvalue())
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_no_provider_search_consent_without_request(self):
        before = self._db_snapshot()
        with redirect_stdout(io.StringIO()) as output, \
                patch("builtins.input", return_value="YA") as ask, \
                patch("satou.cli.search_web") as search:
            handle_command("/research-export 3 json", self.ai)
        self.assertIn("Snapshot JSON disimpan", output.getvalue())
        self.assertEqual(ask.call_count, 1)
        search.assert_not_called()
        self.ai.local.chat.assert_not_called()
        self.ai.cloud.chat.assert_not_called()
        self.assertEqual(before, self._db_snapshot())

    def test_canonical_filename_contains_no_user_supplied_path(self):
        saved = save_export(
            self.knowledge, self.directory, self._preview(),
            approved=True
        )
        self.assertNotIn("..", saved.name)
        self.assertNotIn("/", saved.name)
        self.assertNotIn("\\", saved.name)
        self.assertTrue(saved.resolve().is_relative_to(
            self.directory.resolve()
        ))


if __name__ == "__main__":
    unittest.main()
