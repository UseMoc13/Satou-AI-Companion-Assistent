"""Explicit opt-in CLI for local JSON/Markdown research audit exports."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from satou.memory.knowledge import KnowledgeStore
from satou.research.audit_export import FORMATS, prepare_export, save_export


def research_export(settings, claim_id: int, file_format: str,
                    limit: int = 15, *, approve=input, emit=print) -> None:
    """No export directory/filename is created before exact uppercase YA."""
    if not (getattr(settings, "knowledge_enabled", False)
            and getattr(settings, "knowledge_claims_enabled", False)):
        emit("[Satou] Ekspor memerlukan Knowledge Store dan Atomic Claims aktif.")
        return
    if not getattr(settings, "research_export_enabled", False):
        emit(
            "[Satou] Ekspor audit nonaktif. Set "
            "SATOU_RESEARCH_EXPORT_ENABLED=true lalu restart."
        )
        return
    directory = getattr(settings, "data_dir", None)
    if directory is None or not (
            Path(directory) / "satou_knowledge.db").is_file():
        emit("[Satou] Database Knowledge Store belum tersedia; "
             "ekspor dibatalkan.")
        return
    try:
        if type(file_format) is not str or file_format not in FORMATS:
            raise ValueError("Format tidak tersedia")
        if type(limit) is not int or not 1 <= limit <= 30:
            raise ValueError("Batas timeline tidak tersedia")
        store = KnowledgeStore(Path(directory))
        preview = prepare_export(
            store, claim_id, file_format, limit=limit
        )
    except (sqlite3.Error, ValueError, TypeError, OSError):
        emit(
            "[Satou] Ekspor ditolak: gunakan "
            "/research-export CLAIM_ID json|md [1-30] "
            "untuk klaim kandidat publik."
        )
        return
    emit(
        f"[Satou] Preview ekspor claim #{preview.claim_id}: "
        f"{preview.file_format.upper()} | {preview.byte_count} bytes "
        f"| timeline maks. {preview.timeline_limit} event."
    )
    emit(
        f"  Audit lokal UNVERIFIED, bukan fact check. "
        f"Fingerprint isi: {preview.payload_sha256[:16]}..."
    )
    emit(
        "  File baru hanya disimpan ke data/research_reports/ "
        "(subdirektori SATOU_DATA_DIR). "
        "Tanpa klaim mentah, URL, excerpt, atau catatan pribadi."
    )
    try:
        decision = approve("Simpan snapshot audit lokal? ketik YA: ")
    except (EOFError, KeyboardInterrupt, OSError):
        decision = None
    if decision != "YA":
        emit("[Satou] Ekspor dibatalkan. Tidak ada file dibuat.")
        return
    try:
        saved = save_export(store, Path(directory), preview, approved=True)
    except (sqlite3.Error, ValueError, TypeError, OSError):
        emit(
            "[Satou] Ekspor GAGAL: snapshot berubah, folder tidak aman, "
            "atau file tidak bisa dibuat. File sebelumnya tidak ditimpa."
        )
        return
    emit(
        f"[Satou] Snapshot {preview.file_format.upper()} disimpan: "
        f"research_reports/{saved.name} | manual_export_unverified"
    )
