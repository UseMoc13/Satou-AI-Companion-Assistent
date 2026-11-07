"""v5.14 phase 2 — local evidence timeline and deterministic research advice.

All queries are scoped to *actual claim-linked* evidence IDs and saved
source URL IDs, after the existing public candidate-claim privacy gate.
No user-controlled SQL table names or event text. No external providers,
new schemas, writes, scheduled research or fact promotion.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from satou.memory.evidence_review import _evidence_key
from satou.memory.knowledge import KnowledgeStore
from satou.research.dependency_review import DependencyReviewStore
from satou.research.source_clusters import _source_fingerprint
from satou.research.unified_assessment import (
    MAX_CLAIM_URLS, UnifiedAssessment, assess_claim, format_assessment,
)

MAX_EVENTS = 30
MAX_PER_CATEGORY = 80
_VERDICTS = frozenset(("entails", "contradicts", "insufficient"))
_DECISIONS = frozenset((
    "possible_dependency", "insufficient_evidence", "rejected_hypothesis"
))
_RELATIONS = frozenset((
    "unknown", "possible_original", "possible_reprint", "possible_citation"
))
_KIND_SORT = {
    "claim_recorded": 0, "source_first_seen": 1,
    "evidence_review": 2, "provenance_annotation": 3,
    "dependency_review": 4,
}


@dataclass(frozen=True)
class TimelineEvent:
    timestamp: int
    kind: str
    item_a: int
    item_b: int
    version: int
    detail: str
    current: str


@dataclass(frozen=True)
class EvidenceTimeline:
    claim_id: int
    events: tuple[TimelineEvent, ...]
    total_events: int
    omitted: int
    url_count: int
    linked_evidence_count: int
    partial: bool


@dataclass(frozen=True)
class ResearchAdvice:
    code: str
    text: str
    command: str | None = None


@dataclass(frozen=True)
class ResearchDossier:
    assessment: UnifiedAssessment
    timeline: EvidenceTimeline
    recommendations: tuple[ResearchAdvice, ...]


def _has_table(db, name: str) -> bool:
    # This helper only ever receives hard-coded names from this module.
    return bool(db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (name,)
    ).fetchone())


def _marks(count: int) -> str:
    return ",".join("?" for _ in range(count))


def _label(raw, allowed: frozenset[str]) -> str:
    text = str(raw)
    return text if text in allowed else "unknown"


def _date(stamp: int) -> str:
    if not 0 < stamp < 4102444800:
        return "waktu_tidak_diketahui"
    return datetime.fromtimestamp(
        stamp, timezone.utc
    ).strftime("%Y-%m-%d %H:%M UTC")


def audit_timeline(knowledge: KnowledgeStore,
                   assessment: UnifiedAssessment, *,
                   limit: int = 20) -> EvidenceTimeline:
    """Read the most recent source/review events with hard per-kind limits.

    Assessed evidence scope: 5 claim-linked evidence items. Associated URL
    scope: 40 most recent saved URL records. A separate, older review
    belonging to *unlinked* sources cannot leak into this timeline.
    """
    if type(limit) is not int or not 1 <= limit <= MAX_EVENTS:
        raise ValueError("Batas timeline harus 1-30")
    claim_id = assessment.claim_id
    evidence_ids = tuple(
        item.evidence_id for item in assessment.claim_evidence.inspected
    )
    events: list[TimelineEvent] = []
    recorded_count = 0
    url_count = 0
    with knowledge._connect() as db:
        claim = db.execute(
            "SELECT created_at FROM knowledge_claims "
            "WHERE id=? AND status='candidate'", (claim_id,)
        ).fetchone()
        if claim is None:
            raise ValueError("Klaim tidak tersedia lagi")
        events.append(TimelineEvent(
            int(claim[0]), "claim_recorded", claim_id, 0, 0,
            "candidate_recorded_local", "recorded"
        ))
        recorded_count += 1

        linked_sources = []
        expected_fingerprints = {}
        if evidence_ids:
            placeholders = _marks(len(evidence_ids))
            ev_rows = db.execute(
                "SELECT e.id,c.claim_text,k.title,k.excerpt,e.quote "
                "FROM knowledge_claim_evidence e "
                "JOIN knowledge_claims c ON c.id=e.claim_id "
                "JOIN knowledge_items k ON k.id=e.knowledge_id "
                f"WHERE e.claim_id=? AND e.id IN ({placeholders})",
                (claim_id, *evidence_ids)
            ).fetchall()
            expected_fingerprints = {
                int(eid): _evidence_key(str(claim_text), str(title),
                                        str(excerpt), str(quote))
                for eid, claim_text, title, excerpt, quote in ev_rows
            }
            # Scope exactly matches phase 1: latest 40 distinct URL records
            # associated with inspected evidence IDs; no FTS candidates.
            linked_sources = db.execute(
                "SELECT DISTINCT s.id,s.knowledge_id,s.url,"
                "s.source_title,s.first_seen_at "
                "FROM knowledge_sources s "
                "JOIN knowledge_claim_evidence e ON e.knowledge_id=s.knowledge_id "
                "WHERE e.claim_id=? "
                f"AND e.id IN ({placeholders}) "
                "ORDER BY s.id DESC LIMIT ?",
                (claim_id, *evidence_ids, MAX_CLAIM_URLS)
            ).fetchall()
            sources = {int(row[0]): row for row in linked_sources}
            source_ids = tuple(sources)
            url_count = len(source_ids)
            for sid, _kid, _url, _title, first_seen in linked_sources:
                events.append(TimelineEvent(
                    int(first_seen), "source_first_seen", int(sid), 0, 0,
                    "saved_first_seen_not_publication", "observed"
                ))
            recorded_count += len(linked_sources)

            if _has_table(db, "knowledge_evidence_reviews"):
                count = int(db.execute(
                    "SELECT COUNT(*) FROM knowledge_evidence_reviews "
                    f"WHERE claim_id=? AND claim_evidence_id IN ({placeholders})",
                    (claim_id, *evidence_ids)
                ).fetchone()[0])
                recorded_count += count
                reviewed = db.execute(
                    "SELECT claim_evidence_id,evidence_fingerprint,"
                    "verdict,reviewed_at "
                    "FROM knowledge_evidence_reviews "
                    f"WHERE claim_id=? AND claim_evidence_id IN ({placeholders}) "
                    "ORDER BY reviewed_at DESC,id DESC LIMIT ?",
                    (claim_id, *evidence_ids, MAX_PER_CATEGORY)
                ).fetchall()
                for eid, fp, verdict, stamp in reviewed:
                    events.append(TimelineEvent(
                        int(stamp), "evidence_review", int(eid), 0, 0,
                        _label(verdict, _VERDICTS),
                        ("current" if str(fp) == expected_fingerprints.get(int(eid))
                         else "stale")
                    ))

            if source_ids and _has_table(db, "knowledge_source_provenance"):
                source_marks = _marks(len(source_ids))
                count = int(db.execute(
                    "SELECT COUNT(*) FROM knowledge_source_provenance "
                    f"WHERE source_id IN ({source_marks})", source_ids
                ).fetchone()[0])
                recorded_count += count
                latest_provenance = dict(db.execute(
                    "SELECT source_id,MAX(version) "
                    "FROM knowledge_source_provenance "
                    f"WHERE source_id IN ({source_marks}) "
                    "GROUP BY source_id", source_ids
                ).fetchall())
                annotations = db.execute(
                    "SELECT source_id,version,relationship,"
                    "source_fingerprint,recorded_at "
                    "FROM knowledge_source_provenance "
                    f"WHERE source_id IN ({source_marks}) "
                    "ORDER BY recorded_at DESC,id DESC LIMIT ?",
                    (*source_ids, MAX_PER_CATEGORY)
                ).fetchall()
                for sid, version, relation, fingerprint, stamp in annotations:
                    source = sources[int(sid)]
                    live = _source_fingerprint(
                        int(source[0]), int(source[1]),
                        str(source[2]), str(source[3])
                    )
                    events.append(TimelineEvent(
                        int(stamp), "provenance_annotation", int(sid), 0,
                        int(version), _label(relation, _RELATIONS),
                        ("stale" if fingerprint != live else
                         "current" if int(version) == int(latest_provenance[int(sid)])
                         else "superseded")
                    ))

            if source_ids and _has_table(
                    db, "knowledge_source_dependency_reviews"):
                source_marks = _marks(len(source_ids))
                count = int(db.execute(
                    "SELECT COUNT(*) FROM knowledge_source_dependency_reviews "
                    f"WHERE source_a IN ({source_marks}) "
                    f"AND source_b IN ({source_marks})",
                    (*source_ids, *source_ids)
                ).fetchone()[0])
                recorded_count += count
                latest_dependency = {
                    (int(a), int(b)): int(v)
                    for a, b, v in db.execute(
                        "SELECT source_a,source_b,MAX(version) "
                        "FROM knowledge_source_dependency_reviews "
                        f"WHERE source_a IN ({source_marks}) "
                        f"AND source_b IN ({source_marks}) "
                        "GROUP BY source_a,source_b",
                        (*source_ids, *source_ids)
                    ).fetchall()
                }
                decisions = db.execute(
                    "SELECT source_a,source_b,version,decision,"
                    "pair_fingerprint,reviewed_at "
                    "FROM knowledge_source_dependency_reviews "
                    f"WHERE source_a IN ({source_marks}) "
                    f"AND source_b IN ({source_marks}) "
                    "ORDER BY reviewed_at DESC,id DESC LIMIT ?",
                    (*source_ids, *source_ids, MAX_PER_CATEGORY)
                ).fetchall()
                pair_store = DependencyReviewStore(knowledge)
                # Only distinct pairs that appear in the bounded row set.
                seen_pairs = {
                    (int(a), int(b)) for a, b, *_ in decisions
                }
                # ReviewStore.show compares latest actual graph signals;
                # missing edge gives current=None (old review is stale).
                live_pairs = {
                    (a, b): pair_store.show(a, b, limit=1)[0]
                    for a, b in seen_pairs
                }
                for a, b, version, decision, fp, stamp in decisions:
                    current = live_pairs[int(a), int(b)]
                    events.append(TimelineEvent(
                        int(stamp), "dependency_review", int(a), int(b),
                        int(version), _label(decision, _DECISIONS),
                        ("stale_or_outside_window" if
                         current is None or current.fingerprint != str(fp)
                         else "current" if int(version) ==
                         latest_dependency[int(a), int(b)] else "superseded")
                    ))

    events.sort(key=lambda e: (
        -e.timestamp, _KIND_SORT[e.kind], e.item_a, e.item_b, -e.version
    ))
    displayed = tuple(events[:limit])
    omitted = max(0, recorded_count - len(displayed))
    return EvidenceTimeline(
        claim_id=claim_id, events=displayed,
        total_events=recorded_count, omitted=omitted,
        url_count=url_count,
        linked_evidence_count=len(evidence_ids),
        partial=bool(assessment.flags and "audit_partial" in assessment.flags)
        or recorded_count > len(displayed),
    )


def recommend_next_steps(assessment: UnifiedAssessment) -> tuple[ResearchAdvice, ...]:
    """Deterministic suggestions ONLY. Never call the suggested commands."""
    cid = assessment.claim_id
    flags = set(assessment.flags)
    actions: list[ResearchAdvice] = []
    if "human_review_required" in flags:
        actions.append(ResearchAdvice(
            "review_uncertainties",
            "Periksa scope, perubahan fingerprint, serta konflik label "
            "lokal sebelum menarik kesimpulan.",
            f"/research-evidence-audit {cid}",
        ))
    if "possible_source_dependency" in flags:
        pair = next(iter(assessment.relevant_pairs), None)
        actions.append(ResearchAdvice(
            "inspect_dependency",
            "Tinjau hubungan kandidat secara manual; kemiripan redaksi "
            "tidak membuktikan hubungan penerbit.",
            (f"/dependency-review-show {pair.source_a} {pair.source_b}"
             if pair else "/dependency-review-list 20"),
        ))
    if "needs_more_evidence" in flags:
        actions.append(ResearchAdvice(
            "seek_distinct_evidence",
            "Cari bukti primer lain dengan pemeriksaan manual. "
            "Jangan menghitung banyak URL atau label entails "
            "sebagai konfirmasi independen.",
            f"/research-evidence-audit {cid}",
        ))
    if "audit_partial" in flags:
        actions.append(ResearchAdvice(
            "inspect_coverage",
            "Audit hanya mencakup sebagian record. Tinjau keterbatasan "
            "sebelum membandingkan kelengkapan bukti.",
            f"/research-assessment {cid}",
        ))
    if "independence_unconfirmed" in flags:
        actions.append(ResearchAdvice(
            "avoid_independence_claim",
            "Tidak ditemukan edge bukan bukti independensi; jangan "
            "mempromosikan status klaim secara otomatis.",
        ))
    return tuple(actions)


def make_dossier(knowledge: KnowledgeStore, claim_id: int,
                 *, limit: int = 15) -> ResearchDossier:
    """One foreground call, no writes, web searches or background jobs."""
    assessment = assess_claim(knowledge, claim_id)
    timeline = audit_timeline(knowledge, assessment, limit=limit)
    return ResearchDossier(
        assessment=assessment, timeline=timeline,
        recommendations=recommend_next_steps(assessment),
    )


def format_timeline(timeline: EvidenceTimeline) -> list[str]:
    lines = [
        f"[Satou] Evidence Audit Timeline claim #{timeline.claim_id} "
        "(lokal; waktu pencatatan, BUKAN tanggal kejadian faktual):",
        f"  Event historis yang diketahui: {timeline.total_events} "
        f"| ditampilkan: {len(timeline.events)} "
        f"| tidak ditampilkan: {timeline.omitted}",
    ]
    for event in timeline.events:
        ref = (
            f"#{event.item_a}/#{event.item_b}" if event.item_b
            else f"#{event.item_a}"
        )
        version = f" v{event.version}" if event.version else ""
        lines.append(
            f"  {_date(event.timestamp)} | {event.kind} {ref}{version} "
            f"| {event.detail} | {event.current}"
        )
    if timeline.partial:
        lines.append(
            "  CAKUPAN TERBATAS: timeline bukan sejarah lengkap dari "
            "semua bukti atau semua URL."
        )
    lines.extend([
        "  first_seen adalah saat sumber tersimpan lokal, bukan saat diterbitkan.",
        "  Review/anotasi manual tidak memverifikasi fakta atau independensi.",
        "  Tidak ada data diubah, tanpa izin jaringan atau model.",
    ])
    return lines


def format_next_steps(assessment: UnifiedAssessment) -> list[str]:
    steps = recommend_next_steps(assessment)
    lines = [
        f"[Satou] Rekomendasi riset untuk claim #{assessment.claim_id} "
        "(baca-saja, tidak mengeksekusi langkah):"
    ]
    for i, step in enumerate(steps, 1):
        lines.append(f"  {i}. {step.code}: {step.text}")
        if step.command:
            lines.append(f"      Perintah lokal opsional: {step.command}")
    if not steps:
        lines.append(
            "  Tidak ada peringatan dari aturan saat ini; "
            "bukan berarti klaim terverifikasi."
        )
    lines.append(
        "  Rekomendasi tidak membuat research job, tidak memanggil "
        "Tavily/SerpApi/Ollama/Gemini, dan tidak mengubah status klaim."
    )
    return lines


def format_dossier(dossier: ResearchDossier) -> list[str]:
    lines = [
        f"[Satou] Unified Research Report claim #{dossier.assessment.claim_id} "
        "(LOKAL; BUKAN verifikasi fakta)",
        "  -- Audit bukti terpadu --",
    ]
    lines.extend(format_assessment(dossier.assessment))
    lines.append("  -- Kronologi penyimpanan dan review --")
    lines.extend(format_timeline(dossier.timeline))
    lines.append("  -- Rekomendasi manusia --")
    lines.extend(format_next_steps(dossier.assessment))
    lines.append(
        "  Laporan ini hanya mencatat penilaian dan metadata yang tersedia; "
        "tidak membuat kesimpulan faktual baru."
    )
    return lines
