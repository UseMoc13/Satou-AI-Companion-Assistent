"""Local-only research queue, quality and read-only source diagnostics.

The v5.12 foreground web runner lives in a separate module; no HTTP or
cloud providers are imported here.
"""
from __future__ import annotations

import sqlite3
import hashlib
from pathlib import Path

from satou.memory.knowledge import KnowledgeStore
from satou.memory.review_quality import ReviewQualityStore, POLICY_VERSION
from satou.research.queue import ResearchQueueStore
from satou.research.public_query import public_query_from_claim
from satou.research.source_quality import format_source_audit
from satou.research.provenance import audit_claim_evidence, format_claim_evidence_audit
from satou.research.unified_assessment import assess_claim, format_assessment
from satou.research.audit_timeline import (audit_timeline, format_timeline, format_next_steps, format_dossier, make_dossier)
from satou.tools.web_search import SearchResult


def _quality(settings):
    if not (getattr(settings, "knowledge_enabled", False)
            and getattr(settings, "knowledge_claims_enabled", False)
            and getattr(settings, "knowledge_review_enabled", False)):
        return None
    data_dir = getattr(settings, "data_dir", None)
    return ReviewQualityStore(KnowledgeStore(Path(data_dir))) if data_dir is not None else None


def quality_scan(settings, *, limit: int = 20) -> list[str]:
    """Manual additive policy audit; original review records are immutable."""
    try:
        store = _quality(settings)
        if store is None:
            return ["[Satou] Aktifkan Knowledge, Atomic Claims, dan Evidence Review."]
        result = store.scan(limit=limit)
        return [
            f"[Satou] Quality scan lokal ({POLICY_VERSION}):",
            f"  Dipindai: {result['scanned']} | catatan kebijakan baru: "
            f"{result['new']} | sudah tercatat: {result['unchanged']}",
            "  Hanya metadata audit; semua review dan claim.status lama tetap.",
            "  Jalankan /knowledge-quality-audit 20 untuk melihat peringatan.",
        ]
    except (sqlite3.Error, ValueError, OSError, TypeError):
        return ["[Satou] Quality scan gagal. Gunakan jumlah 1-20."]


def quality_audit(settings, *, limit: int = 20) -> list[str]:
    try:
        store = _quality(settings)
        if store is None:
            return ["[Satou] Quality audit belum aktif; perlu Evidence Review."]
        rows = store.list_quality(limit=limit)
        if not rows:
            return ["[Satou] Belum ada quality scan. Jalankan /knowledge-quality-scan 20."]
        lines = [f"[Satou] Audit kualitas kebijakan {POLICY_VERSION} (BUKAN fact check):"]
        for row in rows:
            lines.append(
                f"  Review #{row.review_id} | claim #{row.claim_id} | "
                f"{row.original_verdict}/{row.original_reason} "
                f"=> {row.code}"
            )
        lines.append(
            "  no_obvious_issue BUKAN bukti kebenaran. Hasil audit hanya peringatan."
        )
        return lines
    except (sqlite3.Error, ValueError, OSError, TypeError):
        return ["[Satou] Quality audit gagal. Gunakan jumlah 1-20."]


def _queue(settings):
    if not (getattr(settings, "research_mode", "off") == "hybrid"
            and getattr(settings, "research_local_queue", False)
            and getattr(settings, "knowledge_enabled", False)
            and getattr(settings, "knowledge_claims_enabled", False)):
        return None
    directory = getattr(settings, "data_dir", None)
    return ResearchQueueStore(KnowledgeStore(Path(directory))) if directory is not None else None


def research_status(settings) -> list[str]:
    try:
        queue = _queue(settings)
        if queue is None:
            return [
                "[Satou] Hybrid Research Queue belum aktif.",
                "Set SATOU_RESEARCH_MODE=hybrid dan "
                "SATOU_RESEARCH_LOCAL_QUEUE=true beserta Knowledge/Claims."
            ]
        counts = queue.stats()
        return [
            "[Satou] Research Queue LOKAL (tidak mencari web):",
            f"  Menunggu cek lokal: {counts['queued_local']} | "
            f"menunggu izin web: {counts['needs_web_permission']} | "
            f"tinjauan manusia: {counts['needs_human_review']}",
            f"  Dibatalkan: {counts['cancelled']} | "
            f"selesai: {counts['completed']}",
            ("  Riset web manual tersedia via /research-run JOB_ID (izin YA)."
             if (getattr(settings, "research_web_mode", "off") == "manual"
                 and getattr(settings, "web_search_mode", "off") == "manual")
             else "  Riset web antrean nonaktif; kedua mode web harus manual."),
            "  Antrean tidak pernah memberi izin internet otomatis.",
        ]
    except (sqlite3.Error, ValueError, OSError, TypeError):
        return ["[Satou] Statistik Research Queue gagal dibaca."]


