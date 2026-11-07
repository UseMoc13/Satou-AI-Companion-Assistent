"""v5.13 phase 3 — offline source dependency candidate graph tests.

All inputs are synthetic and isolated in temporary SQLite knowledge stores.
"""
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.memory.knowledge import KnowledgeStore
from satou.research.provenance_registry import ProvenanceRegistry
from satou.research.source_clusters import (
    MAX_CLUSTER_SOURCES,
    audit_source_clusters,
    format_cluster_audit,
)
from satou.tools.web_search import SearchResult

A12 = "amber cobalt dahlia ember forest glacier harbor island juniper kettle lantern meadow"
B12 = "north olive pine quartz river stone tulip umber velvet willow xenon yellow"
C12 = "zebra acorn berry coral desert elm fig granite hazel indigo jade kiwi"


class SourceClusterTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.directory = Path(folder.name)
        self.knowledge = KnowledgeStore(self.directory)
        self.settings = SimpleNamespace(
            knowledge_enabled=True,
            data_dir=self.directory,
            provenance_manual_enabled=False,
        )
        self.ai = Mock(settings=self.settings)

    def _add(self, title: str, url: str, excerpt: str):
        inserted, linked = self.knowledge.add_sources([
            SearchResult(title, url, excerpt)
        ])
        self.assertEqual(linked, 1)
        with self.knowledge._connect() as db:
            return int(db.execute(
                "SELECT id FROM knowledge_sources ORDER BY id DESC LIMIT 1"
            ).fetchone()[0]), inserted

    def _snap(self):
        with self.knowledge._connect() as db:
            tables = db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "ORDER BY name"
            ).fetchall()
            items = db.execute(
                "SELECT * FROM knowledge_items ORDER BY id"
            ).fetchall()
            sources = db.execute(
                "SELECT * FROM knowledge_sources ORDER BY id"
            ).fetchall()
            annotations = (
                db.execute(
                    "SELECT * FROM knowledge_source_provenance ORDER BY id"
                ).fetchall()
                if any(name == "knowledge_source_provenance" for (name,) in tables)
                else None
            )
        return tables, items, sources, annotations

    def test_empty_store_no_provenance_table_created(self):
        before = self._snap()
        self.assertNotIn(("knowledge_source_provenance",), before[0])
        result = audit_source_clusters(self.knowledge)
        self.assertEqual(result.inspected, 0)
        self.assertEqual(result.groups, ())
        self.assertEqual(self._snap(), before)

    def test_one_item_has_no_dependency_candidate(self):
        self._add("Article", "https://one.example.org/page",
                  "A long and unique overview about an indie video game.")
        result = audit_source_clusters(self.knowledge)
        self.assertEqual(result.inspected, 1)
        self.assertEqual(result.groups, ())
        self.assertEqual(result.edges, ())

    def test_same_excerpt_two_urls_are_one_knowledge_item(self):
        content = A12 + " with completely identical source description."
        _, created = self._add("First", "https://a.example.org/a", content)
        self.assertEqual(created, 1)
        _, created = self._add("Mirror", "https://b.example.org/b", content)
        self.assertEqual(created, 0)
        result = audit_source_clusters(self.knowledge)
        self.assertEqual(result.groups, ((1, 2),))
        self.assertEqual(result.edges[0].reasons, ("same_knowledge_item",))
        self.assertEqual(len(result.edges), 1)

    def test_copied_run_12_words_different_saved_items(self):
        self._add("First", "https://one.example.org/a",
                  A12 + " an unrelated tail for the first article.")
        self._add("Second", "https://two.example.org/b",
                  "Introduction of another article. " + A12 +
                  " a distinct ending for the second article.")
        result = audit_source_clusters(self.knowledge)
        self.assertEqual(result.groups, ((1, 2),))
        self.assertEqual(result.edges[0].reasons, ("shared_12_word_run",))
        self.assertIn("shared_12_word_run", "\n".join(
            format_cluster_audit(result)))

    def test_shared_topic_but_no_twelve_word_run_no_group(self):
        self._add("A", "https://a.example.org/page",
                  "Hollow Knight is a challenging action adventure game.")
        self._add("B", "https://b.example.org/page",
                  "Hollow Knight features several challenging boss fights.")
        result = audit_source_clusters(self.knowledge)
        self.assertEqual(result.edges, ())
        self.assertEqual(result.groups, ())

    def test_same_hostname_unrelated_articles_do_not_group(self):
        self._add("Arknights", "https://wiki.example.org/arknights",
                  "A strategy role playing game set in a dystopian world.")
        self._add("Hollow Knight", "https://wiki.example.org/hollow-knight",
                  "An indie exploration adventure set below a fading town.")
        result = audit_source_clusters(self.knowledge)
        self.assertEqual(result.same_hostname_pairs, ((1, 2),))
        self.assertEqual(result.groups, ())
        self.assertIn("TIDAK membentuk", "\n".join(
            format_cluster_audit(result)))

    def test_chain_groups_do_not_infer_every_pair(self):
        self._add("A", "https://one.example.org/a", A12 +
                  " unique phrase for first document only.")
        self._add("B", "https://two.example.org/b", A12 + " " + B12 +
                  " a bridge through two different quotations.")
        self._add("C", "https://three.example.org/c", B12 +
                  " unique phrase for third document only.")
        result = audit_source_clusters(self.knowledge)
        self.assertEqual(result.groups, ((1, 2, 3),))
        self.assertEqual(
            {(e.source_a, e.source_b) for e in result.edges},
            {(1, 2), (2, 3)},
        )
        self.assertNotIn((1, 3), {
            (e.source_a, e.source_b) for e in result.edges
        })
        self.assertIn("belum tentu saling berkaitan", "\n".join(
            format_cluster_audit(result)))

    def test_manual_possible_reprint_links_stored_original(self):
        self._add("Original", "https://origin.example.org/post",
                  A12 + " unique text about the original material.")
        self._add("Reprint", "https://other.example.org/reprint",
                  C12 + " a separate description without overlapping words.")
        registry = ProvenanceRegistry(self.knowledge)
        preview = registry.preview(2, (
            '{"relationship":"possible_reprint",'
            '"original_url":"https://origin.example.org/post"}'
        ))
        self.assertTrue(registry.commit(preview, approved=True))
        result = audit_source_clusters(self.knowledge)
        self.assertEqual(result.groups, ((1, 2),))
        self.assertEqual(
            result.edges[0].reasons, ("manual_possible_reprint",)
        )

    def test_manual_possible_citation_links_to_known_source(self):
        self._add("Origin", "https://origin.example.org/post", A12 +
                  " description originally appearing on a public page.")
        self._add("Citation", "https://other.example.org/cites", C12 +
                  " another public page with different wording.")
        registry = ProvenanceRegistry(self.knowledge)
        registry.commit(registry.preview(
            2, '{"relationship":"possible_citation",'
               '"original_url":"https://origin.example.org/post"}'
        ), approved=True)
        result = audit_source_clusters(self.knowledge)
        self.assertEqual(
            result.edges[0].reasons, ("manual_possible_citation",)
        )
        self.assertIn("manual_*", "\n".join(format_cluster_audit(result)))

    def test_unknown_and_possible_original_never_create_edge(self):
        self._add("Page A", "https://a.example.org/p", A12 + " alpha.")
        self._add("Page B", "https://b.example.org/p", C12 + " beta.")
        registry = ProvenanceRegistry(self.knowledge)
        registry.commit(registry.preview(
            2, '{"relationship":"possible_original",'
               '"original_url":"https://a.example.org/p"}'
        ), approved=True)
        self.assertEqual(audit_source_clusters(self.knowledge).groups, ())
        registry.commit(registry.preview(
            2, '{"relationship":"unknown"}'
        ), approved=True)
        self.assertEqual(audit_source_clusters(self.knowledge).groups, ())

    def test_stale_manual_annotation_is_ignored(self):
        self._add("Original", "https://a.example.org/p", A12 + " alpha.")
        self._add("Second", "https://b.example.org/p", C12 + " beta.")
        registry = ProvenanceRegistry(self.knowledge)
        registry.commit(registry.preview(
            2, '{"relationship":"possible_reprint",'
               '"original_url":"https://a.example.org/p"}'
        ), approved=True)
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_sources SET source_title=? WHERE id=2",
                ("Changed article title",)
            )
        result = audit_source_clusters(self.knowledge)
        self.assertEqual(result.groups, ())
        self.assertEqual(result.stale_annotations_ignored, 1)

    def test_manual_target_missing_in_sample_reported(self):
        self._add("Original", "https://a.example.org/p", A12 + " alpha.")
        self._add("Second", "https://b.example.org/p", C12 + " beta.")
        registry = ProvenanceRegistry(self.knowledge)
        registry.commit(registry.preview(
            2, '{"relationship":"possible_reprint",'
               '"original_url":"https://a.example.org/p"}'
        ), approved=True)
        result = audit_source_clusters(self.knowledge, limit=1)
        self.assertEqual(result.inspected, 1)
        self.assertEqual(result.groups, ())
        self.assertEqual(result.ambiguous_manual_links_ignored, 1)

    def test_ambiguous_target_url_multiple_versions_not_assumed(self):
        self._add("Version 1", "https://a.example.org/post",
                  A12 + " first version of article.")
        self._add("Version 2", "https://a.example.org/post",
                  C12 + " different version of article.")
        self._add("Other", "https://b.example.org/post", B12 +
                  " commentary about another different article.")
        registry = ProvenanceRegistry(self.knowledge)
        registry.commit(registry.preview(
            3, '{"relationship":"possible_reprint",'
               '"original_url":"https://a.example.org/post"}'
        ), approved=True)
        result = audit_source_clusters(self.knowledge)
        self.assertEqual(result.ambiguous_manual_links_ignored, 1)
        self.assertEqual(result.groups, ())

    def test_self_reference_does_not_make_cluster(self):
        self._add("Article", "https://a.example.org/post", A12 + " alpha.")
        registry = ProvenanceRegistry(self.knowledge)
        registry.commit(registry.preview(
            1, '{"relationship":"possible_reprint",'
               '"original_url":"https://a.example.org/post"}'
        ), approved=True)
        result = audit_source_clusters(self.knowledge)
        self.assertEqual(result.edges, ())
        self.assertEqual(result.groups, ())

    def test_latest_twenty_not_oldest_and_partial_warning(self):
        for i in range(22):
            self._add(
                f"Different article {i}", f"https://host{i}.example.org/post",
                f"Unique description for article number {i} " +
                ("amber" if i % 2 else "violet") +
                " describing some individual topic at length."
            )
        result = audit_source_clusters(self.knowledge, limit=20)
        self.assertEqual(result.total_saved_sources, 22)
        self.assertEqual(result.inspected, 20)
        self.assertIn("Audit parsial", "\n".join(format_cluster_audit(result)))
        self.assertLessEqual(result.inspected, MAX_CLUSTER_SOURCES)

    def test_limit_zero_bool_and_21_rejected(self):
        for invalid in (0, 21, -1, True, False, "5"):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                audit_source_clusters(self.knowledge, limit=invalid)

    def test_read_only_report_leaks_no_snippets_or_urls_or_manual_note(self):
        marker = "DRY_RUN_ONLY_SENSITIVE_TEST_MARKER"
        self._add("Test", "https://one.example.org/page?tracking=HIDDENQUERY",
                  A12 + " " + marker)
        self._add("Test 2", "https://two.example.org/page",
                  A12 + " alternate wording.")
        registry = ProvenanceRegistry(self.knowledge)
        registry.commit(registry.preview(
            2, '{"note":"Manual hypothetical description","publisher":"Test"}'
        ), approved=True)
        before = self._snap()
        with redirect_stdout(io.StringIO()) as output, \
                patch("satou.cli.search_web") as web, \
                patch("builtins.input") as approval:
            handle_command("/provenance-clusters 20", self.ai)
        after = self._snap()
        text = output.getvalue()
        self.assertEqual(before, after)
        self.assertNotIn(marker, text)
        self.assertNotIn("HIDDENQUERY", text)
        self.assertNotIn("Manual hypothetical", text)
        self.assertNotIn("https://", text)
        self.assertIn("Kandidat klaster", text)
        web.assert_not_called()
        approval.assert_not_called()
        self.ai.local.chat.assert_not_called()

    def test_cli_works_when_provenance_annotation_write_off(self):
        self._add("A", "https://one.example.org/post", A12 + " alpha.")
        self._add("B", "https://two.example.org/post", A12 + " beta.")
        self.settings.provenance_manual_enabled = False
        with redirect_stdout(io.StringIO()) as output:
            handle_command("/provenance-clusters", self.ai)
        self.assertIn("source #1", output.getvalue())
        self.assertIn("source #2", output.getvalue())

    def test_cli_invalid_limits_no_fetch_or_model(self):
        with redirect_stdout(io.StringIO()) as output, \
                patch("satou.cli.search_web") as search:
            for command in (
                "/provenance-clusters 21",
                "/provenance-clusters 0",
                "/provenance-clusters " + "9" * 5000,
            ):
                handle_command(command, self.ai)
        self.assertEqual(output.getvalue().count("gagal"), 3)
        search.assert_not_called()
        self.ai.local.chat.assert_not_called()

    def test_cli_disabled_does_not_create_database(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        target = Path(folder.name)
        self.settings.knowledge_enabled = False
        self.settings.data_dir = target
        with redirect_stdout(io.StringIO()) as output:
            handle_command("/provenance-clusters", self.ai)
        self.assertIn("belum aktif", output.getvalue())
        self.assertFalse((target / "satou_knowledge.db").exists())


if __name__ == "__main__":
    unittest.main()
