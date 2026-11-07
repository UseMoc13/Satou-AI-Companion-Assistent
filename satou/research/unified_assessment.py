"""Satou v5.14 phase 1: conservative unified local evidence assessment.

Read-only consolidation of *claim-linked* evidence, stored URL provenance,
candidate source-dependence edges and human review history. All signals
are diagnostic, NOT proof of truth, falsehood, copying or independence.
No SQLite table is created, no provider/model is contacted and no status
is promoted. This command inspects a bounded snapshot, not a fact check.
"""
from __future__ import annotations

from dataclasses import dataclass

from satou.memory.knowledge import KnowledgeStore
from satou.research.dependency_review import DependencyReviewStore
from satou.research.provenance import (
    MAX_EVIDENCE_AUDIT, ClaimEvidenceAudit, audit_claim_evidence,
)
from satou.research.source_clusters import (
    MAX_CLUSTER_SOURCES, _source_fingerprint, audit_source_clusters,
)

MAX_CLAIM_URLS = 40
MAX_DISPLAY_PAIRS = 12
FLAGS = (
    "needs_more_evidence",
    "possible_source_dependency",
    "human_review_required",
    "audit_partial",
    "independence_unconfirmed",
)


@dataclass(frozen=True)
class PairAssessment:
    source_a: int
    source_b: int
    signals: tuple[str, ...]
    manual_review: str
    review_version: int
    stale_review: bool


@dataclass(frozen=True)
class UnifiedAssessment:
    claim_id: int
    claim_evidence: ClaimEvidenceAudit
    observed_urls: int
    linked_urls_total: int
    urls_in_cluster_window: int
    provenance_current: int
    provenance_stale: int
    relevant_pairs: tuple[PairAssessment, ...]
    historical_pairs_without_signal: int
    flags: tuple[str, ...]
    notes: tuple[str, ...]