def research_list(settings, *, limit: int = 20) -> list[str]:
    try:
        queue = _queue(settings)
        if queue is None:
            return ["[Satou] Research Queue belum diaktifkan."]
        jobs = queue.list_jobs(limit)
        lines = ["[Satou] Antrean riset lokal (tanpa kueri web):"]
        for job in jobs:
            lines.append(
                f"  Job #{job.id} | claim #{job.claim_id} | "
                f"{job.gap_code} | {job.state} | prioritas {job.priority}"
            )
        if not jobs:
            lines.append("  Belum ada job. Coba /research-plan ID_KLAIM.")
        return lines
    except (sqlite3.Error, ValueError, OSError, TypeError):
        return ["[Satou] Daftar job gagal. Batas 1-20."]


def research_plan(settings, claim_id: int) -> list[str]:
    try:
        queue = _queue(settings)
        if queue is None:
            return ["[Satou] Research Queue belum diaktifkan."]
        plan = queue.plan(claim_id)
        lines = [
            f"[Satou] Research plan lokal untuk claim #{plan['claim_id']}:",
            f"  Alasan: {plan['gap_code']}",
            f"  Referensi lokal relevan: {plan['local_sources']}",
        ]
        for title in plan["titles"]:
            lines.append(f"  - {title[:100]}")
        lines.extend([
            "  Sumber lokal belum cukup untuk menyatakan kebenaran klaim.",
            ("  Perlu tinjauan manusia sebelum riset web."
             if plan["human_review_required"] else
             "  Penelitian web baru perlu perintah dan persetujuan terpisah."),
            f"  /research-enqueue {claim_id} untuk memasukkan antrean."
        ])
        return lines
    except (sqlite3.Error, ValueError, OSError, TypeError):
        return ["[Satou] Research plan ditolak. Periksa ID atau privasi klaim."]


def research_enqueue(settings, claim_id: int) -> list[str]:
    try:
        queue = _queue(settings)
        if queue is None:
            return ["[Satou] Research Queue belum diaktifkan."]
        job_id, inserted = queue.enqueue(claim_id)
        return [
            f"[Satou] Job #{job_id} untuk claim #{claim_id}: "
            f"{'ditambahkan' if inserted else 'sudah pernah dibuat'}.",
            "  Tidak menjalankan internet/LLM. Gunakan /research-local "
            f"{job_id} untuk pemeriksaan lokal."
        ]
    except (sqlite3.Error, ValueError, OSError, TypeError):
        return ["[Satou] Gagal menambah job. Periksa klaim candidate atau privasi."]


def research_local(settings, job_id: int) -> list[str]:
    try:
        queue = _queue(settings)
        if queue is None:
            return ["[Satou] Research Queue belum diaktifkan."]
        plan = queue.local_check(job_id)
        state = (
            "needs_human_review" if plan["human_review_required"]
            else "needs_web_permission"
        )
        return [
            f"[Satou] Job #{job_id} selesai diperiksa di SQLite lokal.",
            f"  Claim #{plan['claim_id']} | kekurangan: {plan['gap_code']}",
            f"  Referensi lokal ditemukan: {plan['local_sources']}",
            f"  Status: {state}. Tidak ada persetujuan atau akses internet.",
            "  needs_human_review = evaluasi keputusan/opini secara manual.",
            ("  Gunakan /research-run JOB_ID untuk meminta izin YA per kueri."
             if state == "needs_web_permission" else
             "  Perlu tinjauan manusia sebelum riset web; jangan gunakan /research-run.")
        ]
    except (sqlite3.Error, ValueError, OSError, TypeError):
        return ["[Satou] Pemeriksaan lokal gagal. Job bisa sudah dibatalkan."]


def research_cancel(settings, job_id: int) -> list[str]:
    try:
        queue = _queue(settings)
        if queue is None:
            return ["[Satou] Research Queue belum diaktifkan."]
        cancelled = queue.cancel(job_id)
        return [
            f"[Satou] Job #{job_id}: "
            f"{'dibatalkan' if cancelled else 'sudah dibatalkan sebelumnya'}.",
            "  Klaim, sumber, dan review historis tidak dihapus."
        ]
    except (sqlite3.Error, ValueError, OSError, TypeError):
        return ["[Satou] Pembatalan gagal. Periksa ID atau status job."]


