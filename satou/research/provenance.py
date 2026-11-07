"""v5.13 phase 1: offline claim-linked evidence provenance and review diagnostics.

Bounded, read-only evaluation. Nothing in this module is fact verification:
review labels come from local models/rules; linked URLs can share an origin.
Publication date, publisher ownership and author cannot be inferred from
first_seen_at, source_title, or the hostname.
"""
from __future__ import annotations

import re
import sqlite3
import time
from datetime import datetime, timezone
from dataclasses import dataclass
from urllib.parse import urlsplit

from satou.memory.evidence_review import _evidence_key
from satou.memory.knowledge import KnowledgeStore
from satou.research.public_query import public_query_from_claim
from satou.research.source_quality import audit_source_texts
from satou.tools.web_search import SearchResult

MAX_EVIDENCE_AUDIT = 5
_YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
_PLATFORM = (
    ("windows", re.compile(r"\bwindows\b", re.I)),
    ("nintendo switch", re.compile(r"\bnintendo\s+switch\b", re.I)),
    ("playstation", re.compile(r"\b(?:playstation|ps[345])\b", re.I)),
    ("xbox", re.compile(r"\bxbox\b", re.I)),
    ("android", re.compile(r"\bandroid\b", re.I)),
    ("ios", re.compile(r"\bios\b", re.I)),
)


@dataclass(frozen=True)
class LinkedEvidence:
    evidence_id: int
    knowledge_id: int
    source_id: int
    title: str
    hostname: str
    source_links: int
    first_seen_at: int
    fresh: bool
    valid_verdicts: tuple[str, ...]
    stale_review_count: int
    scope_warnings: tuple[str, ...]


@dataclass(frozen=True)
class ClaimEvidenceAudit:
    claim_id: int
    linked_total: int
    inspected: tuple[LinkedEvidence, ...]
    shared_wording_groups: tuple[tuple[int, ...], ...]
    same_hostname_groups: tuple[tuple[int, ...], ...]
    potential_label_conflict: bool
    reviewer_disagreement: bool
    total_stale_reviews: int
    # Site URLs are stored evidence pointers, NOT independent corroboration.


def _scope_warnings(claim: str, snippet: str) -> tuple[str, ...]:
    """Report missing explicit anchors, not inferred contradictions."""
    year_claim = set(_YEAR.findall(claim))
    year_source = set(_YEAR.findall(snippet))
    missing_years = sorted(year_claim - year_source)
    warnings: list[str] = []
    if missing_years:
        warnings.append("year_not_anchored")
    claim_platforms = {k for k, pattern in _PLATFORM if pattern.search(claim)}
    source_platforms = {k for k, pattern in _PLATFORM if pattern.search(snippet)}
    if claim_platforms - source_platforms:
        warnings.append("platform_not_anchored")
    return tuple(warnings)


def audit_claim_evidence(knowledge: KnowledgeStore, claim_id: int,
                         *, now: int | None = None) -> ClaimEvidenceAudit:
    """Inspect claim-linked source records and current-fingerprint reviews.

    Capped at 5 links. Older reviews are reported as stale, never trusted as
    current evidence. No external requests, model calls or database writes.
    """
    if type(claim_id) is not int or claim_id < 1:
        raise ValueError("ID klaim tidak valid")
    stamp = int(time.time()) if now is None else int(now)
    with knowledge._connect() as db:
        found = db.execute(
            "SELECT claim_text,status FROM knowledge_claims WHERE id=?",
            (claim_id,)
        ).fetchone()
        if found is None or found[1] != "candidate":
            raise ValueError("Hanya klaim kandidat publik yang bisa diaudit")
        claim = str(found[0])
        # Enforce same conservative privacy rules as web research.
        public_query_from_claim(claim)
        total = int(db.execute(
            "SELECT COUNT(*) FROM knowledge_claim_evidence WHERE claim_id=?",
            (claim_id,)
        ).fetchone()[0])
        entries = db.execute(
            "SELECT e.id,e.knowledge_id,k.title,k.excerpt,e.quote,k.fresh_until,"
            "COALESCE((SELECT s.url FROM knowledge_sources s "
            "WHERE s.knowledge_id=k.id ORDER BY s.id LIMIT 1),''),"
            "COALESCE((SELECT s.id FROM knowledge_sources s "
            "WHERE s.knowledge_id=k.id ORDER BY s.id LIMIT 1),0),"
            "COALESCE((SELECT s.first_seen_at FROM knowledge_sources s "
            "WHERE s.knowledge_id=k.id ORDER BY s.id LIMIT 1),0),"
            "(SELECT COUNT(*) FROM knowledge_sources s "
            "WHERE s.knowledge_id=k.id) "
            "FROM knowledge_claim_evidence e "
            "JOIN knowledge_items k ON k.id=e.knowledge_id "
            "WHERE e.claim_id=? ORDER BY e.id LIMIT ?",
            (claim_id, MAX_EVIDENCE_AUDIT)
        ).fetchall()
        ids = tuple(int(row[0]) for row in entries)
        # No dynamic SQL with user input: fixed placeholder count, bounded.
        has_reviews = bool(db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' "
            "AND name='knowledge_evidence_reviews'"
        ).fetchone())
        if ids and has_reviews:
            placeholders = ",".join("?" for _ in ids)
            reviews = db.execute(
                "SELECT claim_evidence_id,evidence_fingerprint,verdict "
                "FROM knowledge_evidence_reviews "
                f"WHERE claim_id=? AND claim_evidence_id IN ({placeholders})",
                (claim_id, *ids)
            ).fetchall()
        else:
            reviews = []

    indexed_reviews: dict[int, list[tuple[str, str]]] = {}
    for evidence_id, fingerprint, verdict in reviews:
        indexed_reviews.setdefault(int(evidence_id), []).append(
            (str(fingerprint), str(verdict))
        )

    linked: list[LinkedEvidence] = []
    snippet_results: list[SearchResult] = []
    for evidence_id, knowledge_id, title, excerpt, quote, fresh_until, \
            url, source_id, first_seen, source_links in entries:
        eid = int(evidence_id)
        fingerprint = _evidence_key(claim, str(title), str(excerpt), str(quote))
        all_reviews = indexed_reviews.get(eid, [])
        valid = tuple(sorted({
            verdict for fp, verdict in all_reviews if fp == fingerprint
        }))
        stale = sum(1 for fp, _ in all_reviews if fp != fingerprint)
        linked.append(LinkedEvidence(
            evidence_id=eid, knowledge_id=int(knowledge_id),
            source_id=int(source_id), title=str(title)[:100],
            hostname=(urlsplit(str(url)).hostname or "tidak_tersedia").casefold(),
            source_links=int(source_links),
            first_seen_at=int(first_seen),
            fresh=int(fresh_until) > stamp,
            valid_verdicts=valid,
            stale_review_count=stale,
            scope_warnings=_scope_warnings(
                claim, str(quote) + " " + str(excerpt)
            ),
        ))
        snippet_results.append(SearchResult(str(title), str(url), str(excerpt)))

    overlap = audit_source_texts(snippet_results)
    # Two DIFFERENT linked evidence items with opposing labels are flagged,
    # but neither review nor snippet is treated as established fact.
    entail_ids = {
        item.evidence_id for item in linked if "entails" in item.valid_verdicts
    }
    contradict_ids = {
        item.evidence_id for item in linked if "contradicts" in item.valid_verdicts
    }
    cross_evidence = any(
        a != b for a in entail_ids for b in contradict_ids
    )
    mixed_review = any(
        "entails" in item.valid_verdicts
        and "contradicts" in item.valid_verdicts
        for item in linked
    )
    return ClaimEvidenceAudit(
        claim_id=claim_id,
        linked_total=total,
        inspected=tuple(linked),
        shared_wording_groups=overlap.shared_wording_groups,
        same_hostname_groups=overlap.shared_host_groups,
        potential_label_conflict=cross_evidence,
        reviewer_disagreement=mixed_review,
        total_stale_reviews=sum(x.stale_review_count for x in linked),
    )