def assess_claim(knowledge: KnowledgeStore, claim_id: int,
                 *, now: int | None = None) -> UnifiedAssessment:
    """Evaluate at most five evidence records and forty linked source URLs.

    Privacy and candidate status are validated by audit_claim_evidence.
    The source graph is the newest 20 saved URLs, regardless of claim
    relation. Only direct edges where BOTH endpoints belong to links
    from the given claim can affect this assessment. Other stored URLs
    and unrelated research results never count as claim support.
    """
    evidence = audit_claim_evidence(knowledge, claim_id, now=now)
    evidence_ids = tuple(item.evidence_id for item in evidence.inspected)
    rows = []
    total_urls = 0
    annotations = []

    if evidence_ids:
        placeholders = ",".join("?" for _ in evidence_ids)
        with knowledge._connect() as db:
            # Distinct URL records genuinely linked to the inspected evidence.
            sql = (
                "FROM knowledge_sources s "
                "JOIN knowledge_claim_evidence e ON e.knowledge_id=s.knowledge_id "
                "WHERE e.claim_id=? AND e.id IN ("
                + placeholders + ")"
            )
            args = (claim_id, *evidence_ids)
            total_urls = int(db.execute(
                "SELECT COUNT(DISTINCT s.id) " + sql, args
            ).fetchone()[0])
            rows = db.execute(
                "SELECT DISTINCT s.id,s.knowledge_id,s.url,s.source_title "
                + sql + " ORDER BY s.id DESC LIMIT ?",
                (*args, MAX_CLAIM_URLS)
            ).fetchall()
            table = bool(db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' "
                "AND name='knowledge_source_provenance'"
            ).fetchone())
            if table and rows:
                source_ids = tuple(int(row[0]) for row in rows)
                marks = ",".join("?" for _ in source_ids)
                annotations = db.execute(
                    "SELECT p.source_id,p.source_fingerprint "
                    "FROM knowledge_source_provenance p "
                    "JOIN (SELECT source_id,MAX(version) version "
                    "FROM knowledge_source_provenance "
                    f"WHERE source_id IN ({marks}) GROUP BY source_id) latest "
                    "ON latest.source_id=p.source_id "
                    "AND latest.version=p.version",
                    source_ids
                ).fetchall()

    by_id = {int(row[0]): row for row in rows}
    linked_ids = set(by_id)
    annotations_by_id = {
        int(sid): str(fp) for sid, fp in annotations
    }
    valid_provenance = stale_provenance = 0
    for sid, fingerprint in annotations_by_id.items():
        source_id, knowledge_id, url, title = by_id[sid]
        if fingerprint == _source_fingerprint(
                int(source_id), int(knowledge_id), str(url), str(title)):
            valid_provenance += 1
        else:
            stale_provenance += 1

    # This is a global, bounded graph. Intersect with only URL records that
    # truly belong to the claim; never report unrelated source candidates.
    clusters = audit_source_clusters(knowledge)
    window = {sid for sid, _ in clusters.source_hosts}
    relevant = tuple(
        edge for edge in clusters.edges
        if edge.source_a in linked_ids and edge.source_b in linked_ids
    )
    store = DependencyReviewStore(knowledge)
    pairs = []
    for edge in relevant:
        current, history = store.show(edge.source_a, edge.source_b, limit=1)
        prior = history[0] if history else None
        changed = bool(
            prior and (current is None
                       or prior.pair_fingerprint != current.fingerprint)
        )
        pairs.append(PairAssessment(
            source_a=edge.source_a, source_b=edge.source_b,
            signals=edge.reasons,
            manual_review=prior.decision if prior else "belum_direview",
            review_version=prior.version if prior else 0,
            stale_review=changed,
        ))

    # Historical human decisions can outlive a detector edge. Such
    # decisions must not silently disappear, nor prove independence.
    old_pairs_without_signal = 0
    if linked_ids:
        with knowledge._connect() as db:
            has_history = bool(db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' "
                "AND name='knowledge_source_dependency_reviews'"
            ).fetchone())
            if has_history:
                chosen = tuple(sorted(linked_ids))
                placeholders = ",".join("?" for _ in chosen)
                historical = int(db.execute(
                    "SELECT COUNT(*) FROM (SELECT source_a,source_b "
                    "FROM knowledge_source_dependency_reviews "
                    f"WHERE source_a IN ({placeholders}) "
                    f"AND source_b IN ({placeholders}) "
                    "GROUP BY source_a,source_b)",
                    (*chosen, *chosen)
                ).fetchone()[0])
                old_pairs_without_signal = max(
                    0, historical -
                    sum(bool(p.review_version) for p in pairs)
                )

    reasons: set[str] = set()
    notes: list[str] = []
    if evidence.linked_total < 2 or sum(
            1 for item in evidence.inspected if item.valid_verdicts
            ) < 2:
        reasons.add("needs_more_evidence")
        notes.append(
            "Kurang dari dua evidence tertaut dengan review lokal terkini; "
            "jumlah URL bukan konfirmasi independen."
        )
    if relevant:
        reasons.add("possible_source_dependency")
        notes.append(
            "Ada kandidat hubungan langsung antar URL yang tertaut pada "
            "klaim. Kemiripan teks/metadata bukan bukti saling menyalin."
        )

    scope = sum(bool(item.scope_warnings) for item in evidence.inspected)
    obsolete = evidence.total_stale_reviews
    stale_pairs = sum(1 for pair in pairs if pair.stale_review)
    flagged_manual = any(
        pair.manual_review in ("possible_dependency", "insufficient_evidence")
        and not pair.stale_review for pair in pairs
    )
    if (scope or obsolete or stale_provenance or stale_pairs
            or old_pairs_without_signal or flagged_manual
            or evidence.potential_label_conflict
            or evidence.reviewer_disagreement):
        reasons.add("human_review_required")
        notes.append(
            "Ada peringatan scope, fingerprint lama, perbedaan label lokal, "
            "atau keputusan manusia yang perlu ditinjau; bukan kontradiksi faktual."
        )
    incomplete = (
        evidence.linked_total > MAX_EVIDENCE_AUDIT
        or total_urls > MAX_CLAIM_URLS
        or bool(linked_ids - window)
    )
    if old_pairs_without_signal:
        notes.append(
            "Ada review historis pada pasangan URL tertaut yang edge-nya "
            "tidak muncul lagi pada jendela ini; tinjau riwayat manual."
        )
    if incomplete:
        reasons.add("audit_partial")
        notes.append(
            "Audit parsial: bukti/URL dibatasi atau sebagian URL tertaut "
            "di luar jendela 20 sumber terbaru. Tidak bisa menyimpulkan "
            "tiadanya dependensi."
        )
    if not relevant:
        reasons.add("independence_unconfirmed")
        notes.append(
            "Tidak ada edge langsung yang ditemukan di jendela ini; "
            "ini TIDAK membuktikan sumber-sumber independen."
        )

    return UnifiedAssessment(
        claim_id=claim_id,
        claim_evidence=evidence,
        observed_urls=len(rows), linked_urls_total=total_urls,
        urls_in_cluster_window=len(linked_ids & window),
        provenance_current=valid_provenance,
        provenance_stale=stale_provenance,
        relevant_pairs=tuple(pairs),
        historical_pairs_without_signal=old_pairs_without_signal,
        flags=tuple(flag for flag in FLAGS if flag in reasons),
        notes=tuple(notes),
    )


