"""CLI entry points for manual, local-only provenance registry.

No network / LLM / tool executor. Explicit upper-case YA is required
for each non-idempotent annotation. Read operations do not request consent.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
import unicodedata
from urllib.parse import urlunsplit
from urllib.parse import urlsplit

from satou.memory.knowledge import KnowledgeStore
from satou.research.provenance_registry import ProvenanceRegistry
from satou.research.source_clusters import audit_source_clusters, format_cluster_audit


def _registry(settings) -> ProvenanceRegistry | None:
    if not getattr(settings, "knowledge_enabled", False):
        return None
    directory = getattr(settings, "data_dir", None)
    if directory is None:
        return None
    return ProvenanceRegistry(KnowledgeStore(Path(directory)))


def _display(value: str, limit: int) -> str:
    """Avoid rendering terminal control sequences from untrusted source titles."""
    return " ".join(
        "".join(c for c in value if unicodedata.category(c)[0] != "C").split()
    )[:limit]


def _safe_link(value: str) -> str:
    """Hide query params (which may include tokens) when printing source URLs."""
    parts = urlsplit(value)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))[:500]


def _when(stamp: int) -> str:
    if not 0 < stamp < 4102444800:
        return "tidak_tersedia"
    return datetime.fromtimestamp(stamp, timezone.utc).strftime("%Y-%m-%d")


def provenance_stats(settings) -> list[str]:
    try:
        registry = _registry(settings)
        if registry is None:
            return ["[Satou] Knowledge Store belum diaktifkan."]
        counts = registry.stats()
        return [
            "[Satou] Provenance Registry lokal (anotasi manual BELUM diverifikasi):",
            f"  URL sumber: {counts['sources']} | "
            f"teranotasi: {counts['annotated']} | "
            f"belum: {counts['unannotated']}",
            f"  Total versi anotasi: {counts['revisions']}",
            "  Anotasi tidak memberikan status verified/independent pada klaim.",
        ]
    except (sqlite3.Error, ValueError, TypeError, OSError):
        return ["[Satou] Statistik provenance tidak dapat dibaca."]


def provenance_list(settings, limit: int = 20) -> list[str]:
    try:
        registry = _registry(settings)
        if registry is None:
            return ["[Satou] Knowledge Store belum diaktifkan."]
        rows = registry.list_sources(limit)
        lines = ["[Satou] Daftar ID URL sumber (bukan ID klaim atau evidence):"]
        for source, latest in rows:
            version = latest.version if latest else 0
            title = _display(source.source_title, 75)
            lines.append(
                f"  Source #{source.source_id} | {source.hostname[:100]} "
                f"| versi={version} | {title}"
            )
        if not rows:
            lines.append("  Belum ada URL sumber tersimpan.")
        lines.append(
            "  /provenance-show SOURCE_ID untuk melihat metadata dan catatan manual."
        )
        return lines
    except (sqlite3.Error, ValueError, TypeError, OSError):
        return ["[Satou] List provenance gagal. Gunakan batas 1-20."]


def _format_fields(annotation, *, indent: str = "  ") -> list[str]:
    if annotation is None:
        return [f"{indent}Belum ada anotasi manual."]
    return [
        f"{indent}Versi: {annotation.version} "
        f"| tercatat UTC: {_when(annotation.recorded_at)}",
        f"{indent}Publisher: {annotation.publisher or 'unknown'} "
        f"| Author: {annotation.author or 'unknown'}",
        f"{indent}Published on: {annotation.published_on or 'unknown'} "
        f"| Relationship: {annotation.relationship}",
        f"{indent}Original URL: {annotation.original_url or 'unknown'}",
        f"{indent}Note: {annotation.note or 'unknown'}",
    ]


def provenance_show(settings, source_id: int) -> list[str]:
    try:
        registry = _registry(settings)
        if registry is None:
            return ["[Satou] Knowledge Store belum diaktifkan."]
        source, latest = registry.get(source_id)
        lines = [
            f"[Satou] Provenance source #{source.source_id} "
            "(manual_unverified, bukan fact check):",
            f"  URL tersimpan (query disembunyikan): {_safe_link(source.url)}",
            f"  Hostname: {source.hostname} | "
            f"first_seen_utc: {_when(source.first_seen_at)}",
            f"  Knowledge item ID: {source.knowledge_id} "
            f"| source title: {_display(source.source_title, 100)}",
        ]
        lines.extend(_format_fields(latest))
        if latest and latest.source_fingerprint != source.fingerprint:
            lines.append(
                "  PERINGATAN: URL/judul sumber berubah sejak anotasi "
                "terakhir. Metadata lama tidak berlaku untuk versi baru. "
                "Untuk memperbarui, input SEMUA enam field (gunakan null "
                "untuk yang belum diketahui)."
            )
        lines.append(
            "  Waktu first_seen bukan tanggal publikasi; anotasi tidak "
            "dipakai untuk mempromosikan fakta."
        )
        return lines
    except (sqlite3.Error, ValueError, TypeError, OSError):
        return ["[Satou] Source provenance tidak ditemukan atau ID salah."]


def provenance_history(settings, source_id: int, limit: int = 5) -> list[str]:
    try:
        registry = _registry(settings)
        if registry is None:
            return ["[Satou] Knowledge Store belum diaktifkan."]
        history = registry.history(source_id, limit)
        lines = [
            f"[Satou] Riwayat anotasi source #{source_id} "
            "(versi terbaru lebih dahulu; manual_unverified):"
        ]
        if not history:
            lines.append("  Belum ada revisi.")
        for entry in history:
            lines.extend(_format_fields(entry, indent="    "))
        lines.append(
            "  Versi historis tidak diubah otomatis; semua informasi "
            "tetap anotasi yang belum diverifikasi."
        )
        return lines
    except (sqlite3.Error, ValueError, TypeError, OSError):
        return ["[Satou] History provenance gagal. ID/batas harus valid."]


def provenance_annotate(settings, source_id: int, raw_json: str,
                        *, approve=input, emit=print) -> None:
    """No persistence until an exact YA approval on this explicit command."""
    if not getattr(settings, "knowledge_enabled", False):
        emit("[Satou] Knowledge Store belum aktif.")
        return
    if not getattr(settings, "provenance_manual_enabled", False):
        emit("[Satou] Anotasi manual nonaktif. Set "
             "SATOU_PROVENANCE_MANUAL_ENABLED=true lalu restart.")
        return
    try:
        registry = _registry(settings)
        if registry is None:
            raise ValueError("Storage tidak tersedia")
        preview = registry.preview(source_id, raw_json)
    except (sqlite3.Error, ValueError, TypeError, OSError):
        emit("[Satou] Anotasi ditolak: periksa source ID, format JSON, "
             "tanggal, URL HTTPS publik, atau data sensitif.")
        return
    if not preview.changed:
        emit("[Satou] Tidak ada perubahan anotasi; tidak menyimpan versi baru.")
        return
    emit(f"[Satou] Menambahkan versi {preview.expected_version + 1} "
         f"untuk source #{source_id} ({preview.source.hostname}).")
    if preview.rebased:
        emit("  PERINGATAN: sumber berubah; snapshot baru dibuat hanya "
             "dari enam field yang diberikan, tanpa mewarisi metadata lama.")
    emit("  Ini metadata manual, tidak diverifikasi, tidak mengubah "
         "claim.status, evidence review, atau hubungan antar sumber.")
    try:
        answer = approve("Simpan anotasi lokal? ketik YA: ")
    except (KeyboardInterrupt, EOFError, OSError):
        answer = None
    if answer != "YA":
        emit("[Satou] Anotasi dibatalkan. Tidak ada versi baru disimpan.")
        return
    try:
        stored = registry.commit(preview, approved=True)
    except (sqlite3.Error, ValueError, TypeError, OSError):
        emit("[Satou] Gagal menyimpan: sumber atau versinya berubah, "
             "atau validasi gagal. Tidak ada versi baru disimpan.")
        return
    if stored:
        emit(f"[Satou] Anotasi source #{source_id} versi "
             f"{preview.expected_version + 1} disimpan secara lokal "
             "(manual_unverified).")
    else:
        emit("[Satou] Tidak ada perubahan; tidak menyimpan versi baru.")



def provenance_clusters(settings, limit: int = 20) -> list[str]:
    """Read-only graph of conservative source-dependence candidates."""
    try:
        if not getattr(settings, "knowledge_enabled", False):
            return ["[Satou] Knowledge Store belum aktif."]
        directory = getattr(settings, "data_dir", None)
        if directory is None:
            return ["[Satou] Direktori Knowledge Store tidak tersedia."]
        # No provenance registry instance: absent annotation tables stay absent.
        store = KnowledgeStore(Path(directory))
        return format_cluster_audit(audit_source_clusters(store, limit=limit))
    except (sqlite3.Error, ValueError, TypeError, OSError):
        return ["[Satou] Audit klaster gagal. Gunakan batas 1-20."]
