"""Satou v5.13 phase 4: offline, consent-gated manual source-pair reviews."""
import io
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.memory.knowledge import KnowledgeStore
from satou.research.dependency_review import DependencyReviewStore
from satou.research.provenance_registry import ProvenanceRegistry
from satou.tools.web_search import SearchResult

SHARED = "amber cobalt dahlia ember forest glacier harbor island juniper kettle lantern meadow"
DIFFERENT = "north olive pine quartz river stone tulip umber velvet willow xenon yellow"


class ReviewFixture:
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.knowledge = KnowledgeStore(self.directory)
        self.knowledge.add_sources([
            SearchResult("First", "https://one.example.org/post",
                         SHARED + " with a unique first source ending."),
            SearchResult("Second", "https://two.example.org/post",
                         SHARED + " with different last part of text."),
            SearchResult("Third", "https://three.example.org/post",
                         DIFFERENT + " one unique third text."),
        ])
        self.store = DependencyReviewStore(self.knowledge)
        self.settings = SimpleNamespace(
            knowledge_enabled=True, dependency_review_enabled=True,
            provenance_manual_enabled=True, data_dir=self.directory,
        )
        self.ai = Mock(settings=self.settings)

    def _snapshot(self):
        with self.knowledge._connect() as db:
            previous_tables = db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "ORDER BY name"
            ).fetchall()
            items = db.execute("SELECT * FROM knowledge_items").fetchall()
            sources = db.execute("SELECT * FROM knowledge_sources").fetchall()
            claims = (
                db.execute("SELECT * FROM knowledge_claims").fetchall()
                if ("knowledge_claims",) in previous_tables else None
            )
            reviews = (
                db.execute(
                    "SELECT * FROM knowledge_source_dependency_reviews"
                ).fetchall()
                if ("knowledge_source_dependency_reviews",) in previous_tables
                else None
            )
        return previous_tables, items, sources, claims, reviews

    def _table_exists(self):
        with self.knowledge._connect() as db:
            return bool(db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' "
                "AND name='knowledge_source_dependency_reviews'"
            ).fetchone())

    def _edit_source_title(self, sid=1):
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_sources SET source_title=? WHERE id=?",
                ("Source updated after consent", sid),
            )