def format_assessment(result: UnifiedAssessment) -> list[str]:
    """Only fixed labels and IDs; never render claims, raw snippets or URLs."""
    evidence = result.claim_evidence
    lines = [
        f"[Satou] Unified Evidence Assessment claim #{result.claim_id} "
        "(LOKAL, BUKAN fact check):",
        f"  Evidence tertaut: {evidence.linked_total} "
        f"| diperiksa: {len(evidence.inspected)} (maks. {MAX_EVIDENCE_AUDIT})",
        f"  URL terkait evidence yang diperiksa: {result.linked_urls_total} "
        f"| dibaca: {result.observed_urls} (maks. {MAX_CLAIM_URLS}) "
        f"| dalam jendela klaster: {result.urls_in_cluster_window}",
        f"  Provenance manual_unverified: {result.provenance_current} terkini "
        f"| {result.provenance_stale} tidak sesuai fingerprint",
        f"  Pasangan indikasi langsung pada klaim: {len(result.relevant_pairs)}",
        f"  Riwayat review pasangan tanpa edge saat ini: "
        f"{result.historical_pairs_without_signal}",
        "  Assessment flags: " + ", ".join(result.flags),
    ]
    for item in evidence.inspected:
        verdict = (",".join(item.valid_verdicts) if item.valid_verdicts
                   else "belum_dinilai")
        scope = (",".join(item.scope_warnings) if item.scope_warnings
                 else "none")
        lines.append(
            f"  Evidence #{item.evidence_id}: review={verdict} "
            f"| scope={scope} | stale_review={item.stale_review_count} "
            f"| url_tertaut={item.source_links}"
        )
    for pair in result.relevant_pairs[:MAX_DISPLAY_PAIRS]:
        status = ("stale" if pair.stale_review
                  else "current" if pair.review_version else "unreviewed")
        lines.append(
            f"  Pair #{pair.source_a}/#{pair.source_b}: "
            f"signal={','.join(pair.signals)} | "
            f"manual={pair.manual_review} (v{pair.review_version},{status})"
        )
    if len(result.relevant_pairs) > MAX_DISPLAY_PAIRS:
        lines.append(
            f"  +{len(result.relevant_pairs)-MAX_DISPLAY_PAIRS} pasangan lain "
            "tidak ditampilkan; jalankan /dependency-review-list 20."
        )
    for note in result.notes:
        lines.append("  Catatan: " + note)
    lines.extend([
        "  Tidak ada metadata penerbit/penulis/tanggal publikasi yang "
        "diverifikasi dari catatan manual.",
        "  Label entails/contradicts hanya review lokal, bukan fakta.",
        "  Review rejected_hypothesis TIDAK membuktikan independensi "
        "atau otomatis menghapus kandidat edge.",
        "  Baca-saja; tidak menyunting knowledge/claims/review/provenance, "
        "tanpa pencarian web atau panggilan model.",
    ])
    return lines
