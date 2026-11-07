"""Satou v5.14 phase 2 — isolated, offline audit timeline and advice tests."""
import hashlib
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from test_research_queue import QueueFixture, MODEL
from satou.cli import handle_command
from satou.memory.claims import ClaimStore
from satou.memory.knowledge import KnowledgeStore
from satou.research.audit_timeline import (
    MAX_EVENTS, EvidenceTimeline, audit_timeline, format_timeline,
    format_next_steps, format_dossier, make_dossier, recommend_next_steps,
)
from satou.research.dependency_review import DependencyReviewStore
from satou.research.provenance_registry import ProvenanceRegistry
from satou.research.unified_assessment import assess_claim
from satou.tools.web_search import SearchResult

WORDS = "amber cobalt dahlia ember forest glacier harbor island juniper kettle lantern meadow"
OTHER = "north olive pine quartz river stone tulip umber velvet willow xenon yellow"


class AuditTimelineTests(QueueFixture):
    def _tables(self):
        with self.knowledge._connect() as db:
            names = [
                row[0] for row in db.execute(
                    "SELECT name FROM sqlite_master "
                    "WHERE type='table' ORDER BY name"
                ).fetchall()
            ]
            selected = (
                "knowledge_items", "knowledge_sources", "knowledge_claims",
                "knowledge_claim_evidence", "knowledge_evidence_reviews",
                "knowledge_source_provenance",
                "knowledge_source_dependency_reviews",
            )
            return {
                "tables": names,
                **{n: db.execute("SELECT * FROM " + n).fetchall()
                   for n in selected if n in names},
            }

    def _link(self, name, url, excerpt, linked=True):
        self.knowledge.add_sources([
            SearchResult(name, url, excerpt)
        ])
        with self.knowledge._connect() as db:
            row = db.execute(
                "SELECT s.id,s.knowledge_id FROM knowledge_sources s "
                "WHERE s.url=?", (url,)
            ).fetchone()
            self.assertIsNotNone(row)
            if linked:
                db.execute(
                    "INSERT INTO knowledge_claim_evidence "
                    "(claim_id,knowledge_id,quote) VALUES(3,?,?)",
                    (row[1], excerpt[:260])
                )
        return int(row[0])

    def _linked_pair(self):
        a = self._link(
            "First", "https://first.example.org/a",
            WORDS + " one separate ending for this first source."
        )
        b = self._link(
            "Second", "https://second.example.org/b",
            WORDS + " another different ending for this second source."
        )
        return a, b

    def test_initial_timeline_has_recorded_claim_source_and_review(self):
        report = make_dossier(self.knowledge, 3)
        events = report.timeline.events
        self.assertEqual(report.timeline.total_events, 3)
        self.assertEqual({
            e.kind for e in events
        }, {"claim_recorded", "source_first_seen", "evidence_review"})
        self.assertEqual(report.timeline.url_count, 1)
        self.assertEqual(report.timeline.linked_evidence_count, 1)
        self.assertEqual(report.timeline.omitted, 0)

    def test_timeline_reports_first_seen_not_publication(self):
        text = "\n".join(format_timeline(
            make_dossier(self.knowledge, 3).timeline
        ))
        self.assertIn("first_seen", text)
        self.assertIn("bukan saat diterbitkan", text)
        self.assertIn("BUKAN tanggal kejadian faktual", text)

    def test_read_only_schemas_and_data_unchanged(self):
        before = self._tables()
        report = make_dossier(self.knowledge, 3)
        lines = format_dossier(report)
        self.assertEqual(before, self._tables())
        self.assertIn("Unified Research Report claim #3", "\n".join(lines))
        self.assertNotIn("knowledge_source_provenance", before["tables"])
        self.assertNotIn("knowledge_source_dependency_reviews",
                         before["tables"])

    def test_sort_by_timestamp_not_record_id(self):
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_claims SET created_at=100 WHERE id=3"
            )
            db.execute(
                "UPDATE knowledge_sources SET first_seen_at=200 WHERE id=3"
            )
            db.execute(
                "UPDATE knowledge_evidence_reviews "
                "SET reviewed_at=300 WHERE claim_id=3"
            )
        events = make_dossier(self.knowledge, 3).timeline.events
        self.assertEqual(
            [(e.timestamp, e.kind) for e in events],
            [(300, "evidence_review"), (200, "source_first_seen"),
             (100, "claim_recorded")]
        )

    def test_other_claim_sources_and_reviews_not_included(self):
        self._link(
            "Unrelated", "https://unlinked.example.org/p",
            OTHER + " an unrelated and potentially sensitive article.",
            linked=False
        )
        result = make_dossier(self.knowledge, 3)
        self.assertEqual(result.timeline.total_events, 3)
        self.assertNotIn(4, [e.item_a for e in result.timeline.events
                             if e.kind == "source_first_seen"])

    def test_second_linked_evidence_adds_source_event_not_fake_claim_link(self):
        sid = self._link(
            "Linkable", "https://linked.example.org/page",
            OTHER + " an additional knowledge item with a different text."
        )
        result = make_dossier(self.knowledge, 3)
        self.assertEqual(result.timeline.url_count, 2)
        self.assertEqual(
            {e.item_a for e in result.timeline.events
             if e.kind == "source_first_seen"}, {3, sid}
        )
        # Evidence associations do not have timestamps; do not invent them.
        self.assertNotIn("evidence_linked", [
            e.kind for e in result.timeline.events
        ])

    def test_provenance_version_history_in_timeline(self):
        registry = ProvenanceRegistry(self.knowledge)
        registry.commit(
            registry.preview(3, '{"relationship":"possible_original"}'),
            approved=True
        )
        registry.commit(
            registry.preview(3, '{"relationship":"unknown"}'),
            approved=True
        )
        events = make_dossier(self.knowledge, 3).timeline.events
        manual = [e for e in events if e.kind == "provenance_annotation"]
        self.assertEqual(sorted(e.version for e in manual), [1, 2])
        self.assertEqual({e.current for e in manual}, {"current", "superseded"})
        self.assertEqual({
            e.detail for e in manual
        }, {"possible_original", "unknown"})

    def test_stale_provenance_revision_is_labelled(self):
        registry = ProvenanceRegistry(self.knowledge)
        registry.commit(
            registry.preview(3, '{"publisher":"Source Publisher"}'),
            approved=True
        )
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_sources SET source_title='New title' WHERE id=3"
            )
        manual = [e for e in make_dossier(
            self.knowledge, 3
        ).timeline.events if e.kind == "provenance_annotation"]
        self.assertEqual(len(manual), 1)
        self.assertEqual(manual[0].current, "stale")

    def test_old_manual_review_revision_is_superseded(self):
        a, b = self._linked_pair()
        store = DependencyReviewStore(self.knowledge)
        store.commit(store.preview(
            a, b, "possible_dependency"
        ), approved=True)
        store.commit(store.preview(
            a, b, "rejected_hypothesis"
        ), approved=True)
        reviewed = [e for e in make_dossier(
            self.knowledge, 3
        ).timeline.events if e.kind == "dependency_review"]
        self.assertEqual(len(reviewed), 2)
        self.assertEqual({
            (e.version, e.current) for e in reviewed
        }, {(1, "superseded"), (2, "current")})

    def test_unlinked_provenance_not_in_timeline(self):
        sid = self._link(
            "Unlinked", "https://unlinked.example.org/page",
            OTHER + " another unlinked entry.", linked=False
        )
        registry = ProvenanceRegistry(self.knowledge)
        registry.commit(
            registry.preview(sid, '{"publisher":"Unlinked Publisher"}'),
            approved=True
        )
        events = make_dossier(self.knowledge, 3).timeline.events
        self.assertFalse(any(
            e.kind == "provenance_annotation" for e in events
        ))

    def test_review_event_detail_is_fixed_verdict_no_reviewer_model(self):
        lines = "\n".join(format_timeline(
            make_dossier(self.knowledge, 3).timeline
        ))
        self.assertIn("entails", lines)
        self.assertNotIn(MODEL, lines)
        self.assertNotIn("Hollow Knight", lines)
        self.assertNotIn("https://", lines)

    def test_review_stale_after_excerpt_changes(self):
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_items SET excerpt=excerpt || ' changed' "
                "WHERE id=3"
            )
        events = make_dossier(self.knowledge, 3).timeline.events
        reviewed = [e for e in events if e.kind == "evidence_review"]
        self.assertEqual(len(reviewed), 1)
        self.assertEqual(reviewed[0].current, "stale")

    def test_dependency_review_history_both_endpoints_required(self):
        a, b = self._linked_pair()
        store = DependencyReviewStore(self.knowledge)
        store.commit(
            store.preview(a, b, "insufficient_evidence"), approved=True
        )
        events = make_dossier(self.knowledge, 3).timeline.events
        decisions = [e for e in events if e.kind == "dependency_review"]
        self.assertEqual(len(decisions), 1)
        self.assertEqual((decisions[0].item_a, decisions[0].item_b), (a, b))
        self.assertEqual(decisions[0].detail, "insufficient_evidence")
        self.assertEqual(decisions[0].version, 1)

    def test_unlinked_dependency_pair_never_in_timeline(self):
        a, b = self._linked_pair()
        u = self._link(
            "Unlinked", "https://unlinked.example.org/page",
            WORDS + " a third distinct source.", linked=False
        )
        store = DependencyReviewStore(self.knowledge)
        store.commit(store.preview(a, u, "possible_dependency"),
                     approved=True)
        events = make_dossier(self.knowledge, 3).timeline.events
        self.assertFalse(any(
            e.kind == "dependency_review" for e in events
        ))

    def test_missing_current_edge_marks_historical_review(self):
        a, b = self._linked_pair()
        store = DependencyReviewStore(self.knowledge)
        store.commit(
            store.preview(a, b, "possible_dependency"), approved=True
        )
        with self.knowledge._connect() as db:
            knowledge_id = db.execute(
                "SELECT knowledge_id FROM knowledge_sources WHERE id=?", (b,)
            ).fetchone()[0]
            db.execute(
                "UPDATE knowledge_items SET excerpt=? WHERE id=?",
                (OTHER + " no shared text remains.", knowledge_id)
            )
        events = make_dossier(self.knowledge, 3).timeline.events
        decisions = [e for e in events if e.kind == "dependency_review"]
        self.assertEqual(len(decisions), 1)
        self.assertEqual(decisions[0].current, "stale_or_outside_window")

    def test_no_review_table_after_read_only_assessment(self):
        with self.knowledge._connect() as db:
            db.execute("DROP TABLE knowledge_evidence_reviews")
        dossier = make_dossier(self.knowledge, 3)
        self.assertFalse(any(
            e.kind == "evidence_review" for e in dossier.timeline.events
        ))
        self.assertIn("needs_more_evidence", dossier.assessment.flags)

    def test_deterministic_recommendation_for_one_evidence(self):
        assessment = assess_claim(self.knowledge, 3)
        actions = recommend_next_steps(assessment)
        self.assertEqual(
            [a.code for a in actions],
            ["seek_distinct_evidence", "avoid_independence_claim"]
        )
        self.assertIn(
            "/research-evidence-audit 3",
            "\n".join(format_next_steps(assessment))
        )
        self.assertEqual(actions, recommend_next_steps(assessment))

    def test_dependency_recommendation_is_read_only_show_command(self):
        a, b = self._linked_pair()
        assessment = assess_claim(self.knowledge, 3)
        actions = recommend_next_steps(assessment)
        dependency = next(
            action for action in actions if action.code == "inspect_dependency"
        )
        self.assertEqual(dependency.command,
                         f"/dependency-review-show {a} {b}")
        self.assertNotIn("/dependency-review ", dependency.command)

    def test_human_review_recommendation_uses_evidence_audit(self):
        registry = ProvenanceRegistry(self.knowledge)
        registry.commit(
            registry.preview(3, '{"publisher":"Example Publisher"}'),
            approved=True
        )
        with self.knowledge._connect() as db:
            db.execute(
                "UPDATE knowledge_sources SET source_title='Changed title' "
                "WHERE id=3"
            )
        assessment = assess_claim(self.knowledge, 3)
        actions = recommend_next_steps(assessment)
        self.assertEqual(actions[0].code, "review_uncertainties")
        self.assertEqual(actions[0].command,
                         "/research-evidence-audit 3")

    def test_partial_advice_never_starts_research(self):
        for i in range(23):
            self.knowledge.add_sources([
                SearchResult(f"Other {i}", f"https://host{i}.example.org/p",
                             "Each item has its own description " +
                             str(i) + " with distinct informational content.")
            ])
        assessment = assess_claim(self.knowledge, 3)
        self.assertIn("audit_partial", assessment.flags)
        steps = recommend_next_steps(assessment)
        self.assertIn("inspect_coverage", [s.code for s in steps])
        self.assertFalse(any(
            "/research-run " in (s.command or "") for s in steps
        ))

    def test_timeline_limit_validation(self):
        assessment = assess_claim(self.knowledge, 3)
        for limit in (0, 31, True, -1, "2"):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                audit_timeline(self.knowledge, assessment, limit=limit)
        self.assertLessEqual(
            len(audit_timeline(self.knowledge, assessment, limit=1).events), 1
        )

    def test_more_than_80_annotation_events_is_bounded(self):
        registry = ProvenanceRegistry(self.knowledge)
        with self.knowledge._connect() as db:
            sid, kid, url, title = db.execute(
                "SELECT id,knowledge_id,url,source_title "
                "FROM knowledge_sources WHERE id=3"
            ).fetchone()
            from satou.research.source_clusters import _source_fingerprint
            fp = _source_fingerprint(sid, kid, url, title)
            db.executemany(
                "INSERT INTO knowledge_source_provenance "
                "(source_id,version,publisher,author,published_on,"
                "original_url,relationship,note,method,source_fingerprint,"
                "recorded_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                [
                    (sid, i, None, None, None, None, "unknown", None,
                     "manual_unverified", fp, i)
                    for i in range(1, 90)
                ]
            )
        result = make_dossier(self.knowledge, 3, limit=30).timeline
        # 1 claim, 1 source, 1 original review, 89 manual revisions
        self.assertEqual(result.total_events, 92)
        self.assertEqual(len(result.events), 30)
        self.assertEqual(result.omitted, 62)
        self.assertTrue(result.partial)

    def test_cli_three_commands_are_read_only_no_provider_or_consent(self):
        before = self._tables()
        ai = Mock(settings=self.settings)
        with redirect_stdout(io.StringIO()) as output, \
                patch("builtins.input") as prompt, \
                patch("satou.cli.search_web") as web:
            handle_command("/research-timeline 3 10", ai)
            handle_command("/research-next-steps 3", ai)
            handle_command("/research-report 3 10", ai)
        text = output.getvalue()
        self.assertIn("Evidence Audit Timeline claim #3", text)
        self.assertIn("Rekomendasi riset untuk claim #3", text)
        self.assertIn("Unified Research Report claim #3", text)
        self.assertEqual(before, self._tables())
        prompt.assert_not_called()
        web.assert_not_called()
        ai.local.chat.assert_not_called()
        ai.cloud.chat.assert_not_called()

    def test_cli_rejects_oversized_id_and_invalid_limits(self):
        ai = Mock(settings=self.settings)
        with redirect_stdout(io.StringIO()) as output, \
                patch("builtins.input") as prompt:
            handle_command("/research-timeline " + "9" * 5000, ai)
            handle_command("/research-timeline 3 31", ai)
            handle_command("/research-report 3 0", ai)
            handle_command("/research-next-steps 3 extra", ai)
        text = output.getvalue()
        self.assertIn("Timeline ditolak", text)
        self.assertIn("Laporan ditolak", text)
        self.assertIn("Rekomendasi ditolak", text)
        prompt.assert_not_called()

    def test_disabled_or_missing_storage_does_not_create_db(self):
        with tempfile.TemporaryDirectory() as folder:
            s = SimpleNamespace(
                knowledge_enabled=True, knowledge_claims_enabled=True,
                data_dir=Path(folder)
            )
            ai = Mock(settings=s)
            with redirect_stdout(io.StringIO()) as output, \
                    patch("builtins.input") as prompt:
                handle_command("/research-report 3", ai)
                handle_command("/research-timeline 3", ai)
                handle_command("/research-next-steps 3", ai)
            self.assertIn("database lokal", output.getvalue())
            self.assertFalse((Path(folder) / "satou_knowledge.db").exists())
            prompt.assert_not_called()

    def test_private_candidate_is_rejected_without_leaking_raw_text(self):
        text = "My password=SECRET should never be included in outputs"
        with self.knowledge._connect() as db:
            db.execute(
                "INSERT INTO knowledge_claims "
                "(claim_key,claim_text,status,extractor_model,created_at) "
                "VALUES(?,?,'candidate',?,1)",
                (hashlib.sha256(text.encode()).hexdigest(), text, MODEL)
            )
            private_id = db.execute(
                "SELECT MAX(id) FROM knowledge_claims"
            ).fetchone()[0]
        ai = Mock(settings=self.settings)
        with redirect_stdout(io.StringIO()) as output:
            handle_command(f"/research-timeline {private_id}", ai)
            handle_command(f"/research-report {private_id}", ai)
            handle_command(f"/research-next-steps {private_id}", ai)
        self.assertNotIn("SECRET", output.getvalue())
        self.assertIn("ditolak", output.getvalue())

    def test_report_does_not_expose_raw_source_or_manual_notes(self):
        sid = self._link(
            "Very Sensitive Raw Source",
            "https://example.org/page?token=HIDDEN-TOKEN",
            WORDS + " an apparently sensitive source string."
        )
        registry = ProvenanceRegistry(self.knowledge)
        registry.commit(
            registry.preview(sid, '{"note":"Example private manual note"}'),
            approved=True
        )
        rendered = "\n".join(format_dossier(
            make_dossier(self.knowledge, 3)
        ))
        for fragment in (
            "Very Sensitive Raw Source", "HIDDEN-TOKEN",
            "Example private manual note", "https://", WORDS
        ):
            self.assertNotIn(fragment, rendered)

    def test_timeline_displays_only_30_newest_and_counts_omissions(self):
        registry = ProvenanceRegistry(self.knowledge)
        for name in ("Studio A", "Studio B", "Studio C"):
            registry.commit(
                registry.preview(3, '{"publisher":"' + name + '"}'),
                approved=True
            )
        output = audit_timeline(
            self.knowledge, assess_claim(self.knowledge, 3), limit=2
        )
        self.assertEqual(len(output.events), 2)
        self.assertEqual(output.total_events, 6)
        self.assertEqual(output.omitted, 4)
        self.assertTrue(output.partial)


if __name__ == "__main__":
    unittest.main()