class RegistryReviewTests(ReviewFixture, unittest.TestCase):
    def test_stats_list_and_show_do_not_create_schema(self):
        before = self._snapshot()
        self.assertFalse(self._table_exists())
        self.assertEqual(self.store.stats(), {
            "candidates": 1, "pairs_reviewed": 0, "revisions": 0
        })
        count, entries = self.store.list_candidates()
        self.assertEqual(count, 1)
        self.assertEqual(entries[0].decision, "belum_direview")
        self.assertEqual(entries[0].snapshot.reasons, ("shared_12_word_run",))
        snapshot, history = self.store.show(1, 2)
        self.assertIsNotNone(snapshot)
        self.assertEqual(history, [])
        self.assertEqual(before, self._snapshot())

    def test_preview_read_only_and_pair_ids_are_canonical(self):
        before = self._snapshot()
        preview = self.store.preview(2, 1, "insufficient_evidence")
        self.assertEqual((preview.snapshot.source_a, preview.snapshot.source_b),
                         (1, 2))
        self.assertTrue(preview.changed)
        self.assertEqual(preview.expected_version, 0)
        self.assertEqual(before, self._snapshot())

    def test_commit_rejects_every_non_true_approval(self):
        preview = self.store.preview(1, 2, "possible_dependency")
        for answer in (False, None, "YA", "ya", 1):
            with self.subTest(answer=answer), self.assertRaises(ValueError):
                self.store.commit(preview, approved=answer)
        self.assertFalse(self._table_exists())

    def test_first_write_append_only_and_no_legacy_mutations(self):
        before = self._snapshot()
        preview = self.store.preview(1, 2, "possible_dependency")
        self.assertTrue(self.store.commit(preview, approved=True))
        after = self._snapshot()
        self.assertEqual(before[1:4], after[1:4])
        self.assertEqual(self.store.stats(), {
            "candidates": 1, "pairs_reviewed": 1, "revisions": 1
        })
        self.assertEqual(after[4][0][4], "possible_dependency")
        self.assertEqual(self.store.show(1, 2)[1][0].version, 1)

    def test_same_review_does_not_create_new_version(self):
        first = self.store.preview(1, 2, "possible_dependency")
        self.store.commit(first, approved=True)
        repeat = self.store.preview(1, 2, "possible_dependency")
        self.assertFalse(repeat.changed)
        self.assertFalse(self.store.commit(repeat, approved=True))
        self.assertEqual(self.store.stats()["revisions"], 1)

    def test_amended_decision_appends_history(self):
        self.store.commit(
            self.store.preview(1, 2, "possible_dependency"),
            approved=True
        )
        self.store.commit(
            self.store.preview(1, 2, "rejected_hypothesis"),
            approved=True
        )
        rows = self.store.show(1, 2)[1]
        self.assertEqual([r.version for r in rows], [2, 1])
        self.assertEqual(
            [r.decision for r in rows],
            ["rejected_hypothesis", "possible_dependency"]
        )
        self.assertEqual(self.store.stats()["revisions"], 2)

    def test_source_title_changed_during_consent_aborts(self):
        preview = self.store.preview(1, 2, "possible_dependency")
        self._edit_source_title()
        with self.assertRaises(ValueError):
            self.store.commit(preview, approved=True)
        self.assertFalse(self._table_exists())

    def test_source_excerpt_changed_during_consent_aborts(self):
        preview = self.store.preview(1, 2, "possible_dependency")
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_items SET excerpt=excerpt || ' revised' "
                "WHERE id=1"
            )
        with self.assertRaises(ValueError):
            self.store.commit(preview, approved=True)
        self.assertFalse(self._table_exists())

    def test_review_race_between_two_previews_is_rejected(self):
        first = self.store.preview(1, 2, "possible_dependency")
        other = self.store.preview(1, 2, "insufficient_evidence")
        self.store.commit(other, approved=True)
        with self.assertRaises(ValueError):
            self.store.commit(first, approved=True)
        self.assertEqual(self.store.stats()["revisions"], 1)

    def test_source_change_marks_old_record_stale_and_allows_new_version(self):
        self.store.commit(
            self.store.preview(1, 2, "possible_dependency"), approved=True
        )
        self._edit_source_title()
        total, rows = self.store.list_candidates()
        self.assertEqual(total, 1)
        self.assertTrue(rows[0].stale)
        renewed = self.store.preview(1, 2, "possible_dependency")
        self.assertTrue(renewed.changed)
        self.assertTrue(self.store.commit(renewed, approved=True))
        current, history = self.store.show(1, 2)
        self.assertEqual([r.version for r in history], [2, 1])
        self.assertEqual(history[0].pair_fingerprint, current.fingerprint)
        self.assertNotEqual(history[1].pair_fingerprint, current.fingerprint)

    def test_manual_provenance_version_changed_during_consent_aborts(self):
        preview = self.store.preview(1, 2, "possible_dependency")
        registry = ProvenanceRegistry(self.knowledge)
        registry.commit(
            registry.preview(1, '{"publisher":"Example Publisher"}'),
            approved=True
        )
        with self.assertRaises(ValueError):
            self.store.commit(preview, approved=True)
        self.assertFalse(self._table_exists())

    def test_pair_from_manual_provenance_candidate_reviewable(self):
        registry = ProvenanceRegistry(self.knowledge)
        registry.commit(
            registry.preview(
                3, '{"relationship":"possible_reprint",'
                   '"original_url":"https://one.example.org/post"}'
            ), approved=True
        )
        preview = self.store.preview(1, 3, "insufficient_evidence")
        self.assertEqual(
            preview.snapshot.reasons, ("manual_possible_reprint",)
        )
        self.store.commit(preview, approved=True)
        self.assertEqual(self.store.show(1, 3)[1][0].decision,
                         "insufficient_evidence")

    def test_non_candidate_pair_and_self_reference_rejected(self):
        for a, b in ((1, 3), (3, 3), (1, 999), (-1, 2)):
            with self.subTest(pair=(a, b)), self.assertRaises(ValueError):
                self.store.preview(a, b, "possible_dependency")
        self.assertFalse(self._table_exists())

    def test_same_hostname_alone_cannot_be_manually_reviewed(self):
        self.knowledge.add_sources([
            SearchResult(
                "Another article", "https://one.example.org/different",
                DIFFERENT + " an unrelated account of something else."
            )
        ])
        with self.assertRaises(ValueError):
            self.store.preview(1, 4, "possible_dependency")
        self.assertFalse(self._table_exists())

    def test_shared_cluster_does_not_imply_a_direct_pair(self):
        with tempfile.TemporaryDirectory() as folder:
            knowledge = KnowledgeStore(Path(folder))
            knowledge.add_sources([
                SearchResult("A", "https://first.example.org/p",
                             SHARED + " with only the first text."),
                SearchResult("B", "https://second.example.org/p",
                             SHARED + " " + DIFFERENT + " linking two texts."),
                SearchResult("C", "https://third.example.org/p",
                             DIFFERENT + " and the third ending."),
            ])
            other_store = DependencyReviewStore(knowledge)
            with self.assertRaises(ValueError):
                other_store.preview(1, 3, "possible_dependency")
            self.assertTrue(
                other_store.preview(1, 2, "possible_dependency").changed
            )
            self.assertTrue(
                other_store.preview(2, 3, "insufficient_evidence").changed
            )

    def test_bad_decisions_do_not_mutate(self):
        for decision in ("verified", "independent", "", "approve",
                         "confirmed_dependency", None, 1):
            with self.subTest(decision=decision), self.assertRaises(ValueError):
                self.store.preview(1, 2, decision)
        self.assertFalse(self._table_exists())

    def test_older_sources_outside_20_window_not_reviewable(self):
        for i in range(22):
            self.knowledge.add_sources([
                SearchResult(
                    "New item", f"https://host{i}.example.org/post",
                    f"A uniquely worded informational snippet number {i} "
                    "describing a different publication and subject."
                )
            ])
        with self.assertRaises(ValueError):
            self.store.preview(1, 2, "possible_dependency")

    def test_read_only_reports_hide_source_contents(self):
        sensitive_marker = "secret-marker-do-not-render"
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_sources SET url=url || '?auth=' || ? "
                "WHERE id=1", (sensitive_marker,)
            )
        with redirect_stdout(io.StringIO()) as output, \
                patch("satou.cli.search_web") as web, \
                patch("builtins.input") as consent:
            for command in ("/dependency-review-stats",
                            "/dependency-review-list 20",
                            "/dependency-review-show 1 2"):
                handle_command(command, self.ai)
        self.assertNotIn(sensitive_marker, output.getvalue())
        self.assertNotIn("https://", output.getvalue())
        web.assert_not_called()
        consent.assert_not_called()
        self.ai.local.chat.assert_not_called()

    def test_show_history_after_candidate_signal_disappears(self):
        self.store.commit(
            self.store.preview(1, 2, "possible_dependency"), approved=True
        )
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_items SET excerpt=? WHERE id=2",
                (DIFFERENT + " ending without overlap",)
            )
        current, rows = self.store.show(1, 2)
        self.assertIsNone(current)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].decision, "possible_dependency")
        with redirect_stdout(io.StringIO()) as output:
            handle_command("/dependency-review-show 1 2", self.ai)
        self.assertIn("Tidak ada sinyal", output.getvalue())
        self.assertIn("STALE", output.getvalue())

    def test_list_limit_and_history_limit(self):
        for limit in (0, 21, -1, True, "5"):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                self.store.list_candidates(limit)
            with self.subTest(history=limit), self.assertRaises(ValueError):
                self.store.show(1, 2, limit)

    def test_schema_is_created_only_on_approved_write(self):
        self.store.preview(1, 2, "possible_dependency")
        self.store.show(1, 2)
        self.store.list_candidates()
        self.assertFalse(self._table_exists())
        self.store.commit(
            self.store.preview(1, 2, "possible_dependency"), approved=True
        )
        self.assertTrue(self._table_exists())


