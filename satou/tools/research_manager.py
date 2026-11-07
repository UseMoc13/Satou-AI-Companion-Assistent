"""Local-only user-facing Hybrid Research and quality audit commands.

No web search connector, Gemini provider or approval token is imported.
The upcoming web implementation must be a separate explicit foreground
operation, not a queue state transition.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from satou.memory.knowledge import KnowledgeStore
from satou.memory.review_quality import ReviewQualityStore, POLICY_VERSION
from satou.research.queue import ResearchQueueStore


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
            "  Pencarian internet dari antrean BELUM diimplementasikan.",
            "  Tidak ada izin internet otomatis dari .env atau status antrean.",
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
            "  /research-run belum tersedia hingga implementasi consent-gated web."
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