def format_claim_evidence_audit(result: ClaimEvidenceAudit) -> list[str]:
    """Bounded, non-promotional Indonesian console output."""
    count = len(result.inspected)
    lines = [
        f"[Satou] Audit bukti-tertaut untuk claim #{result.claim_id} "
        "(lokal; BUKAN fact check):",
        f"  Bukti tertaut: {result.linked_total} | diperiksa: {count} "
        f"(maks. {MAX_EVIDENCE_AUDIT}).",
        "  Metadata asli yang tersedia: hostname, judul, waktu pertama "
        "disimpan. Penulis, tanggal publikasi, dan asal kutipan: TIDAK DIKETAHUI.",
    ]
    for i, source in enumerate(result.inspected, 1):
        review = ",".join(source.valid_verdicts) if source.valid_verdicts else "belum_ada"
        issues = ",".join(source.scope_warnings) if source.scope_warnings else "-"
        first_seen = (
            datetime.fromtimestamp(
                source.first_seen_at, timezone.utc
            ).strftime("%Y-%m-%d")
            if 0 < source.first_seen_at < 4102444800 else "tidak_tersedia"
        )
        lines.append(
            f"  [{i}] evidence #{source.evidence_id} "
            f"| source_id={source.source_id} | {source.hostname} "
            f"| first_seen_utc={first_seen} | "
            f"review={review} | scope={issues} "
            f"| url_tertaut={source.source_links} | "
            f"{'fresh' if source.fresh else 'stale'}"
        )
        if source.stale_review_count:
            lines.append(
                f"      Peringatan: {source.stale_review_count} review "
                "tidak sesuai fingerprint bukti terkini."
            )
    for label, groups in (
        ("Kemungkinan teks berulang", result.shared_wording_groups),
        ("Hostname sama", result.same_hostname_groups),
    ):
        if groups:
            for group in groups:
                lines.append(f"  {label}: " + ", ".join(f"[{i}]" for i in group))
        else:
            lines.append(f"  {label}: tidak terdeteksi pada sampel.")
    if result.potential_label_conflict:
        lines.append(
            "  PERINGATAN: review berbeda menilai bukti yang berbeda "
            "sebagai entails vs contradicts. Periksa manual; belum berarti "
            "terjadi kontradiksi faktual."
        )
    if result.reviewer_disagreement:
        lines.append(
            "  PERINGATAN: penilaian berbeda atas bukti yang sama; "
            "butuh pemeriksaan manusia."
        )
    if result.total_stale_reviews:
        lines.append(
            f"  Review kedaluwarsa terhadap fingerprint: "
            f"{result.total_stale_reviews} (tidak dipakai dalam penilaian)."
        )
    lines.extend([
        "  source_id adalah URL pertama untuk evidence itu; jika url_tertaut"
        " >1, periksa /provenance-list untuk ID URL lainnya.",
        "  Jumlah situs/tautan bukan hitungan bukti independen.",
        "  Label entails/contradicts hanya hasil penilai lokal, bukan kebenaran.",
        "  Kekurangan scope adalah sinyal tidak adanya anchor, bukan bukti salah.",
        "  Audit baca-saja; tidak mempromosikan claim.status atau menyunting review.",
    ])
    return lines