class ReviewCliTests(ReviewFixture, unittest.TestCase):
    def test_denial_tidak_and_lowercase_do_not_write(self):
        for answer in ("TIDAK", "ya", "YA ", "", None):
            with self.subTest(answer=answer):
                with redirect_stdout(io.StringIO()) as output, \
                        patch("builtins.input", return_value=answer):
                    handle_command(
                        "/dependency-review 1 2 possible_dependency", self.ai
                    )
                self.assertIn("dibatalkan", output.getvalue())
                self.assertFalse(self._table_exists())

    def test_eof_and_interrupt_are_denial(self):
        for exc in (EOFError, KeyboardInterrupt):
            with self.subTest(exc=exc):
                with redirect_stdout(io.StringIO()) as output, \
                        patch("builtins.input", side_effect=exc):
                    handle_command(
                        "/dependency-review 1 2 possible_dependency", self.ai
                    )
                self.assertIn("dibatalkan", output.getvalue())
                self.assertFalse(self._table_exists())

    def test_uppercase_ya_saves_exactly_one_version(self):
        with redirect_stdout(io.StringIO()) as output, \
                patch("builtins.input", return_value="YA") as prompt:
            handle_command("/dependency-review 1 2 possible_dependency", self.ai)
        self.assertIn("review v1 disimpan", output.getvalue())
        self.assertEqual(prompt.call_count, 1)
        self.assertEqual(self.store.stats()["revisions"], 1)

    def test_repeated_command_does_not_prompt(self):
        with redirect_stdout(io.StringIO()), \
                patch("builtins.input", return_value="YA"):
            handle_command("/dependency-review 1 2 possible_dependency", self.ai)
        with redirect_stdout(io.StringIO()) as output, \
                patch("builtins.input") as prompt:
            handle_command("/dependency-review 2 1 possible_dependency", self.ai)
        prompt.assert_not_called()
        self.assertIn("Keputusan sama", output.getvalue())
        self.assertEqual(self.store.stats()["revisions"], 1)

    def test_disabled_flag_rejects_before_prompt(self):
        self.settings.dependency_review_enabled = False
        with redirect_stdout(io.StringIO()) as output, \
                patch("builtins.input") as prompt:
            handle_command("/dependency-review 1 2 possible_dependency", self.ai)
        self.assertIn("nonaktif", output.getvalue())
        prompt.assert_not_called()
        self.assertFalse(self._table_exists())

    def test_missing_knowledge_disallows_review_and_database_creation(self):
        empty_dir = tempfile.TemporaryDirectory()
        self.addCleanup(empty_dir.cleanup)
        self.settings.data_dir = Path(empty_dir.name)
        self.settings.knowledge_enabled = False
        with redirect_stdout(io.StringIO()) as output, \
                patch("builtins.input") as prompt:
            handle_command("/dependency-review-stats", self.ai)
            handle_command("/dependency-review 1 2 possible_dependency", self.ai)
        self.assertIn("belum diaktifkan", output.getvalue())
        self.assertFalse((self.settings.data_dir / "satou_knowledge.db").exists())
        prompt.assert_not_called()

    def test_bad_commands_never_prompt_or_write(self):
        commands = [
            "/dependency-review 1 3 possible_dependency",
            "/dependency-review 1 2 verified",
            "/dependency-review 1 2",
            "/dependency-review 1",
            "/dependency-review 999999999999999999999999999 2 possible_dependency",
            "/dependency-review-show 1 1",
            "/dependency-review-list 21",
        ]
        with redirect_stdout(io.StringIO()) as output, \
                patch("builtins.input") as prompt:
            for cmd in commands:
                handle_command(cmd, self.ai)
        self.assertIn("ditolak", output.getvalue())
        prompt.assert_not_called()
        self.assertFalse(self._table_exists())

    def test_signal_changes_during_permission_prevent_write(self):
        def mutate(_):
            self._edit_source_title()
            return "YA"
        with redirect_stdout(io.StringIO()) as output, \
                patch("builtins.input", side_effect=mutate):
            handle_command("/dependency-review 1 2 possible_dependency", self.ai)
        self.assertIn("tidak disimpan", output.getvalue())
        self.assertFalse(self._table_exists())

    def test_read_commands_do_not_prompt_or_use_web_or_models(self):
        original = self._snapshot()
        with redirect_stdout(io.StringIO()) as output, \
                patch("builtins.input") as prompt, \
                patch("satou.cli.search_web") as search:
            handle_command("/dependency-review-stats", self.ai)
            handle_command("/dependency-review-list", self.ai)
            handle_command("/dependency-review-show 1 2", self.ai)
        self.assertIn("Pair #1/#2 | signal=shared_12_word_run", output.getvalue())
        self.assertIn("Review manual pair #1/#2", output.getvalue())
        self.assertEqual(original, self._snapshot())
        prompt.assert_not_called()
        search.assert_not_called()
        self.ai.local.chat.assert_not_called()
        self.ai.cloud.chat.assert_not_called()


if __name__ == "__main__":
    unittest.main()