def research_source_audit(settings, job_id: int) -> list[str]:
    """Read-only, bounded FTS candidates; never counts URLs as corroboration."""
    try:
        queue = _queue(settings)
        if queue is None:
            return ["[Satou] Research Queue belum diaktifkan."]
        job = queue.get(job_id)
        if job.state not in {"needs_web_permission", "needs_human_review"}:
            return ["[Satou] Periksa job lokal sebelum audit sumber."]
        claim, _ = queue._claim(job.claim_id)
        # A source audit is local, but still refuse to expose private claims.
        public_query_from_claim(claim)
        with queue.knowledge._connect() as db:
            original = db.execute(
                "SELECT claim_fingerprint FROM knowledge_research_jobs "
                "WHERE id=?", (job_id,)
            ).fetchone()
        if (original is None or hashlib.sha256(
                claim.encode("utf-8")).hexdigest() != original[0]):
            raise ValueError("Versi klaim berubah")
        hits = queue.knowledge.search(claim, limit=5)
        results = [SearchResult(h.title, h.url, h.excerpt) for h in hits]
        lines = [
            f"[Satou] Kandidat sumber lokal untuk job #{job_id} "
            "(maksimum lima berdasarkan pencarian leksikal)."
        ]
        if not results:
            return lines + [
                "  Belum ada kandidat sumber tersimpan yang cocok.",
                "  Tidak ada pencarian internet atau perubahan database.",
            ]
        lines.extend(format_source_audit(results))
        lines.append(
            "  Kandidat FTS bukan tautan evidence yang sudah disetujui "
            "dan tidak otomatis menjawab klaim."
        )
        return lines
    except (sqlite3.Error, ValueError, OSError, TypeError):
        return ["[Satou] Audit sumber ditolak. Periksa ID/status/privasi klaim."]



def research_evidence_audit(settings, claim_id: int) -> list[str]:
    """Inspect only explicitly linked candidate evidence in existing SQLite.

    Does not search the web, call local/cloud models, annotate provenance,
    or infer independent corroboration from URL counts.
    """
    try:
        queue = _queue(settings)
        if queue is None:
            return ["[Satou] Research Queue belum diaktifkan."]
        result = audit_claim_evidence(queue.knowledge, claim_id)
        return format_claim_evidence_audit(result)
    except (sqlite3.Error, ValueError, OSError, TypeError):
        return [
            "[Satou] Audit evidence ditolak. Periksa ID klaim kandidat, "
            "privasi, atau tabel Evidence Review."
        ]



def research_assessment(settings, claim_id: int) -> list[str]:
    """One local read-only assessment: claim-linked evidence + source provenance.

    Does not run an LLM, consume web credits, create tables, or write reviews.
    """
    try:
        if not (getattr(settings, "knowledge_enabled", False)
                and getattr(settings, "knowledge_claims_enabled", False)):
            return [
                "[Satou] Assessment memerlukan Knowledge Store dan "
                "Atomic Claims aktif. Tidak ada data yang diubah."
            ]
        directory = getattr(settings, "data_dir", None)
        if directory is None:
            return ["[Satou] Direktori Knowledge Store tidak tersedia."]
        if not (Path(directory) / "satou_knowledge.db").is_file():
            return ["[Satou] Database Knowledge Store belum tersedia. "
                    "Assessment tidak membuat database baru."]
        store = KnowledgeStore(Path(directory))
        return format_assessment(assess_claim(store, claim_id))
    except (sqlite3.Error, ValueError, OSError, TypeError):
        return [
            "[Satou] Assessment ditolak: periksa ID klaim kandidat, "
            "privasi, atau keberadaan tabel bukti."
        ]



def _assessment_store(settings):
    """Existing DB only: diagnostics must not initialize new storage."""
    if not (getattr(settings, "knowledge_enabled", False)
            and getattr(settings, "knowledge_claims_enabled", False)):
        return None
    directory = getattr(settings, "data_dir", None)
    if directory is None or not (
            Path(directory) / "satou_knowledge.db").is_file():
        return None
    return KnowledgeStore(Path(directory))


def research_timeline(settings, claim_id: int, limit: int = 15) -> list[str]:
    try:
        store = _assessment_store(settings)
        if store is None:
            return ["[Satou] Timeline memerlukan Knowledge/Claims dan "
                    "database lokal yang sudah tersedia."]
        assessment = assess_claim(store, claim_id)
        return format_timeline(audit_timeline(store, assessment, limit=limit))
    except (sqlite3.Error, ValueError, OSError, TypeError):
        return ["[Satou] Timeline ditolak: ID klaim, privasi, "
                "tabel, atau batas event (1-30) tidak valid."]


def research_next_steps(settings, claim_id: int) -> list[str]:
    try:
        store = _assessment_store(settings)
        if store is None:
            return ["[Satou] Rekomendasi memerlukan Knowledge/Claims dan "
                    "database lokal yang sudah tersedia."]
        return format_next_steps(assess_claim(store, claim_id))
    except (sqlite3.Error, ValueError, OSError, TypeError):
        return ["[Satou] Rekomendasi ditolak: periksa klaim kandidat "
                "dan aturan privasi."]


def research_report(settings, claim_id: int, limit: int = 15) -> list[str]:
    """Full text to console only; no saved files, providers or DB writes."""
    try:
        store = _assessment_store(settings)
        if store is None:
            return ["[Satou] Laporan memerlukan Knowledge/Claims dan "
                    "database lokal yang sudah tersedia."]
        return format_dossier(make_dossier(store, claim_id, limit=limit))
    except (sqlite3.Error, ValueError, OSError, TypeError):
        return ["[Satou] Laporan ditolak: periksa klaim kandidat, "
                "aturan privasi, tabel, atau batas event (1-30)."]
