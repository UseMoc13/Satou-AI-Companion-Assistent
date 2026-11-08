"""v5.14 phase 4 — synthetic offline JSON snapshot comparison regressions."""
from __future__ import annotations

import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from test_research_queue import QueueFixture
from satou.cli import handle_command
from satou.research.audit_export import prepare_export, save_export
from satou.research.dependency_review import DependencyReviewStore
from satou.research.snapshot_compare import (
    MAX_LIST, MAX_SCAN, _read_snapshot, compare_snapshots, format_comparison,
    format_listing, list_snapshots,
)
from satou.tools.web_search import SearchResult

STAMP = datetime(2026, 11, 7, 18, 57, 59, tzinfo=timezone.utc)


class SnapshotComparisonTests(QueueFixture):
    def setUp(self):
        super().setUp()
        self.folder = self.directory / "research_reports"
        self.ai = Mock(settings=self.settings)
        self.settings.research_export_enabled = False

    def _export(self, *, cid=3, minutes=0, limit=15):
        preview = prepare_export(
            self.knowledge, cid, "json", limit=limit,
            captured_at=STAMP + timedelta(minutes=minutes)
        )
        return save_export(
            self.knowledge, self.directory, preview, approved=True
        )

    def _snapshot_db(self):
        with self.knowledge._connect() as db:
            return {
                name: db.execute("SELECT * FROM " + name).fetchall()
                for name in ("knowledge_items", "knowledge_sources",
                             "knowledge_claims", "knowledge_claim_evidence",
                             "knowledge_evidence_reviews")
            }

    def _change_excerpt(self):
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_items "
                "SET excerpt=excerpt || ' new edited text' WHERE id=3"
            )

    def _replace_json(self, path, change):
        data = json.loads(path.read_text("utf-8"))
        change(data)
        path.write_text(json.dumps(data, indent=2) + "\n", "utf-8")

    def test_empty_list_does_not_create_folder_or_db(self):
        old = self._snapshot_db()
        listed = list_snapshots(self.directory)
        self.assertEqual(listed.entries, ())
        self.assertFalse(self.folder.exists())
        self.assertEqual(old, self._snapshot_db())

    def test_list_only_generated_json_ignores_markdown(self):
        good = self._export()
        preview = prepare_export(
            self.knowledge, 3, "md", captured_at=STAMP
        )
        save_export(self.knowledge, self.directory, preview, approved=True)
        (self.folder / "notes.json").write_text("ignore", encoding="utf-8")
        listing = list_snapshots(self.directory, 10)
        self.assertEqual([x.filename for x in listing.entries], [good.name])
        self.assertTrue(listing.entries[0].valid)
        self.assertGreaterEqual(listing.skipped_nonmatching, 2)

    def test_listing_shows_validity_and_rejects_corrupt_digest(self):
        good = self._export()
        self._replace_json(good, lambda d: d["assessment"].update(
            {"linked_evidence_total": 33}
        ))
        listing = list_snapshots(self.directory)
        self.assertEqual(len(listing.entries), 1)
        self.assertFalse(listing.entries[0].valid)
        self.assertIn("INVALID_or_changed", "\n".join(format_listing(listing)))

    def test_listing_most_recent_first(self):
        old = self._export(minutes=0)
        newest = self._export(minutes=20)
        listing = list_snapshots(self.directory)
        self.assertEqual(
            [x.filename for x in listing.entries],
            [newest.name, old.name]
        )

    def test_max_list_limit_rejects_invalid(self):
        for n in (0, -1, 21, True, "10"):
            with self.subTest(n=n), self.assertRaises(ValueError):
                list_snapshots(self.directory, n)
        self.assertEqual(MAX_LIST, 20)

    def test_same_content_two_different_capture_times(self):
        old = self._export(minutes=0)
        new = self._export(minutes=1)
        result = compare_snapshots(self.directory, old.name, new.name)
        self.assertTrue(result.same_content)
        self.assertEqual(result.changes, ())
        self.assertEqual(result.omitted_changes, 0)
        self.assertFalse(result.coverage_warning)
        self.assertIn(
            "Tidak ada perubahan pada konten audit tersaring",
            "\n".join(format_comparison(result))
        )

    def test_reexport_same_timestamp_does_not_overwrite(self):
        old = self._export(minutes=0)
        new = self._export(minutes=0)
        self.assertNotEqual(old.name, new.name)
        self.assertTrue(new.name.endswith("-01.json"))
        self.assertTrue(compare_snapshots(
            self.directory, old.name, new.name
        ).same_content)

    def test_changed_evidence_review_is_diagnostic_only(self):
        old = self._export(minutes=0)
        self._change_excerpt()
        new = self._export(minutes=1)
        compared = compare_snapshots(
            self.directory, old.name, new.name
        )
        self.assertFalse(compared.same_content)
        text = "\n".join(compared.changes)
        self.assertIn("Flag added: human_review_required", text)
        self.assertIn("Evidence #3 local_review_labels: entails -> none", text)
        self.assertIn("Evidence #3 stale_review_count: 0 -> 1", text)
        self.assertNotIn("fact verified", text)

    def test_added_evidence_is_reported_not_automatically_verified(self):
        old = self._export(minutes=0)
        excerpt = (
            "Another synthetic public source explains Hollow Knight as "
            "a 2D action adventure with additional independent-looking words."
        )
        self.knowledge.add_sources([
            SearchResult("Another Synthetic Page",
                         "https://new.example.org/entry", excerpt)
        ])
        with self.knowledge._connect() as db:
            kid = db.execute(
                "SELECT knowledge_id FROM knowledge_sources "
                "WHERE url='https://new.example.org/entry'"
            ).fetchone()[0]
            db.execute(
                "INSERT INTO knowledge_claim_evidence "
                "(claim_id,knowledge_id,quote) VALUES(3,?,?)",
                (kid, excerpt)
            )
        new = self._export(minutes=1)
        compared = compare_snapshots(self.directory, old.name, new.name)
        changed = "\n".join(compared.changes)
        self.assertIn("Assessment linked_evidence_total: 1 -> 2", changed)
        self.assertIn("Evidence #4 appears in later snapshot", changed)
        self.assertFalse(compared.same_content)

    def test_manual_pair_review_transition_is_detected(self):
        sources = []
        shared = (
            "amber cobalt dahlia ember forest glacier harbor island "
            "juniper kettle lantern meadow "
        )
        for n in (1, 2):
            url = f"https://research{n}.example.org/entry"
            excerpt = shared + f"Unique trailing paragraph for source {n}."
            self.knowledge.add_sources([
                SearchResult(f"Research source {n}", url, excerpt)
            ])
            with self.knowledge._connect() as db:
                sid, kid = db.execute(
                    "SELECT id,knowledge_id FROM knowledge_sources "
                    "WHERE url=?", (url,)
                ).fetchone()
                db.execute(
                    "INSERT INTO knowledge_claim_evidence "
                    "(claim_id,knowledge_id,quote) VALUES(3,?,?)",
                    (kid, excerpt)
                )
            sources.append(sid)
        a, b = sources
        earlier = self._export(minutes=0)
        reviews = DependencyReviewStore(self.knowledge)
        reviews.commit(
            reviews.preview(a, b, "possible_dependency"), approved=True
        )
        later = self._export(minutes=1)
        comparison = compare_snapshots(
            self.directory, earlier.name, later.name
        )
        changes = "\n".join(comparison.changes)
        self.assertIn(
            f"Pair #{a}/#{b} manual_decision: belum_direview "
            "-> possible_dependency", changes
        )
        self.assertIn("Timeline observed: dependency_review", changes)
        self.assertNotIn("verified", changes)

    def test_timeline_limit_difference_warns_incomplete_history(self):
        earlier = self._export(minutes=0, limit=1)
        later = self._export(minutes=1, limit=15)
        comparison = compare_snapshots(
            self.directory, earlier.name, later.name
        )
        self.assertFalse(comparison.same_content)
        self.assertTrue(comparison.coverage_warning)
        changes = "\n".join(comparison.changes)
        self.assertIn("Timeline displayed_events: 1 -> 3", changes)
        self.assertIn("Timeline omitted_events: 2 -> 0", changes)

    def test_different_claim_rejected(self):
        old = self._export(cid=3, minutes=0)
        new = self._export(cid=1, minutes=1)
        with self.assertRaises(ValueError):
            compare_snapshots(self.directory, old.name, new.name)

    def test_order_newer_then_older_rejected(self):
        first = self._export(minutes=0)
        second = self._export(minutes=1)
        with self.assertRaises(ValueError):
            compare_snapshots(self.directory, second.name, first.name)

    def test_same_filename_rejected(self):
        first = self._export()
        with self.assertRaises(ValueError):
            compare_snapshots(self.directory, first.name, first.name)

    def test_path_traversal_and_arbitrary_extension_rejected(self):
        first = self._export()
        for name in ("../" + first.name, "..\\" + first.name,
                     "C:\\secrets.json", "https://example.org/a.json",
                     first.name + ".txt", "", "notes.json",
                     first.name.replace(".json", ".md")):
            with self.subTest(name=name), self.assertRaises(ValueError):
                compare_snapshots(self.directory, first.name, name)

    def test_edited_hash_or_payload_rejected(self):
        old = self._export()
        new = self._export(minutes=1)
        self._replace_json(new, lambda d: d["assessment"].update(
            {"linked_evidence_total": 777}
        ))
        with self.assertRaises(ValueError):
            compare_snapshots(self.directory, old.name, new.name)

    def test_extra_source_or_secret_field_rejected_even_when_checksum_changed(self):
        old = self._export()
        new = self._export(minutes=1)
        self._replace_json(new, lambda d: d.update({
            "raw_claim": "password=TOP_SECRET"
        }))
        result = format_listing(list_snapshots(self.directory))
        self.assertNotIn("TOP_SECRET", "\n".join(result))
        with self.assertRaises(ValueError):
            compare_snapshots(self.directory, old.name, new.name)

    def test_unknown_diagnostic_code_rejected(self):
        old = self._export()
        new = self._export(minutes=1)
        self._replace_json(new, lambda d: d["assessment"].update(
            {"flags": ["system_verified", "independence_unconfirmed"]}
        ))
        with self.assertRaises(ValueError):
            compare_snapshots(self.directory, old.name, new.name)

    def test_fake_verified_status_rejected(self):
        old = self._export()
        new = self._export(minutes=1)
        self._replace_json(new, lambda d: d.update(
            {"verification_status": "verified"}
        ))
        with self.assertRaises(ValueError):
            compare_snapshots(self.directory, old.name, new.name)

    def test_wrong_file_name_claim_id_rejected(self):
        old = self._export()
        forged = self.folder / old.name.replace("000003", "000099")
        forged.write_bytes(old.read_bytes())
        with self.assertRaises(ValueError):
            _read_snapshot(self.folder, forged.name)

    def test_wrong_file_name_timestamp_rejected(self):
        old = self._export()
        forged = self.folder / old.name.replace("20261107", "20261108")
        forged.write_bytes(old.read_bytes())
        with self.assertRaises(ValueError):
            _read_snapshot(self.folder, forged.name)

    def test_duplicate_json_keys_rejected(self):
        good = self._export()
        contents = good.read_text("utf-8")
        contents = contents.replace('"claim_id": 3,',
                                    '"claim_id": 3, "claim_id": 3,', 1)
        good.write_text(contents, "utf-8")
        with self.assertRaises(ValueError):
            _read_snapshot(self.folder, good.name)

    def test_invalid_utf8_rejected_without_raw_output(self):
        good = self._export()
        good.write_bytes(b"\xff\xfe")
        with self.assertRaises(ValueError):
            _read_snapshot(self.folder, good.name)

    def test_oversized_snapshot_rejected_without_unbounded_read(self):
        good = self._export()
        with good.open("ab") as fh:
            fh.write(b" " * (65537 - good.stat().st_size))
        with self.assertRaises(ValueError):
            _read_snapshot(self.folder, good.name)

    def test_symlinked_snapshot_directory_rejected_if_supported(self):
        with tempfile.TemporaryDirectory() as outside:
            try:
                self.folder.symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Symlink permissions unavailable on Windows")
            try:
                with self.assertRaises(ValueError):
                    list_snapshots(self.directory)
            finally:
                self.folder.unlink(missing_ok=True)

    def test_symlinked_snapshot_file_rejected_if_supported(self):
        original = self._export()
        forged = self.folder / original.name.replace(
            "20261107T185759Z", "20261107T185800Z"
        )
        try:
            forged.symlink_to(original)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink permissions unavailable on Windows")
        try:
            with self.assertRaises(ValueError):
                _read_snapshot(self.folder, forged.name)
        finally:
            forged.unlink(missing_ok=True)

    def test_readonly_cli_no_provider_or_consent_or_database_write(self):
        old = self._export(minutes=0)
        new = self._export(minutes=1)
        before = self._snapshot_db()
        file_bytes = {p: p.read_bytes() for p in (old, new)}
        with redirect_stdout(io.StringIO()) as output, \
                patch("builtins.input") as approve, \
                patch("satou.cli.search_web") as search:
            handle_command("/research-snapshot-list 20", self.ai)
            handle_command(
                f"/research-snapshot-compare {old.name} {new.name}", self.ai
            )
        text = output.getvalue()
        self.assertIn("hash_dan_skema_cocok", text)
        self.assertIn("Research Snapshot Comparison claim #3", text)
        self.assertIn("Konten audit tersaring: identik", text)
        self.assertEqual(file_bytes,
                         {p: p.read_bytes() for p in (old, new)})
        self.assertEqual(before, self._snapshot_db())
        approve.assert_not_called()
        search.assert_not_called()
        self.ai.local.chat.assert_not_called()
        self.ai.cloud.chat.assert_not_called()

    def test_comparison_works_even_export_permission_disabled(self):
        old = self._export(minutes=0)
        new = self._export(minutes=1)
        self.assertFalse(self.settings.research_export_enabled)
        with redirect_stdout(io.StringIO()) as output:
            handle_command(
                f"/research-snapshot-compare {old.name} {new.name}", self.ai
            )
        self.assertIn("Research Snapshot Comparison", output.getvalue())

    def test_invalid_cli_args_fail_closed(self):
        with redirect_stdout(io.StringIO()) as output, \
                patch("builtins.input") as approve:
            for cmd in (
                "/research-snapshot-list 0",
                "/research-snapshot-list 21",
                "/research-snapshot-list 3 garbage",
                "/research-snapshot-compare",
                "/research-snapshot-compare one.json",
                "/research-snapshot-compare ../../secret.json other.json",
                "/research-snapshot-compare " + "9" * 5000,
            ):
                handle_command(cmd, self.ai)
        self.assertIn("ditolak", output.getvalue())
        self.assertFalse(self.folder.exists())
        approve.assert_not_called()

    def test_list_truncates_huge_directory(self):
        self.folder.mkdir()
        for i in range(MAX_SCAN + 1):
            (self.folder / f"ignored-{i}.txt").touch()
        listing = list_snapshots(self.directory)
        self.assertTrue(listing.scan_truncated)
        self.assertEqual(listing.entries, ())

    def test_missing_directory_no_write_no_sqlite(self):
        with tempfile.TemporaryDirectory() as folder:
            self.settings.data_dir = Path(folder)
            with redirect_stdout(io.StringIO()) as output, \
                    patch("builtins.input") as approve:
                handle_command("/research-snapshot-list", self.ai)
                handle_command(
                    "/research-snapshot-compare x.json y.json", self.ai
                )
            self.assertIn("Belum ada snapshot", output.getvalue())
            self.assertIn("ditolak", output.getvalue())
            self.assertFalse((Path(folder) / "satou_knowledge.db").exists())
            self.assertFalse((Path(folder) / "research_reports").exists())
            approve.assert_not_called()

    def test_changing_file_does_not_change_knowledge_status(self):
        old = self._export()
        self._change_excerpt()
        new = self._export(minutes=1)
        before = self._snapshot_db()
        compare_snapshots(self.directory, old.name, new.name)
        self.assertEqual(before, self._snapshot_db())


if __name__ == "__main__":
    unittest.main()
